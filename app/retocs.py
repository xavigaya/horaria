"""Retocs a mà: moure classes i hores de càrrec d'un horari generat, avisant del que es trenca.

El que es mou és sempre tot el que ha d'anar junt: les files «Alhora», la codocència i totes les hores d'una
sessió llarga. Si a l'hora on va el grup té una altra classe, s'intercanvien. Els avisos no impedeixen el canvi:
direcció decideix. Les guàrdies i els càrrecs es tornen a repartir sols, tret dels càrrecs d'un docent a qui se n'ha
mogut algun: aquells es queden on són. Sota l'horari es llista tot el que
ara mateix no es compleix, fins que es resol.
"""
import json
from collections import Counter

from . import carrega, desiderates, fixades, plantejament, regles, sense_grup
from .dades import Error
from .idiomes import nom_dia, t

DIES = regles.DIES
CAMPS = ('id', 'bloc', 'dia', 'franja', 'grup', 'materia', 'profs', 'aula', 'trimestre', 'fixada')


def _sense_repetits(llista):
    return list(dict.fromkeys(llista))


class Horari:
    """L'horari d'un bloc i tot el que cal per saber què passa si es mou una classe."""

    def __init__(self, db, bloc):
        self.db, self.bloc = db, bloc
        fila = db.execute('select sense_forats from generat where bloc=?', (bloc,)).fetchone()
        if not fila:
            raise Error(t('Aquest bloc encara no té horari. Genera\'l primer.'))
        self.sense_forats = bool(fila[0])
        self.franges = carrega.franges(db)
        classes = [f for f in self.franges if f['tipus'] == 'classe']
        self.nums = [f['num'] for f in classes]
        pos = {num: i for i, num in enumerate(self.nums)}
        # Cada sessió és d'un grup i una hora. `pos` és el número d'ordre de l'hora entre les de classe.
        self.totes = []
        for f in db.execute(f'select rowid, {", ".join(CAMPS[1:])} from sessio order by rowid'):
            s = dict(zip(CAMPS, f))
            if s['franja'] in pos:
                s['pos'] = pos[s['franja']]
                self.totes.append(s)
        self.del_bloc = [s for s in self.totes if s['bloc'] == bloc]
        self.a_les = {}  # (dia, pos) → sessions del bloc
        for s in self.del_bloc:
            self.a_les.setdefault((s['dia'], s['pos']), []).append(s)

        self.alhora, self.llarga, self.parts = {}, {}, {}  # per (grup, matèria, docents, trimestre)
        self.escrits = set()  # les que tenen «Repartiment»: només aquestes avisen si una sessió queda partida
        bloc_de = dict(db.execute('select codi, bloc from grups'))
        files = [a for a in carrega.assignacions(db) if a['grup'] in bloc_de]
        parts = plantejament.repartiments(db, files, bloc_de)
        for a in files:
            clau = (a['grup'], a['materia'], a['profs'], a['trimestre'])
            self.alhora[clau] = a['alhora'].casefold()
            self.llarga[clau] = max(parts[a['id']] + [self.llarga.get(clau, 1)])
            self.parts.setdefault(clau, []).extend(parts[a['id']])
            if a['repartiment']:
                self.escrits.add(clau)

        self.noms = regles.noms_docents(db)
        self.noms_grups, self.noms_materies = carrega.noms(db, 'grups'), carrega.noms(db, 'materies')
        self.reunions = sense_grup.dels_docents(db)
        self.carrecs = {}  # els càrrecs posats a mà: docent → {(dia, número de franja): [noms]}
        for (p, nom), hores in sense_grup.carrecs_fixats(db).items():
            for _, dia, num in hores:
                self.carrecs.setdefault(p, {}).setdefault((dia, num), []).append(nom)
        self.obligades = desiderates.caselles_demanades(db, nomes_obligatories=True)
        self.demanades = desiderates.caselles_demanades(db)
        self.vetades = regles.vetades(db)
        grups = [g for g in carrega.quadre(db)['grups'] if g['bloc'] == bloc]
        self.hores_grup = {g['codi']: {pos[f['num']] for f in carrega.hores_del_grup(
            classes, g['torn'], g['desde'], g['fins'])} for g in grups}
        # Els grups que comparteixen alumnes: el grup sencer i cada un dels seus desdoblaments.
        self.parelles = carrega.parelles({g['codi']: g['origens'] for g in grups if g['origens']},
                                         {s['grup'] for s in self.del_bloc} & set(self.hores_grup))
        self.primera = {g['codi'] for g in grups if g['primera']}
        self.travessa = regles.travessa_esbarjo(db, bloc)
        self.regles = regles.regles(db)

    def g(self, grup):
        """Com s'ensenya un grup."""
        return self.noms_grups.get(grup, grup)

    def _comparteixen(self, a, b):
        return (a, b) in self.parelles or (b, a) in self.parelles

    def _alumnes(self, grups):
        """Els conjunts d'alumnes d'aquests grups que fan el mateix horari: cada un, amb els grups on va."""
        lligats = {g for parella in self.parelles for g in parella}
        return ([(g,) for g in sorted(grups) if g not in lligats]
                + [parella for parella in self.parelles if set(parella) & set(grups)])

    def _qui_son(self, conjunt):
        return self.g(conjunt[0]) if len(conjunt) == 1 else t('{0} amb {1}',
                                                              self.g(conjunt[0]), self.g(conjunt[1]))

    def m(self, materia):
        return self.noms_materies.get(materia, materia)

    # --- Què va junt ----------------------------------------------------------------------------

    @staticmethod
    def _clau(s):
        return s['grup'], s['materia'], s['profs'], s['trimestre']

    def _van_juntes(self, a, b):
        """Només el que té la mateixa etiqueta «Alhora», com en generar.

        Coincidir en docent, matèria i aula no n'hi ha prou: pot ser un xoc fet amb un retoc, i s'ha de poder separar.
        """
        etiqueta = self.alhora.get(self._clau(a))
        return bool(etiqueta) and etiqueta == self.alhora.get(self._clau(b))

    def _lligades(self, dia, pos, llavors):
        """Les sessions d'una hora que s'han de moure amb les de `llavors`."""
        hi_son = self.a_les.get((dia, pos), [])
        juntes = [s for s in hi_son if s in llavors]
        for s in juntes:  # la llista creix mentre es recorre
            juntes += [o for o in hi_son if o not in juntes and self._van_juntes(s, o)]
        return juntes

    def sencera(self, dia, pos, llavors):
        """La sessió sencera: (primera hora, durada, sessions de totes les hores)."""
        aqui = self._lligades(dia, pos, llavors)
        mida = max(self.llarga.get(self._clau(s), 1) for s in aqui)
        forma = lambda files: sorted((self._clau(s), s['aula']) for s in files)

        def igual(i):
            altres = self.a_les.get((dia, i), [])
            mateixes = [s for s in altres if (self._clau(s), s['aula']) in forma(aqui)]
            return bool(mateixes) and forma(self._lligades(dia, i, mateixes)) == forma(aqui)

        inici = final = pos
        if mida > 1:
            while igual(inici - 1):
                inici -= 1
            while igual(final + 1):
                final += 1
        inici += (pos - inici) // mida * mida  # dues sessions llargues seguides no són una de sola
        durada = min(mida, final - inici + 1)
        files = []
        for i in range(inici, inici + durada):
            hi_son = [s for s in self.a_les.get((dia, i), []) if (self._clau(s), s['aula']) in forma(aqui)]
            files += self._lligades(dia, i, hi_son)
        return inici, durada, files

    def tria(self, ids):
        """La sessió sencera a què pertanyen les sessions clicades."""
        # Poden ser les d'una sola hora (la casella clicada) o les de totes les hores de la sessió.
        triades = [s for s in self.del_bloc if s['id'] in ids]
        if triades and len({s['dia'] for s in triades}) == 1:
            primera = min(s['pos'] for s in triades)
            inici, durada, files = self.sencera(triades[0]['dia'], primera,
                                                [s for s in triades if s['pos'] == primera])
            if all(s in files for s in triades):
                return inici, durada, files
        raise Error(t('Aquesta classe ja no és on era. Torna-la a triar.'))

    # --- Moure ----------------------------------------------------------------------------------

    def pla(self, ids, dia, pos):
        """Què passaria en portar la sessió triada a (dia, pos).

        Retorna (estat, problemes, intercanvi, canvis): l'estat és 'aqui', 'be', 'avis' o 'no', i els canvis,
        {id de sessió: (dia, pos)}.
        """
        inici, durada, mogudes = self.tria(ids)
        origen = mogudes[0]['dia']
        de = [(origen, i) for i in range(inici, inici + durada)]
        a = [(dia, i) for i in range(pos, pos + durada)]
        if de == a:
            return 'aqui', [], [], {}
        if pos + durada > len(self.nums):
            return 'no', [t('No hi ha prou hores seguides.')], [], {}

        grups = {s['grup'] for s in mogudes}
        desplacades = []
        for hora in a:
            if hora in de:
                continue
            seves = [s for s in self.a_les.get(hora, []) if s['grup'] in grups and s not in desplacades]
            if not seves:
                continue
            primera, n, files = self.sencera(*hora, seves)
            if any((hora[0], i) not in a or (hora[0], i) in de for i in range(primera, primera + n)):
                s = seves[0]
                return 'no', [t('{0} hi té una sessió de {1} hores de {2}: tria-la a ella.',
                                self.g(s["grup"]), n, self.m(s["materia"]))], [], {}
            desplacades += [s for s in files if s not in desplacades]

        fixes = [s for s in desplacades if s['fixada']]
        if fixes:
            return 'no', [t('{0} hi té {1}, que és una classe fixada.', self.g(fixes[0]['grup']),
                            self.m(fixes[0]['materia']))], [], {}

        lliures = [h for h in de if h not in a]
        ocupen = [h for h in a if h not in de]
        canvis = {s['id']: a[de.index((s['dia'], s['pos']))] for s in mogudes}
        canvis |= {s['id']: lliures[ocupen.index((s['dia'], s['pos']))] for s in desplacades}
        abans = Counter((self._clau(s), s['aula'], (s['dia'], s['pos'])) for s in mogudes + desplacades)
        if abans == Counter((self._clau(s), s['aula'], canvis[s['id']]) for s in mogudes + desplacades):
            return 'aqui', [], [], {}  # s'intercanviarien dues classes iguals: no canviaria res
        fora = _sense_repetits(t('{0} no fa classe a aquesta hora (es tria a «Càrrega», «Hores per '
                                 'grup»).', self.g(s["grup"]))
                               for s in mogudes + desplacades if canvis[s['id']][1] not in self.hores_grup[s['grup']])
        if fora:
            return 'no', fora, [], {}
        problemes = self._problemes(mogudes + desplacades, canvis)
        intercanvi = _sense_repetits(f'{self.g(s["grup"])} · {self.m(s["materia"])}' for s in desplacades)
        return ('avis' if problemes else 'be'), problemes, intercanvi, canvis

    def _reunio_o_desiderata(self, p, dia, num):
        qui = regles.qui(p, self.noms)
        problemes = [t('{0} té «{1}» a aquesta hora.', qui, sense_grup.nom_reunio(titol))
                     for titol, _ in self.reunions.get(p, {}).get((dia, num), ())]
        if (dia, num) in self.obligades.get(p, ()):
            problemes.append(t('{0} ha de tenir aquesta hora lliure (desiderata obligatòria).', qui))
        elif (dia, num) in self.demanades.get(p, ()):
            problemes.append(t('{0} ha demanat tenir aquesta hora lliure.', qui))
        return problemes

    def _problemes(self, mogudes, canvis):
        problemes = []
        qui = lambda p: regles.qui(p, self.noms)
        quietes = [s for s in self.totes if s['id'] not in canvis]
        for s in mogudes:
            dia, pos = canvis[s['id']]
            num = self.nums[pos]
            altres = [o for o in quietes if (o['dia'], o['pos']) == (dia, pos) and carrega.coincideixen(s, o)]
            for p in carrega._separa(s['profs']):
                problemes += [t('{0} ja té {1} ({2}) a aquesta hora.',
                                qui(p), self.g(o["grup"]), self.m(o["materia"]))
                              for o in altres if p in carrega._separa(o['profs'])]
                problemes += self._reunio_o_desiderata(p, dia, num)
                problemes += [t('{0} té el càrrec «{1}» a aquesta hora.', qui(p), nom)
                              for nom in self.carrecs.get(p, {}).get((dia, num), ())]
            if s['aula']:
                problemes += [t('L\'aula {0} ja l\'ocupa {1}.', s["aula"], self.g(o["grup"])) for o in altres if o['aula'] == s['aula']]
            problemes += [t('{0} ja té {1} a aquesta hora.', self.g(s["grup"]), self.m(o["materia"])) for o in altres
                          if o['grup'] == s['grup']]
            problemes += [t('{0} comparteix alumnes amb {1}, que té {2} a aquesta hora.',
                            self.g(s["grup"]), self.g(o["grup"]), self.m(o["materia"])) for o in altres if self._comparteixen(s['grup'], o['grup'])]
            if (dia, num) in self.vetades.get(s['materia'], ()):
                problemes.append(t('{0} no es pot fer a aquesta hora.', self.m(s["materia"])))
        problemes += self._sessions_partides(mogudes, canvis)

        noves = [{**s, 'dia': canvis[s['id']][0], 'pos': canvis[s['id']][1]} if s['id'] in canvis else s
                 for s in self.totes]
        problemes += self._dels_grups(mogudes, noves)
        problemes += self._dels_docents(mogudes, noves)
        return _sense_repetits(problemes)

    def _sessions_partides(self, mogudes, canvis):
        """Una sessió de més d'una hora ha d'anar seguida, sense esbarjo al mig si no es permet."""
        hores = {}  # (grup, matèria, dia de destí, dia d'origen) → posicions
        for s in mogudes:
            dia, pos = canvis[s['id']]
            hores.setdefault((s['grup'], s['materia'], dia, s['dia']), set()).add(pos)
        index = [i for i, f in enumerate(self.franges) if f['tipus'] == 'classe']
        problemes = []
        for (grup, materia, _, _), posicions in hores.items():
            tira = [index[p] for p in sorted(posicions)]
            if len(tira) > 1 and tira not in regles.tires(self.franges, len(tira), self.travessa):
                problemes.append(t('La sessió de {0} de {1} quedaria partida per l\'esbarjo.',
                                   self.m(materia), self.g(grup)))
        return problemes

    def _dels_grups(self, mogudes, noves):
        problemes = []
        moguts = sorted({s['grup'] for s in mogudes})
        for conjunt in self._alumnes(moguts):  # les hores lliures i la primera hora, per alumne
            qui = self._qui_son(conjunt)
            for dia in range(len(DIES)):
                antes, ara = ({s['pos'] for s in files if s['grup'] in conjunt and s['dia'] == dia}
                              for files in (self.totes, noves))
                nom = nom_dia(dia)
                if self.sense_forats and _forats(ara) > _forats(antes):
                    problemes.append(t('{0} quedaria amb hores lliures entremig el {1}.', qui, nom))
                primera = self._primera_hora(conjunt)
                if primera is not None and ara and primera not in ara and (primera in antes or not antes):
                    problemes.append(t('{0} no començaria a primera hora el {1}.', qui, nom))
        for grup in moguts:
            for dia in range(len(DIES)):
                abans, despres = ([s for s in files if s['grup'] == grup and s['dia'] == dia]
                                  for files in (self.totes, noves))
                nom = nom_dia(dia)
                for materia in sorted({s['materia'] for s in mogudes if s['grup'] == grup}):
                    quantes = [len({s['pos'] for s in files if s['materia'] == materia}) for files in (abans, despres)]
                    maxim = max((self.llarga.get(self._clau(s), 1) for s in despres if s['materia'] == materia),
                                default=1)
                    if quantes[1] > max(quantes[0], maxim):
                        problemes.append(t('{0} tindria {1} més d\'una vegada el {2}.',
                                           self.g(grup), self.m(materia), nom))
        return problemes

    def _primera_hora(self, conjunt):
        """L'hora a què han de començar cada dia aquests alumnes, o None si no cal."""
        hores = set().union(*(self.hores_grup.get(g, ()) for g in conjunt))
        return min(hores) if hores and any(g in self.primera for g in conjunt) else None

    def _dels_docents(self, mogudes, noves):
        maxim, minim = self.regles['forats'], self.regles['minim']
        if maxim is None and minim is None:
            return []
        problemes = []
        for p in sorted({p for s in mogudes for p in carrega._separa(s['profs'])}):
            setmanes = []  # abans i després: per a cada dia, les posicions amb classe
            for files in (self.totes, noves):
                dies = [set() for _ in DIES]
                for s in files:
                    if p in carrega._separa(s['profs']):
                        dies[s['dia']].add(s['pos'])
                setmanes.append(dies)
            abans, despres = setmanes
            qui = regles.qui(p, self.noms)
            if maxim is not None:
                reunit = self._no_son_forat(p)
                antes, ara = (sum(_forats(d, reunit[i]) for i, d in enumerate(s)) for s in setmanes)
                if ara > max(maxim, antes):
                    problemes.append(t('{0} tindria {1} hores lliures entre classes (el màxim és {2}).',
                                       qui, ara, maxim))
            if minim is not None and sum(map(len, despres)) >= minim:
                for dia in range(len(DIES)):
                    if 0 < len(despres[dia]) < minim and not 0 < len(abans[dia]) < minim:
                        problemes.append(t('{0} només tindria {1} h de classe el {2}.',
                                           qui, len(despres[dia]), nom_dia(dia)))
        return problemes

    def _no_son_forat(self, p):
        """Per dia, les hores que no compten com a forat d'un docent: les de reunió i les que demana lliures."""
        fora = (set(self.reunions.get(p, ())), self.demanades.get(p, set()))
        return [{pos for pos, num in enumerate(self.nums) if any((dia, num) in hores for hores in fora)}
                for dia in range(len(DIES))]

    # --- El que queda pendent -------------------------------------------------------------------

    def _hora(self, dia, pos):
        inici = next(f['inici'] for f in self.franges if f['num'] == self.nums[pos])
        return f'{nom_dia(dia)} {inici}'

    def pendents(self):
        """Tot el que ara mateix no compleix l'horari del bloc, vingui o no d'un retoc.

        Cada problema diu el text, a quina vista s'ensenya, i els grups, docents i hores que s'han de marcar.
        `lleu` vol dir que només és una petició no obligatòria: es marca amb un color menys greu.
        """
        llista = {}  # text → problema

        def apunta(text, hores, grups=(), docents=(), vista=None, lleu=False):
            vista = vista or ('grup' if grups else 'docent')
            llista.setdefault(text, {
                'text': text, 'lleu': lleu, 'vista': vista, 'codi': (grups if vista == 'grup' else docents)[0],
                'grups': _sense_repetits(grups), 'docents': _sense_repetits(docents),
                'caselles': [[dia, self.nums[pos]] for dia, pos in sorted(set(hores))]})

        self._xocs(apunta)
        self._hores_prohibides(apunta)
        self._carrecs_a_ma(apunta)
        self._desiderates(apunta, obligatories=True)
        self._partides_i_repetides(apunta)
        self._setmana_dels_grups(apunta)
        self._setmana_dels_docents(apunta)
        self._desiderates(apunta, obligatories=False)
        return list(llista.values())

    def _xocs(self, apunta):
        """Un docent, una aula o un grup a dos llocs alhora."""
        a_la_vegada = {}
        for s in self.totes:
            a_la_vegada.setdefault((s['dia'], s['pos']), []).append(s)
        etiqueta = lambda s: (s['bloc'], self.alhora.get(self._clau(s)))
        for hora, sessions in sorted(a_la_vegada.items()):
            for i, a in enumerate(sessions):
                for b in sessions[i + 1:]:
                    if self.bloc not in (a['bloc'], b['bloc']) or not carrega.coincideixen(a, b):
                        continue
                    if etiqueta(a)[1] and etiqueta(a) == etiqueta(b):
                        continue  # van «Alhora»: és volgut
                    quan, grups = self._hora(*hora), [s['grup'] for s in (a, b) if s['bloc'] == self.bloc]
                    totes = t(' i ').join(f'{self.g(s["grup"])} · {self.m(s["materia"])}' for s in (a, b))
                    seus = set(carrega._separa(b['profs']))
                    for p in carrega._separa(a['profs']):
                        if p in seus:
                            apunta(t('{0} té dues classes alhora, {1}: {2}.',
                                     regles.qui(p, self.noms), quan, totes),
                                   [hora], grups, [p], 'docent')
                    profs = carrega._separa(a['profs']) + carrega._separa(b['profs'])
                    if a['aula'] and a['aula'] == b['aula']:
                        apunta(t('L\'aula {0} té dues classes alhora, {1}: {2}.', a["aula"], quan, totes), [hora], grups, profs)
                    if a['grup'] == b['grup']:
                        apunta(t('{0} té dues classes alhora, {1}: {2} i {3}.',
                                 self.g(a["grup"]), quan, self.m(a["materia"]), self.m(b["materia"])),
                               [hora], grups, profs)
                    if self._comparteixen(a['grup'], b['grup']):
                        apunta(t('{0} i {1} comparteixen alumnes i tenen classe alhora, {2}: {3} i {4}.',
                                 self.g(a["grup"]), self.g(b["grup"]), quan, self.m(a["materia"]), self.m(b["materia"])), [hora], grups, profs)

    def _hores_prohibides(self, apunta):
        """Classes durant una reunió, en una hora vetada a la matèria o fora de les hores del grup."""
        for s in self.del_bloc:
            hora, num = (s['dia'], s['pos']), self.nums[s['pos']]
            quan, profs = self._hora(*hora), carrega._separa(s['profs'])
            for p in profs:
                for titol, _ in self.reunions.get(p, {}).get((s['dia'], num), ()):
                    apunta(t('{0} té classe amb {1} i «{2}» alhora, {3}.',
                             regles.qui(p, self.noms), self.g(s["grup"]), sense_grup.nom_reunio(titol), quan),
                           [hora], [s['grup']], [p], 'docent')
            if (s['dia'], num) in self.vetades.get(s['materia'], ()):
                apunta(t('{0} de {1} no es pot fer {2}.', self.m(s["materia"]), self.g(s["grup"]), quan), [hora], [s['grup']], profs)
            if s['pos'] not in self.hores_grup.get(s['grup'], ()):
                apunta(t('{0} fa {1} fora de les seves hores, {2}.', self.g(s["grup"]), self.m(s["materia"]), quan), [hora], [s['grup']], profs)

    def _carrecs_a_ma(self, apunta):
        """Els càrrecs moguts a mà, del professorat del bloc, que cauen on el docent ja té una altra cosa."""
        classes = {}  # docent → {(dia, número de franja): [grups]}
        for s in self.totes:
            for p in carrega._separa(s['profs']):
                classes.setdefault(p, {}).setdefault((s['dia'], self.nums[s['pos']]), []).append(self.g(s['grup']))
        for p in sorted({p for s in self.del_bloc for p in carrega._separa(s['profs'])} & set(self.carrecs)):
            qui = regles.qui(p, self.noms)
            for (dia, num), carrecs in sorted(self.carrecs[p].items()):
                hora = (dia, self.nums.index(num))
                quan = self._hora(*hora)
                nom = t(' i ').join(f'«{c}»' for c in carrecs)
                if (dia, num) in classes[p]:
                    apunta(t('{0} té classe amb {1} i el càrrec {2} alhora, {3}.',
                             qui, ", ".join(_sense_repetits(classes[p][dia, num])), nom, quan), [hora], (), [p])
                for titol, _ in self.reunions.get(p, {}).get((dia, num), ()):
                    apunta(t('{0} té «{1}» i el càrrec {2} alhora, {3}.', qui, sense_grup.nom_reunio(titol), nom, quan), [hora], (), [p])
                if (dia, num) in self.demanades.get(p, ()):
                    apunta(t('{0} té el càrrec {1} en una hora que ha demanat lliure, {2}.', qui, nom, quan), [hora], (), [p],
                           lleu=(dia, num) not in self.obligades.get(p, ()))

    def _desiderates(self, apunta, obligatories):
        classes = {}  # docent → {(dia, número de franja): és d'aquest bloc}
        for s in self.totes:
            for p in carrega._separa(s['profs']):
                hores = classes.setdefault(p, {})
                hora = (s['dia'], self.nums[s['pos']])
                hores[hora] = hores.get(hora, False) or s['bloc'] == self.bloc
        for p, peticions in sorted(desiderates.de_cadascu(self.db).items()):
            for _, text, caselles, obligatoria in peticions:
                xoquen = caselles & set(classes.get(p, ()))
                if obligatoria == obligatories and any(classes[p][h] for h in xoquen):
                    quina = t('desiderata obligatòria') if obligatoria else t('desiderata')
                    apunta(t('{0}: no es compleix la {1} «{2}».', regles.qui(p, self.noms), quina, text),
                           [(dia, self.nums.index(num)) for dia, num in xoquen], (), [p], lleu=not obligatoria)

    def _partides_i_repetides(self, apunta):
        """Sessions de més d'una hora trencades, i dues sessions d'una matèria el mateix dia."""
        index = [i for i, f in enumerate(self.franges) if f['tipus'] == 'classe']
        segueix = lambda a, b: b == a + 1 and [index[a], index[b]] in regles.tires(self.franges, 2, self.travessa)
        hores = {}  # (grup, matèria, docents, trimestre) → {dia: posicions}
        for s in self.del_bloc:
            hores.setdefault(self._clau(s), {}).setdefault(s['dia'], set()).add(s['pos'])
        for (grup, materia, profs, _), dies in sorted(hores.items()):
            clau = (grup, materia, profs, _)
            parts = self.parts.get(clau, [])
            tires = []  # hores seguides: [dia, posicions, quantes en queden per repartir]
            for dia, posicions in sorted(dies.items()):
                for pos in sorted(posicions):
                    if tires and tires[-1][0] == dia and segueix(tires[-1][1][-1], pos):
                        tires[-1][1].append(pos)
                        tires[-1][2] += 1
                    else:
                        tires.append([dia, [pos], 1])
            qui = carrega._separa(profs)
            if sum(map(len, dies.values())) < sum(parts):
                continue  # la càrrega ha canviat després de generar: no hi ha res trencat per un retoc
            for durada in sorted((p for p in parts if p > 1 and clau in self.escrits), reverse=True):
                on = min((t for t in tires if t[2] >= durada), key=lambda t: t[2], default=None)
                if on:
                    on[2] -= durada
                    continue
                apunta(t('La sessió de {0} hores de {1} de {2} ha quedat partida.',
                         durada, self.m(materia), self.g(grup)),
                       [(d, p) for d, posicions, _ in tires if len(posicions) < durada for p in posicions],
                       [grup], qui)
                break
            if 1 < len(parts) <= len(DIES):  # amb més sessions que dies, algun dia n'ha de tenir dues
                for dia, posicions in sorted(dies.items()):
                    if len(posicions) > max(parts):
                        apunta(t('{0} té {1} més d\'una vegada el {2}.',
                                 self.g(grup), self.m(materia), nom_dia(dia)),
                               [(dia, p) for p in posicions], [grup], qui)

    def _setmana_dels_grups(self, apunta):
        for conjunt in self._alumnes({s['grup'] for s in self.del_bloc}):
            qui, primera = self._qui_son(conjunt), self._primera_hora(conjunt)
            for dia in range(len(DIES)):
                te = {s['pos'] for s in self.del_bloc if s['grup'] in conjunt and s['dia'] == dia}
                if not te:
                    continue
                nom = nom_dia(dia)
                if self.sense_forats and _forats(te):
                    apunta(t('{0} té hores lliures entremig el {1}.', qui, nom),
                           [(dia, p) for p in range(min(te), max(te)) if p not in te], list(conjunt))
                if primera is not None and primera not in te:
                    apunta(t('{0} no comença a primera hora el {1}.', qui, nom), [(dia, primera)], list(conjunt))

    def _setmana_dels_docents(self, apunta):
        maxim, minim = self.regles['forats'], self.regles['minim']
        if maxim is None and minim is None:
            return
        for p in sorted({p for s in self.del_bloc for p in carrega._separa(s['profs'])}):
            dies = [{s['pos'] for s in self.totes if s['dia'] == d and p in carrega._separa(s['profs'])}
                    for d in range(len(DIES))]
            qui = regles.qui(p, self.noms)
            if maxim is not None:
                fora = self._no_son_forat(p)
                buides = [(d, pos) for d, te in enumerate(dies) if te
                          for pos in range(min(te), max(te)) if pos not in te and pos not in fora[d]]
                if len(buides) > maxim:
                    apunta(t('{0} té {1} hores lliures entre classes (el màxim és {2}).', qui, len(buides), maxim),
                           buides, (), [p])
            if minim is not None and sum(map(len, dies)) >= minim:
                for d, te in enumerate(dies):
                    if 0 < len(te) < minim:
                        apunta(t('{0} només té {1} h de classe el {2}.', qui, len(te), nom_dia(d)),
                               [(d, pos) for pos in te], (), [p])


def _forats(posicions, no_compten=frozenset()):
    """Hores lliures entre la primera i l'última classe d'un dia."""
    if not posicions:
        return 0
    return len(set(range(min(posicions), max(posicions) + 1)) - posicions - no_compten)


# --- El que demana la pantalla ----------------------------------------------------------------

def graella(db, bloc, vista, codi):
    """La setmana d'un grup o d'un docent, amb els identificadors de cada classe per poder-la clicar."""
    h = Horari(db, bloc)
    if vista not in ('grup', 'docent'):
        raise Error(t('Per retocar, tria la vista per grup o per docent.'))
    seves = [s for s in h.totes if (s['grup'] == codi and s['bloc'] == bloc if vista == 'grup'
                                    else codi in carrega._separa(s['profs']))]
    caselles = {}  # (dia, pos) → {(bloc, trimestre, matèria, docents, aula, què va junt): sessions}
    for s in seves:
        etiqueta = h.alhora.get(h._clau(s))  # sense etiqueta, cada grup és una classe a part
        clau = (s['bloc'], s['trimestre'], s['materia'], s['profs'], s['aula'],
                ('alhora', etiqueta) if etiqueta else ('grup', s['grup']))
        caselles.setdefault((s['dia'], s['pos']), {}).setdefault(clau, []).append(s)

    def entrada(clau, files):
        del_bloc, trimestre, materia, profs, aula, _ = clau
        materia = h.m(materia)
        if trimestre:
            materia = t('{0} · {1} trim.', materia, t(carrega.NOM_TRIMESTRE[trimestre]))
        qui = '\n'.join(regles.qui(p, h.noms) for p in profs.split(', ')) if profs else ''  # un a sota l'altre
        llista = sorted({h.g(s['grup']) for s in files})  # un a sota l'altre, i la matèria a part
        que = ('\n' if len(llista) > 1 else ' · ').join(['\n'.join(llista), materia])
        text, detall = (materia, (qui, aula)) if vista == 'grup' else (que, (aula,))
        # Les d'altres blocs es veuen, però es mouen triant el seu bloc.
        return {'text': text, 'detall': ('\n' if '\n' in qui else ' · ').join(x for x in detall if x),
                'ids': [s['id'] for s in files] if del_bloc == bloc else [], 'fixada': any(s['fixada'] for s in files)}

    def fixes(dia, num):
        if vista != 'docent':
            return []
        return [{'text': sense_grup.nom_reunio(titol), 'detall': detall, 'ids': []}
                for titol, detall in h.reunions.get(codi, {}).get((dia, num), ())] + altres.get((dia, num), [])

    guardies, mancances = sense_grup.reparteix(db)
    altres = {}  # (dia, número de franja) → les guàrdies, que no es mouen, i els càrrecs del docent
    if vista == 'docent':
        for del_bloc, dia, num, p in guardies:
            if p == codi:
                altres.setdefault((dia, num), []).append({'text': t('Guàrdia'), 'detall': del_bloc, 'ids': []})
        for dia, num, p, nom in sense_grup.collocacio(db, guardies)[0]:
            if p == codi:
                altres.setdefault((dia, num), []).append(
                    {'text': nom, 'detall': t('Càrrec'), 'ids': [_id_de_carrec(dia, num, p, nom)]})

    pos = {num: i for i, num in enumerate(h.nums)}
    return {'files': [{'franja': f, 'caselles': [] if f['tipus'] != 'classe' else [
        [entrada(c, files) for c, files in sorted(caselles.get((d, pos[f['num']]), {}).items())] + fixes(d, f['num'])
        for d in range(len(DIES))]} for f in h.franges],
        'desfer': db.execute('select count(*) from retoc where bloc=?', (bloc,)).fetchone()[0],
        'fixades': fixades.quantes(db, bloc), 'problemes': h.pendents(),
        'falten_guardies': sum(1 for b, _, _ in mancances if b == bloc)}


# --- Els càrrecs ------------------------------------------------------------------------------

def _id_de_carrec(dia, num, codi, nom):
    """Amb què la pantalla diu una hora de càrrec. No té fila pròpia fins que es mou."""
    return json.dumps([dia, num, codi, nom], ensure_ascii=False)


def _es_carrec(ids):
    return len(ids) == 1 and isinstance(ids[0], str)


class _Carrec:
    """L'hora de càrrec triada i tot el que té el seu docent."""

    def __init__(self, h, ident):
        try:
            self.dia, self.num, self.codi, self.nom = json.loads(ident)
        except (ValueError, TypeError):
            raise Error(t('Acció desconeguda.')) from None
        self.h = h
        self.guardies = sense_grup.reparteix(h.db)[0]
        self.seves = [(dia, num, nom) for dia, num, p, nom in sense_grup.collocacio(h.db, self.guardies)[0]
                      if p == self.codi]
        if (self.dia, self.num, self.nom) not in self.seves:
            raise Error(t('Aquest càrrec ja no és on era. Torna\'l a triar.'))
        self.etiqueta = f'{regles.qui(self.codi, h.noms)} · {self.nom}'

    def pla(self, dia, num):
        """(estat, problemes, càrrecs del mateix docent amb qui s'intercanvia)."""
        h, p = self.h, self.codi
        alla = [nom for d, n, nom in self.seves if (d, n) == (dia, num)]
        if (dia, num) == (self.dia, self.num) or self.nom in alla:
            return 'aqui', [], []
        qui = regles.qui(p, h.noms)
        problemes = [t('{0} ja té {1} ({2}) a aquesta hora.', qui, h.g(s["grup"]), h.m(s["materia"])) for s in h.totes
                     if (s['dia'], s['franja']) == (dia, num) and p in carrega._separa(s['profs'])]
        problemes += h._reunio_o_desiderata(p, dia, num)
        if any((d, n, x) == (dia, num, p) for _, d, n, x in self.guardies):
            problemes.append(t('{0} hi té guàrdia: es tornarà a repartir.', qui))
        return ('avis' if problemes else 'be'), _sense_repetits(problemes), alla

    def mou(self, dia, num):
        estat, problemes, intercanvi = self.pla(dia, num)
        if estat == 'aqui':
            return t('No canvia res.')
        h = self.h
        # Tots els càrrecs del docent queden fixats on són: si no, en moure'n un, els altres podrien canviar de lloc.
        fixats = {(d, n, nom): ident for (p, nom), hores in sense_grup.carrecs_fixats(h.db).items() if p == self.codi
                  for ident, d, n in hores}
        with h.db:
            canvis = []  # [id, dia i franja d'abans]: sense dia, abans no estava fixat
            for d, n, nom in self.seves:
                nou = (d, n, nom) not in fixats
                if nou:
                    fixats[d, n, nom] = h.db.execute(
                        'insert into carrec_fix(codi, nom, dia, franja, bloc) values(?,?,?,?,?)',
                        (self.codi, nom, d, n, h.bloc)).lastrowid
                desti = ((dia, num) if (d, n, nom) == (self.dia, self.num, self.nom)
                         else (self.dia, self.num) if (d, n) == (dia, num) else None)
                if desti:
                    h.db.execute('update carrec_fix set dia=?, franja=?, bloc=? where id=?',
                                 (*desti, h.bloc, fixats[d, n, nom]))
                if nou or desti:
                    canvis.append([fixats[d, n, nom], *((None, None) if nou else (d, n))])
            h.db.execute('insert into retoc(bloc, canvis) values(?,?)', (h.bloc, json.dumps({'carrecs': canvis})))
            h.db.execute('update generat set retocat=1 where bloc=?', (h.bloc,))
        hora = lambda d, n: h._hora(d, h.nums.index(n))
        fet = f'{self.etiqueta}: {hora(self.dia, self.num)} → {hora(dia, num)}'
        if intercanvi:
            fet += t(' (intercanvi amb {0})', ", ".join(intercanvi))
        return fet + (t('. Avisos acceptats: {0}', " ".join(problemes)) if problemes else '')


def opcions(db, bloc, ids):
    """Per a cada hora de la setmana, què passaria en portar-hi la classe o el càrrec triats."""
    h = Horari(db, bloc)
    if _es_carrec(ids):
        carrec = _Carrec(h, ids[0])
        destins = []
        for dia in range(len(DIES)):
            for num in h.nums:
                estat, problemes, intercanvi = carrec.pla(dia, num)
                destins.append({'dia': dia, 'franja': num, 'estat': estat, 'problemes': problemes,
                                'intercanvi': intercanvi})
        return {'destins': destins, 'ids': ids, 'durada': 1, 'classe': carrec.etiqueta}
    inici, durada, mogudes = h.tria(ids)
    destins = []
    for dia in range(len(DIES)):
        for pos, num in enumerate(h.nums):
            estat, problemes, intercanvi, _ = h.pla(ids, dia, pos)
            destins.append({'dia': dia, 'franja': num, 'estat': estat, 'problemes': problemes,
                            'intercanvi': intercanvi})
    return {'destins': destins, 'ids': [s['id'] for s in mogudes], 'durada': durada,
            'fixada': any(s['fixada'] for s in mogudes),
            'classe': ', '.join(_sense_repetits(f'{h.g(s["grup"])} · {h.m(s["materia"])}' for s in mogudes))}


def mou(db, bloc, ids, dia, franja):
    h = Horari(db, bloc)
    if dia not in range(len(DIES)) or franja not in h.nums:
        raise Error(t('Tria una hora de classe.'))
    if _es_carrec(ids):
        return _Carrec(h, ids[0]).mou(dia, franja)
    estat, problemes, intercanvi, canvis = h.pla(ids, dia, h.nums.index(franja))
    if estat == 'aqui':
        return t('No canvia res.')
    if estat == 'no':
        raise Error(problemes[0])
    antigues = {s['id']: (s['dia'], s['franja']) for s in h.del_bloc}
    fets = [[ident, *antigues[ident], d, h.nums[p]] for ident, (d, p) in canvis.items()]
    with db:
        db.executemany('update sessio set dia=?, franja=? where rowid=?', [(d, f, i) for i, _, _, d, f in fets])
        db.execute('insert into retoc(bloc, canvis) values(?,?)', (bloc, json.dumps(fets)))
        db.execute('update generat set retocat=1 where bloc=?', (bloc,))
    _, durada, mogudes = h.tria(ids)
    classe = ', '.join(_sense_repetits(f'{h.g(s["grup"])} · {h.m(s["materia"])}' for s in mogudes))
    fet = f'{classe}: {h._hora(mogudes[0]["dia"], mogudes[0]["pos"])} → {h._hora(dia, h.nums.index(franja))}'
    if intercanvi:
        fet += t(' (intercanvi amb {0})', ", ".join(intercanvi))
    return fet + (t('. Avisos acceptats: {0}', " ".join(problemes)) if problemes else '')


def fixa(db, bloc, ids, fixada):
    """Fixa la classe triada, o la deixa anar. Va sencera: totes les hores i tot el que hi va alhora."""
    h = Horari(db, bloc)
    if _es_carrec(ids):
        raise Error(t('Només es poden fixar classes.'))
    _, _, files = h.tria(ids)
    with db:
        db.executemany('update sessio set fixada=? where rowid=?', [(int(bool(fixada)), s['id']) for s in files])
    classe = ', '.join(_sense_repetits(f'{h.g(s["grup"])} · {h.m(s["materia"])}' for s in files))
    return f'{classe}: {h._hora(files[0]["dia"], min(s["pos"] for s in files))}'


def deixa_anar(db, bloc):
    """Treu totes les fixacions del bloc."""
    with db:
        db.execute('update sessio set fixada=0 where bloc=?', (bloc,))
    return str(bloc)


def desfes(db, bloc):
    """Torna enrere l'últim moviment del bloc."""
    fila = db.execute('select id, canvis from retoc where bloc=? order by id desc limit 1', (bloc,)).fetchone()
    if not fila:
        raise Error(t('No hi ha res per desfer.'))
    ident, canvis = fila[0], json.loads(fila[1])
    with db:
        if isinstance(canvis, dict):
            db.executemany('update carrec_fix set dia=?, franja=? where id=?',
                           [(dia, franja, i) for i, dia, franja in canvis['carrecs'] if dia is not None])
            db.executemany('delete from carrec_fix where id=?',
                           [(i,) for i, dia, _ in canvis['carrecs'] if dia is None])
        else:
            db.executemany('update sessio set dia=?, franja=? where rowid=?',
                           [(dia, franja, i) for i, dia, franja, _, _ in canvis])
        db.execute('delete from retoc where id=?', (ident,))
        if not db.execute('select 1 from retoc where bloc=?', (bloc,)).fetchone():
            db.execute('update generat set retocat=0 where bloc=?', (bloc,))
    return t('{0}: s\'ha desfet l\'últim moviment.', bloc)
