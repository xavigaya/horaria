"""Les hores sense grup: reunions de departament i guàrdies.

Les reunions tenen dia i hora fixos i el generador les respecta. Les guàrdies no es desen: es reparteixen cada
vegada a partir de l'horari generat, entre qui és al centre i no té classe aquella hora.
"""
from collections import Counter

from . import carrega, dades, desiderates
from .dades import BLOC_INICIAL, Error

DIES = 5
MAXIM_PER_DEFECTE = 5  # guàrdies d'un docent a la setmana


def _classes(db):
    return [f for f in carrega.franges(db) if f['tipus'] == 'classe']


# --- Reunions de departament -----------------------------------------------------------------

def departaments(db):
    return sorted({d for d, in db.execute('select departament from professorat') if d})


def reunions(db):
    nums = {f['num'] for f in _classes(db)}  # una franja esborrada ja no compta
    return [{'departament': d, 'dia': dia, 'franja': franja}
            for d, dia, franja in db.execute('select departament, dia, franja from reunio order by departament')
            if franja in nums]


def desa_reunio(db, x):
    """Posa dia i hora a la reunió d'un departament. Sense dia, el departament es queda sense reunió."""
    departament = str(x.get('departament') or '').strip()
    if departament not in departaments(db):
        raise Error(f'No hi ha professorat del departament «{departament}».')
    dia, franja = (str(x.get(c) if x.get(c) is not None else '') for c in ('dia', 'franja'))
    with db:
        if not dia:
            db.execute('delete from reunio where departament=?', (departament,))
            return
        if not (dia.isdecimal() and int(dia) < DIES and franja.isdecimal()
                and int(franja) in [f['num'] for f in _classes(db)]):
            raise Error('Tria un dia i una hora de classe.')
        db.execute('insert or replace into reunio values(?,?,?)', (departament, int(dia), int(franja)))


def dels_docents(db):
    """Per a cada docent amb reunió, {(dia, número de franja): departament}."""
    del_departament = {r['departament']: r for r in reunions(db)}
    return {codi: {(del_departament[d]['dia'], del_departament[d]['franja']): d}
            for codi, d in db.execute('select codi, departament from professorat') if d in del_departament}


# --- Guàrdies --------------------------------------------------------------------------------

def _ajust(db, clau, per_defecte):
    fila = db.execute('select valor from regla where clau=?', (clau,)).fetchone()
    return per_defecte if not fila or fila[0] is None else fila[0]


def demanades(db, bloc):
    """Docents de guàrdia que es volen a cada hora en què el bloc té classe."""
    return _ajust(db, f'guardia:{bloc}', 4 if bloc == BLOC_INICIAL else 2)


def maxim(db):
    return _ajust(db, 'guardies_maxim', MAXIM_PER_DEFECTE)


def desa_guardies(db, x):
    bloc = x.get('bloc')
    if bloc not in dades.blocs(db):
        raise Error('Aquest bloc no existeix.')
    docents = carrega._enter(x.get('docents'), 'Docents de guàrdia', 0, 20)
    limit = carrega._enter(x.get('maxim'), 'Guàrdies per docent', 0, 30)
    with db:
        db.execute('insert or replace into regla values(?,?)', (f'guardia:{bloc}', docents))
        db.execute('insert or replace into regla values(?,?)', ('guardies_maxim', limit))


def reparteix(db):
    """Reparteix les guàrdies dels blocs generats.

    Retorna (guàrdies, mancances): les guàrdies són (bloc, dia, franja, docent) i les mancances
    {(bloc, dia, franja): quants docents hi falten}. Fa guàrdia en un bloc qui hi té classe, i només entre dues
    hores que ja té aquell dia, o just abans o després: així ningú no ve ni s'espera només per la guàrdia.
    """
    classes = _classes(db)
    posicio = {f['num']: i for i, f in enumerate(classes)}
    ocupat = {}  # (docent, dia) → posicions on ja té feina
    del_bloc = {}  # bloc → docents que hi tenen classe
    cal = set()  # (bloc, dia, posició) on el bloc té alumnes
    for bloc, dia, franja, profs in db.execute('select bloc, dia, franja, profs from sessio'):
        if franja in posicio:
            cal.add((bloc, dia, posicio[franja]))
            for p in carrega._separa(profs):
                ocupat.setdefault((p, dia), set()).add(posicio[franja])
                del_bloc.setdefault(bloc, set()).add(p)
    for p, reunio in dels_docents(db).items():
        for dia, franja in reunio:
            ocupat.setdefault((p, dia), set()).add(posicio[franja])

    # A les hores demanades: si són obligatòries, cap guàrdia; si no, només quan no hi ha ningú més.
    vetades = desiderates.caselles_demanades(db, nomes_obligatories=True)
    voldria = desiderates.caselles_demanades(db)
    volen = {bloc: demanades(db, bloc) for bloc, _, _ in cal}
    limit, fetes, cobertes, guardies = maxim(db), Counter(), Counter(), []
    # Primer ESO i Batxillerat, que tenen un mínim; després els cicles. Dins de cada part, una guàrdia per hora
    # a cada volta: si no n'hi ha prou, les que falten queden repartides.
    for part in (sorted(h for h in cal if h[0] == BLOC_INICIAL), sorted(h for h in cal if h[0] != BLOC_INICIAL)):
        for en_demanades in (False, True):  # les hores demanades, només per al que encara falti
            canvis = True
            while canvis:
                canvis = False
                for bloc, dia, i in part:
                    if cobertes[bloc, dia, i] >= volen[bloc]:
                        continue
                    hora = (dia, classes[i]['num'])
                    opcions = []
                    for p in del_bloc.get(bloc, ()):
                        seves = ocupat.get((p, dia))
                        if (seves and i not in seves and fetes[p] < limit and min(seves) - 1 <= i <= max(seves) + 1
                                and hora not in vetades.get(p, ())
                                and (en_demanades or hora not in voldria.get(p, ()))):
                            entremig = min(seves) < i < max(seves)  # millor omplir un forat que allargar el dia
                            opcions.append((not entremig, fetes[p], p))
                    if opcions:
                        p = min(opcions)[2]
                        ocupat[p, dia].add(i)
                        fetes[p] += 1
                        cobertes[bloc, dia, i] += 1
                        guardies.append((bloc, dia, classes[i]['num'], p))
                        canvis = True
    mancances = {(bloc, dia, classes[i]['num']): volen[bloc] - cobertes[bloc, dia, i]
                 for bloc, dia, i in cal if volen[bloc] > cobertes[bloc, dia, i]}
    return sorted(guardies), mancances
