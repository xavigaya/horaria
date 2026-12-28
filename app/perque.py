"""Per què no surt un horari: què diu el motor, què passa si s'afluixa cada regla i què va més ple.

A la pantalla en surt una frase; tot el detall va al registre.
"""
import os
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from . import carrega, genera

ULTIMES = 40  # les sessions on el motor donava voltes quan s'ha aturat
MAXIM_AULES = 12  # les aules que es proven d'una en una
QUASI_PLE = 0.85  # a partir d'aquí, un docent o una aula surten a la llista
MAXIM_PLENS = 20
AULES = 'El que ho impedeix són les aules'


# --- El que escriu el FET ---------------------------------------------------------------------

def llegeix_fet(logs):
    """El que el FET deixa a la carpeta de registres: fins on ha arribat, on s'encalla i quins errors hi veu."""
    def text(nom):
        try:
            return (logs / nom).read_text(encoding='utf-8-sig', errors='replace')
        except OSError:
            return ''

    posades = [int(n) for n in re.findall(r'reached (\d+) activities placed', text('max_placed_activities.txt'))]
    encallada, _, voltes = text('difficult_activities.txt').partition('----------')
    ids = lambda t: [int(i) for i in re.findall(r'Id: (\d+)', t)]
    errors = [' '.join(e.split()) for e in re.findall(r'^Message: (.*?)^Button 0', text('errors.txt'), re.M | re.S)]
    return {'posades': max(posades, default=0), 'encallada': ids(encallada)[:1], 'voltes': ids(voltes),
            'errors': errors}


class _Noms:
    """Com es diu a la persona cada cosa del problema."""

    def __init__(self, db, p, del_fet):
        self.p = p
        self.docents, self.grups, self.materies = (
            genera.noms_docents(db), carrega.noms(db, 'grups'), carrega.noms(db, 'materies'))
        self.del_fet = {nom: self.recurs(*clau) for clau, nom in del_fet.items()}
        self.del_fet |= {f'M{unitat}': self.classe(hi_son) for unitat, _, hi_son in p['activitats']}
        self.del_fet |= {f'C{n}': ' i '.join(self.recurs('G', g) for g in parella)
                         for n, parella in enumerate(p.get('comparteixen', []))}

    def recurs(self, tipus, codi):
        if tipus == 'P':
            return genera._qui(codi, self.docents)
        return f'Aula {codi}' if tipus == 'A' else self.grups.get(codi, codi)

    def classe(self, hi_son):
        return ' + '.join(dict.fromkeys(f'{self.recurs("G", a["grup"])} · {self.materies.get(a["materia"], a["materia"])}'
                                        for a in hi_son))

    def sessio(self, ident):
        if ident > len(self.p['activitats']):
            return 'una classe ja posada d\'un altre bloc'
        _, durada, hi_son = self.p['activitats'][ident - 1]
        qui = _recursos(hi_son)
        return ', '.join([f'{self.classe(hi_son)} ({durada} h)',
                          *(self.recurs(*r) for r in sorted(qui, reverse=True))])

    def tradueix(self, error):
        """Un error del FET. Els més habituals, en català; la resta, tal com els diu, amb els noms de veritat."""
        trobat = re.match(r'Cannot optimize for teacher (\w+), because the number of hours for teacher is (\d+) and you '
                          r'have only (\d+) free slots', error)
        if trobat:
            qui, cal, te = trobat.groups()
            return f'{self.del_fet.get(qui, qui)} necessita {cal} hores i només en té {te} de disponibles.'
        return 'El motor diu, en anglès: ' + re.sub(r'\b[PAGMC]\d+\b', lambda m: self.del_fet.get(m[0], m[0]), error)


def _recursos(hi_son):
    """Els docents i les aules d'una sessió: {('P', codi), ('A', codi)}."""
    return ({('P', x) for a in hi_son for x in carrega._separa(a['profs'])}
            | {('A', a['aula']) for a in hi_son if a['aula']})


# --- Què va ple -------------------------------------------------------------------------------

def _ocupacio(p, ocupat):
    """[(hores que cal fer, hores que hi ha, recurs, quan)] del tros del dia més ple de cada docent i aula."""
    fora = {recurs: set(hores) for recurs, hores in ocupat.items()}
    for quines in ('reunions', 'lliures'):
        for x, hores in p.get(quines, {}).items():
            fora.setdefault(('P', x), set()).update(map(tuple, hores))
    sessions = {}  # recurs → [(hores on es pot fer, durada)]
    for _, durada, hi_son in p['activitats']:
        poden = frozenset.intersection(*(frozenset(p['hores_grup'][a['grup']]) for a in hi_son))
        for recurs in _recursos(hi_son):
            sessions.setdefault(recurs, []).append((poden, durada))
    resultat = []
    for recurs, llista in sessions.items():
        trossos = {poden for poden, _ in llista}
        pitjor = None
        for tros in trossos | {a | b for a in trossos for b in trossos}:
            cal = sum(durada for poden, durada in llista if poden <= tros)
            caben = carrega.DIES * len(tros) - sum(1 for _, i in fora.get(recurs, ()) if i in tros)
            clau = (cal / caben if caben > 0 else 1000 + cal, cal)
            if not pitjor or clau > pitjor[0]:
                pitjor = (clau, cal, caben, recurs, tros)
        resultat.append(pitjor)
    resultat.sort(key=lambda x: (x[0], x[3]), reverse=True)
    return [(cal, caben, recurs, _quan(p, tros)) for _, cal, caben, recurs, tros in resultat]


def _quan(p, tros):
    tarda = {p['franges'][i]['inici'] >= carrega.INICI_TARDA for i in tros}
    return 'a la tarda' if tarda == {True} else 'al matí' if tarda == {False} else 'en tot el dia'


# --- Què passa si s'afluixa -------------------------------------------------------------------

def _sense_aules(p, quines=None):
    """El problema sense mirar les aules, o sense mirar-ne només algunes."""
    treu = lambda a: {**a, 'aula': ''} if quines is None or a['aula'] in quines else a
    return {**p, 'activitats': [(u, durada, [treu(a) for a in hi_son]) for u, durada, hi_son in p['activitats']]}


def _proves(p, sense_forats):
    """[(què es treu, què es diu si llavors surt, problema, sense forats, amb primera hora)], per ordre de preferència."""
    proves = []

    def prova(que, si_surt, canvis, forats=sense_forats, primera=True):
        proves.append((que, si_surt, {**p, **canvis}, forats, primera))

    if p.get('lliures'):
        prova('Sense les desiderates obligatòries', 'Si treus alguna desiderata obligatòria, sí que n\'hi ha.', {'lliures': {}})
    if p['primera']:
        prova('Sense començar cada dia a primera hora',
              'Si algun grup no ha de començar cada dia a primera hora, sí que n\'hi ha: '
              'canvia-ho a «Càrrega», «Hores per grup».', {}, primera=False)
    if p.get('regles'):
        prova('Sense les regles del professorat', 'Si afluixes les regles del professorat, sí que n\'hi ha.', {'regles': {}})
    if p.get('reunions'):
        prova('Sense les reunions', 'Si treus o mous alguna reunió, sí que n\'hi ha.', {'reunions': {}})
    if p.get('vetades'):
        prova('Sense les «Matèries a certes hores»',
              'Si permets més hores a «Matèries a certes hores», sí que n\'hi ha.', {'vetades': {}})
    if p.get('comparteixen'):
        prova('Sense mirar els alumnes dels desdoblaments',
              'El que ho impedeix són els desdoblaments: els alumnes que comparteixen no poden anar a tot. Revisa a '
              '«Càrrega», «Hores per grup», les seves hores i fins a quina hora fan classe.', {'comparteixen': []})
    if any(a['aula'] for _, _, hi_son in p['activitats'] for a in hi_son):
        prova('Sense mirar les aules', f'{AULES}: si no es miren, sí que n\'hi ha. '
              'Passa classes de les més plenes a unes altres.', _sense_aules(p))
    if sense_forats:
        prova('Amb hores lliures entremig als grups',
              'Si desmarques «Els grups sense hores lliures entremig», sí que n\'hi ha.', {}, False, False)
    return proves


def _executa(proves, ocupat, segons):
    """Fa unes quantes proves alhora, deixant un processador lliure. Retorna si surt cada una."""
    alhora = max(1, min(8, (os.cpu_count() or 2) - 1))
    with ThreadPoolExecutor(alhora) as fils:
        return list(fils.map(lambda x: bool(genera._col_loca(x[2], ocupat, x[3], x[4], segons)), proves))


# --- L'explicació -----------------------------------------------------------------------------

def explica(db, p, ocupat, sense_forats, segons, blocs, informe):
    """(la frase per a la pantalla, tot el detall per al registre)."""
    noms = _Noms(db, p, informe.get('noms', {}))
    plens = _ocupacio(p, ocupat)
    impossibles = [x for x in plens if x[0] > x[1]]
    proves = _proves(p, sense_forats)
    surten = _executa(proves, ocupat, segons)

    linies = ['QUÈ S\'HA DEMANAT', *_que_es_demana(p, blocs, sense_forats), '', 'ON S\'HA ENCALLAT EL MOTOR',
              *_on_s_encalla(p, noms, informe), '',
              f'QUÈ PASSA SI S\'AFLUIXA UNA SOLA COSA (fins a {segons} segons cada prova)']
    resultat = lambda surt: 'SURT' if surt else 'tampoc surt'
    linies += [f'· {que}: {resultat(surt)}.' for (que, *_), surt in zip(proves, surten)]
    culpables = []  # les aules que, sense mirar-ne només una, ja deixen que surti l'horari
    if any(surt and que == 'Sense mirar les aules' for (que, *_), surt in zip(proves, surten)):
        aules = [codi for _, _, (tipus, codi), _ in plens if tipus == 'A'][:MAXIM_AULES]
        d_una = [(aula, '', _sense_aules(p, {aula}), sense_forats, True) for aula in aules]
        surten_aules = _executa(d_una, ocupat, segons)
        linies += [f'· Sense mirar només l\'aula {aula}: {resultat(surt)}.' for aula, surt in zip(aules, surten_aules)]
        culpables = [aula for aula, surt in zip(aules, surten_aules) if surt]
    if not any(surten):
        linies.append('Cap prova surt: hi ha més d\'una causa, o cal més temps.')

    linies += ['', 'ELS DOCENTS I LES AULES MÉS PLENS (hores de classe, de les que tenen disponibles)']
    llista = [x for x in plens if x[0] >= QUASI_PLE * x[1]]
    linies += [f'· {noms.recurs(*recurs)}: {cal} de {max(caben, 0)} h {quan}{" — NO HI CABEN" if cal > caben else ""}'
               for cal, caben, recurs, quan in llista[:MAXIM_PLENS]] or ['Cap no passa del 85 %.']
    if len(llista) > MAXIM_PLENS:
        linies.append(f'… i {len(llista) - MAXIM_PLENS} més per sobre del 85 %.')

    motiu = next((si_surt for (_, si_surt, *_), surt in zip(proves, surten) if surt), '')
    if culpables and motiu.startswith(AULES):
        motiu = (f'{AULES}: si no es mira la {culpables[0]}, sí que n\'hi ha. Passa\'n alguna classe a una altra '
                 'aula, a «Càrrega».')
    if impossibles:
        cal, caben, recurs, quan = impossibles[0]
        motiu = (f'{noms.recurs(*recurs)} té {cal} hores de classe {quan} i només {max(caben, 0)} de disponibles. '
                 + motiu).strip()
    motiu = motiu or 'Revisa les hores del professorat, les aules i les hores de cada grup.'
    return motiu, '\n'.join(linies)


def _que_es_demana(p, blocs, sense_forats):
    regles = p.get('regles', {})
    hores = sum(durada for _, durada, _ in p['activitats'])
    linies = [f'Blocs: {", ".join(blocs)}. Classes per posar: {len(p["activitats"])} ({hores} h).',
              f'Els grups sense hores lliures entremig: {"sí" if sense_forats else "no"}. '
              f'Grups que comencen cada dia a primera hora: {len(p["primera"])}.']
    if regles:
        noms = {'forats': 'màxim d\'hores lliures a la setmana', 'minim': 'mínim d\'hores al dia'}
        linies.append('Regles del professorat: ' + ', '.join(f'{noms.get(k, k)}, {v}' for k, v in regles.items()) + '.')
    if p.get('lliures'):
        linies.append(f'Docents amb desiderates obligatòries: {len(p["lliures"])}.')
    return linies


def _on_s_encalla(p, noms, informe):
    total = len(p['activitats'])
    linies = [noms.tradueix(e) for e in dict.fromkeys(informe.get('errors', ()))]
    if linies:
        return ['El motor no ha ni començat, perquè hi ha dades que no quadren:', *(f'· {x}' for x in linies)]
    if not informe.get('posades'):
        return ['El motor no n\'ha dit res.']
    posades = min(informe['posades'], total)
    linies.append(f'En {informe["segons"]} segons ha arribat a posar {posades} de {total} classes, començant per les més '
                  'difícils.')
    linies += [f'La que no ha pogut posar: {noms.sessio(i)}.' for i in informe['encallada']]
    ultimes = [i for i in informe['voltes'][-ULTIMES:] if i <= total]
    if ultimes:
        comptes = {'P': Counter(), 'A': Counter(), 'G': Counter()}
        for i in ultimes:
            hi_son = p['activitats'][i - 1][2]
            for tipus, codi in _recursos(hi_son) | {('G', a['grup']) for a in hi_son}:
                comptes[tipus][codi] += 1
        linies.append(f'Al final donava voltes a {len(ultimes)} classes que es disputen les mateixes hores. Hi surten més:')
        for tipus, titol in (('P', 'Docents'), ('A', 'Aules'), ('G', 'Grups')):
            mes = [f'{noms.recurs(tipus, codi)} ({n})' for codi, n in comptes[tipus].most_common(6) if n > 1]
            if mes:
                linies.append(f'· {titol}: {", ".join(mes)}')
        linies.append('Les últimes classes que provava de posar:')
        linies += list(dict.fromkeys(f'· {noms.sessio(i)}' for i in reversed(ultimes)))[:10]
    return linies
