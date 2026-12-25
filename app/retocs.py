"""Retocs a mà: moure classes d'un horari generat, avisant del que es trenca.

El que es mou és sempre tot el que ha d'anar junt: les files «Alhora», la codocència i totes les hores d'una
sessió llarga. Si a l'hora on va el grup té una altra classe, s'intercanvien. Els avisos no impedeixen el canvi:
direcció decideix. Les guàrdies i els càrrecs es tornen a repartir sols.
"""
import json
from collections import Counter

from . import carrega, genera, desiderates, sense_grup
from .dades import Error

DIES = genera.DIES
CAMPS = ('id', 'bloc', 'dia', 'franja', 'grup', 'materia', 'profs', 'aula', 'trimestre')


def _sense_repetits(llista):
    return list(dict.fromkeys(llista))


class Horari:
    """L'horari d'un bloc i tot el que cal per saber què passa si es mou una classe."""

    def __init__(self, db, bloc):
        self.db, self.bloc = db, bloc
        fila = db.execute('select sense_forats from generat where bloc=?', (bloc,)).fetchone()
        if not fila:
            raise Error('Aquest bloc encara no té horari. Genera\'l primer.')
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

        self.alhora, self.llarga = {}, {}  # per (grup, matèria, docents, trimestre)
        for a in carrega.assignacions(db):
            clau = (a['grup'], a['materia'], a['profs'], a['trimestre'])
            self.alhora[clau] = a['alhora'].casefold()
            parts = [int(p) for p in a['repartiment'].split('+')] if a['repartiment'] else [1]
            self.llarga[clau] = max(parts + [self.llarga.get(clau, 1)])

        self.noms = genera.noms_docents(db)
        self.reunions = sense_grup.dels_docents(db)
        self.obligades = desiderates.caselles_demanades(db, nomes_obligatories=True)
        self.demanades = desiderates.caselles_demanades(db)
        self.vetades = genera.vetades(db)
        grups = [g for g in carrega.quadre(db)['grups'] if g['bloc'] == bloc]
        self.hores_grup = {g['codi']: {pos[f['num']] for f in carrega.hores_del_grup(
            classes, g['torn'], g['desde'], g['fins'])} for g in grups}
        self.primera = {g['codi'] for g in grups if g['primera']}
        self.travessa = genera.travessa_esbarjo(db, bloc)
        self.regles = genera.regles(db)

    # --- Què va junt ----------------------------------------------------------------------------

    @staticmethod
    def _clau(s):
        return s['grup'], s['materia'], s['profs'], s['trimestre']

    def _van_juntes(self, a, b):
        etiqueta = self.alhora.get(self._clau(a))
        if etiqueta and etiqueta == self.alhora.get(self._clau(b)):
            return True
        return bool(set(carrega._separa(a['profs'])) & set(carrega._separa(b['profs']))
                    and (a['materia'], a['aula']) == (b['materia'], b['aula']) and carrega.coincideixen(a, b))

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
        triades = [s for s in self.del_bloc if s['id'] in ids]
        if not triades or len({(s['dia'], s['pos']) for s in triades}) != 1:
            raise Error('Aquesta classe ja no és on era. Torna-la a triar.')
        return self.sencera(triades[0]['dia'], triades[0]['pos'], triades)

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
            return 'no', ['No hi ha prou hores seguides.'], [], {}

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
                return 'no', [f'{s["grup"]} hi té una sessió de {n} hores de {s["materia"]}: tria-la a ella.'], [], {}
            desplacades += [s for s in files if s not in desplacades]

        lliures = [h for h in de if h not in a]
        ocupen = [h for h in a if h not in de]
        canvis = {s['id']: a[de.index((s['dia'], s['pos']))] for s in mogudes}
        canvis |= {s['id']: lliures[ocupen.index((s['dia'], s['pos']))] for s in desplacades}
        abans = Counter((self._clau(s), s['aula'], (s['dia'], s['pos'])) for s in mogudes + desplacades)
        if abans == Counter((self._clau(s), s['aula'], canvis[s['id']]) for s in mogudes + desplacades):
            return 'aqui', [], [], {}  # s'intercanviarien dues classes iguals: no canviaria res
        fora = _sense_repetits(f'{s["grup"]} no fa classe a aquesta hora (es tria a «Càrrega», «Hores per grup»).'
                               for s in mogudes + desplacades if canvis[s['id']][1] not in self.hores_grup[s['grup']])
        if fora:
            return 'no', fora, [], {}
        problemes = self._problemes(mogudes + desplacades, canvis)
        intercanvi = _sense_repetits(f'{s["grup"]} · {s["materia"]}' for s in desplacades)
        return ('avis' if problemes else 'be'), problemes, intercanvi, canvis

    def _problemes(self, mogudes, canvis):
        problemes = []
        qui = lambda p: genera._qui(p, self.noms)
        quietes = [s for s in self.totes if s['id'] not in canvis]
        for s in mogudes:
            dia, pos = canvis[s['id']]
            num = self.nums[pos]
            altres = [o for o in quietes if (o['dia'], o['pos']) == (dia, pos) and carrega.coincideixen(s, o)]
            for p in carrega._separa(s['profs']):
                problemes += [f'{qui(p)} ja té {o["grup"]} ({o["materia"]}) a aquesta hora.'
                              for o in altres if p in carrega._separa(o['profs'])]
                problemes += [f'{qui(p)} té «{titol}» a aquesta hora.'
                              for titol, _ in self.reunions.get(p, {}).get((dia, num), ())]
                if (dia, num) in self.obligades.get(p, ()):
                    problemes.append(f'{qui(p)} ha de tenir aquesta hora lliure (desiderata obligatòria).')
                elif (dia, num) in self.demanades.get(p, ()):
                    problemes.append(f'{qui(p)} ha demanat tenir aquesta hora lliure.')
            if s['aula']:
                problemes += [f'L\'aula {s["aula"]} ja l\'ocupa {o["grup"]}.' for o in altres if o['aula'] == s['aula']]
            problemes += [f'{s["grup"]} ja té {o["materia"]} a aquesta hora.' for o in altres
                          if o['grup'] == s['grup']]
            if (dia, num) in self.vetades.get(s['materia'], ()):
                problemes.append(f'{s["materia"]} no es pot fer a aquesta hora.')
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
            if len(tira) > 1 and tira not in genera._tires(self.franges, len(tira), self.travessa):
                problemes.append(f'La sessió de {materia} de {grup} quedaria partida per l\'esbarjo.')
        return problemes

    def _dels_grups(self, mogudes, noves):
        problemes = []
        for grup in sorted({s['grup'] for s in mogudes}):
            for dia in range(len(DIES)):
                abans, despres = ([s for s in files if s['grup'] == grup and s['dia'] == dia]
                                  for files in (self.totes, noves))
                antes, ara = {s['pos'] for s in abans}, {s['pos'] for s in despres}
                nom = DIES[dia].lower()
                if self.sense_forats and _forats(ara) > _forats(antes):
                    problemes.append(f'{grup} quedaria amb hores lliures entremig el {nom}.')
                disponibles = self.hores_grup.get(grup)
                if grup in self.primera and disponibles and ara:
                    primera = min(disponibles)
                    if primera not in ara and (primera in antes or not antes):
                        problemes.append(f'{grup} no començaria a primera hora el {nom}.')
                for materia in sorted({s['materia'] for s in mogudes if s['grup'] == grup}):
                    quantes = [len({s['pos'] for s in files if s['materia'] == materia}) for files in (abans, despres)]
                    maxim = max((self.llarga.get(self._clau(s), 1) for s in despres if s['materia'] == materia),
                                default=1)
                    if quantes[1] > max(quantes[0], maxim):
                        problemes.append(f'{grup} tindria {materia} més d\'una vegada el {nom}.')
        return problemes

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
            qui = genera._qui(p, self.noms)
            if maxim is not None:
                reunit = [{pos for pos, num in enumerate(self.nums) if (dia, num) in self.reunions.get(p, {})}
                          for dia in range(len(DIES))]
                antes, ara = (sum(_forats(d, reunit[i]) for i, d in enumerate(s)) for s in setmanes)
                if ara > max(maxim, antes):
                    problemes.append(f'{qui} tindria {ara} hores lliures entre classes (el màxim és {maxim}).')
            if minim is not None and sum(map(len, despres)) >= minim:
                for dia in range(len(DIES)):
                    if 0 < len(despres[dia]) < minim and not 0 < len(abans[dia]) < minim:
                        problemes.append(f'{qui} només tindria {len(despres[dia])} h de classe el '
                                         f'{DIES[dia].lower()}.')
        return problemes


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
        raise Error('Per retocar, tria la vista per grup o per docent.')
    seves = [s for s in h.totes if (s['grup'] == codi and s['bloc'] == bloc if vista == 'grup'
                                    else codi in carrega._separa(s['profs']))]
    caselles = {}  # (dia, pos) → {(bloc, trimestre, matèria, docents, aula): sessions}
    for s in seves:
        clau = (s['bloc'], s['trimestre'], s['materia'], s['profs'], s['aula'])
        caselles.setdefault((s['dia'], s['pos']), {}).setdefault(clau, []).append(s)

    def entrada(clau, files):
        del_bloc, trimestre, materia, profs, aula = clau
        if trimestre:
            materia = f'{materia} · {carrega.NOM_TRIMESTRE[trimestre]} trim.'
        qui = ', '.join(genera._qui(p, h.noms) for p in profs.split(', ')) if profs else ''
        grups = ', '.join(sorted({s['grup'] for s in files}))
        text, detall = (materia, (qui, aula)) if vista == 'grup' else (f'{grups} · {materia}', (aula,))
        # Les d'altres blocs es veuen, però es mouen triant el seu bloc.
        return {'text': text, 'detall': ' · '.join(x for x in detall if x),
                'ids': [s['id'] for s in files] if del_bloc == bloc else []}

    def fixes(dia, num):
        if vista != 'docent':
            return []
        return [{'text': titol, 'detall': detall, 'ids': []}
                for titol, detall in h.reunions.get(codi, {}).get((dia, num), ())]

    pos = {num: i for i, num in enumerate(h.nums)}
    return {'files': [{'franja': f, 'caselles': [] if f['tipus'] != 'classe' else [
        [entrada(c, files) for c, files in sorted(caselles.get((d, pos[f['num']]), {}).items())] + fixes(d, f['num'])
        for d in range(len(DIES))]} for f in h.franges],
        'desfer': db.execute('select count(*) from retoc where bloc=?', (bloc,)).fetchone()[0]}


def opcions(db, bloc, ids):
    """Per a cada hora de la setmana, què passaria en portar-hi la classe triada."""
    h = Horari(db, bloc)
    inici, durada, mogudes = h.tria(ids)
    destins = []
    for dia in range(len(DIES)):
        for pos, num in enumerate(h.nums):
            estat, problemes, intercanvi, _ = h.pla(ids, dia, pos)
            destins.append({'dia': dia, 'franja': num, 'estat': estat, 'problemes': problemes,
                            'intercanvi': intercanvi})
    return {'destins': destins, 'ids': [s['id'] for s in mogudes], 'durada': durada,
            'classe': ', '.join(_sense_repetits(f'{s["grup"]} · {s["materia"]}' for s in mogudes))}


def mou(db, bloc, ids, dia, franja):
    h = Horari(db, bloc)
    if dia not in range(len(DIES)) or franja not in h.nums:
        raise Error('Tria una hora de classe.')
    estat, problemes, _, canvis = h.pla(ids, dia, h.nums.index(franja))
    if estat == 'aqui':
        return
    if estat == 'no':
        raise Error(problemes[0])
    antigues = {s['id']: (s['dia'], s['franja']) for s in h.del_bloc}
    fets = [[ident, *antigues[ident], d, h.nums[p]] for ident, (d, p) in canvis.items()]
    with db:
        db.executemany('update sessio set dia=?, franja=? where rowid=?', [(d, f, i) for i, _, _, d, f in fets])
        db.execute('insert into retoc(bloc, canvis) values(?,?)', (bloc, json.dumps(fets)))
        db.execute('update generat set retocat=1 where bloc=?', (bloc,))


def desfes(db, bloc):
    """Torna enrere l'últim moviment del bloc."""
    fila = db.execute('select id, canvis from retoc where bloc=? order by id desc limit 1', (bloc,)).fetchone()
    if not fila:
        raise Error('No hi ha res per desfer.')
    ident, canvis = fila
    with db:
        db.executemany('update sessio set dia=?, franja=? where rowid=?',
                       [(dia, franja, i) for i, dia, franja, _, _ in json.loads(canvis)])
        db.execute('delete from retoc where id=?', (ident,))
        if not db.execute('select 1 from retoc where bloc=?', (bloc,)).fetchone():
            db.execute('update generat set retocat=0 where bloc=?', (bloc,))
