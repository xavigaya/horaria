"""Les hores sense grup: reunions, guàrdies i càrrecs.

Les reunions tenen dia i hora fixos i el generador les respecta. Les guàrdies i les hores de càrrec no es desen:
es reparteixen cada vegada a partir de l'horari generat, entre les hores lliures de cada docent. Només es desen les
hores de càrrec que s'han mogut a mà (`carrec_fix`).
"""
from collections import Counter

from . import carrecs, carrega, dades, desiderates
from .dades import Error, es_eso
from .idiomes import marca, t

DIES = 5
DEPARTAMENT = marca('Reunió de departament')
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
        raise Error(t('No hi ha professorat del departament «{0}».', departament))
    dia, franja = (str(x.get(c) if x.get(c) is not None else '') for c in ('dia', 'franja'))
    with db:
        if not dia:
            db.execute('delete from reunio where departament=?', (departament,))
            return
        if not (dia.isdecimal() and int(dia) < DIES and franja.isdecimal()
                and int(franja) in [f['num'] for f in _classes(db)]):
            raise Error(t('Tria un dia i una hora de classe.'))
        db.execute('insert or replace into reunio values(?,?,?)', (departament, int(dia), int(franja)))


def fixes(db):
    """Les altres reunions, amb les franges que ocupen i el professorat que hi va."""
    nums = [f['num'] for f in _classes(db)]
    professorat = [c for c, in db.execute('select codi from professorat order by codi')]
    existeixen = set(professorat)
    resultat = []
    for ident, nom, dia, franja, durada, tots, docents in db.execute(
            'select id, nom, dia, franja, durada, tots, docents from reunio_fixa order by dia, franja, nom'):
        if franja in nums:  # una franja esborrada ja no compta
            resultat.append({
                'id': ident, 'nom': nom, 'dia': dia, 'franja': franja, 'durada': durada, 'tots': bool(tots),
                'franges': nums[nums.index(franja):][:durada],
                'docents': professorat if tots else [c for c in carrega._separa(docents) if c in existeixen]})
    return resultat


def desa_fixa(db, x):
    """Crea una reunió fixa o, si porta `id`, la canvia."""
    nom = str(x.get('nom') or '').strip()
    if not nom:
        raise Error(t('Posa un nom a la reunió.'))
    nums = [f['num'] for f in _classes(db)]
    dia = carrega._enter(x.get('dia'), t('Dia'), 0, DIES - 1)
    franja = carrega._enter(x.get('franja'), t('Hora'), 1, 99)
    durada = carrega._enter(x.get('durada') or 1, t('Hores que dura'), 1, 6)
    if franja not in nums or nums.index(franja) + durada > len(nums):
        raise Error(t('A partir d\'aquesta hora no hi ha prou hores de classe.'))
    tots = bool(x.get('tots'))
    docents = [] if tots else x.get('docents') or []
    existeixen = {c for c, in db.execute('select codi from professorat')}
    if not isinstance(docents, list) or not all(c in existeixen for c in docents):
        raise Error(t('Hi ha algun docent que no existeix.'))
    if not (tots or docents):
        raise Error(t('Tria qui hi va, o marca «Tot el professorat».'))
    valors = (nom, dia, franja, durada, int(tots), ', '.join(docents))
    with db:
        if not x.get('id'):
            db.execute('insert into reunio_fixa(nom, dia, franja, durada, tots, docents) values(?,?,?,?,?,?)', valors)
        elif not db.execute('update reunio_fixa set nom=?, dia=?, franja=?, durada=?, tots=?, docents=? where id=?',
                            (*valors, x['id'])).rowcount:
            raise Error(t('Aquesta reunió ja no existeix.'))


def esborra_fixa(db, ident):
    with db:
        db.execute('delete from reunio_fixa where id=?', (ident,))


def nom_reunio(titol):
    """Com s'ensenya una reunió: la de departament la diu el programa; les altres, el centre."""
    return t(titol) if titol == DEPARTAMENT else titol


def dels_docents(db):
    """Per a cada docent amb reunions, {(dia, número de franja): [(títol, detall)]}."""
    resultat = {}

    def afegeix(codi, dia, franja, titol, detall):
        resultat.setdefault(codi, {}).setdefault((dia, franja), []).append((titol, detall))

    del_departament = {r['departament']: r for r in reunions(db)}
    for codi, d in db.execute('select codi, departament from professorat'):
        if d in del_departament:
            afegeix(codi, del_departament[d]['dia'], del_departament[d]['franja'], DEPARTAMENT, d)
    for r in fixes(db):
        for codi in r['docents']:
            for franja in r['franges']:
                afegeix(codi, r['dia'], franja, r['nom'], t('Reunió'))
    return resultat


# --- Guàrdies --------------------------------------------------------------------------------

def _ajust(db, clau, per_defecte):
    fila = db.execute('select valor from regla where clau=?', (clau,)).fetchone()
    return per_defecte if not fila or fila[0] is None else fila[0]


def demanades(db, bloc):
    """Docents de guàrdia que es volen a cada hora en què el bloc té classe."""
    return _ajust(db, f'guardia:{bloc}', 4 if es_eso(bloc) else 2)


def maxim(db):
    return _ajust(db, 'guardies_maxim', MAXIM_PER_DEFECTE)


def desa_guardies(db, x):
    bloc = x.get('bloc')
    if bloc not in dades.blocs(db):
        raise Error(t('Aquest bloc no existeix.'))
    docents = carrega._enter(x.get('docents'), t('Docents de guàrdia'), 0, 20)
    limit = carrega._enter(x.get('maxim'), t('Guàrdies per docent'), 0, 30)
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
    # Durant una reunió no es fa guàrdia. Les reunions no allarguen la presència: qui té classe al matí i reunió
    # a la tarda no fa guàrdies al mig.
    reunit = {}  # (docent, dia) → posicions
    for p, hores in dels_docents(db).items():
        for dia, franja in hores:
            reunit.setdefault((p, dia), set()).add(posicio[franja])

    # Tampoc a l'hora d'un càrrec posat a mà. No compta com a reunió: les seves hores ja són a `carrecs_dins`.
    amb_carrec = {(p, dia, posicio[franja]) for (p, _), hores in carrecs_fixats(db).items() for _, dia, franja in hores}

    # A les hores demanades: si són obligatòries, cap guàrdia; si no, només quan no hi ha ningú més.
    vetades = desiderates.caselles_demanades(db, nomes_obligatories=True)
    voldria = desiderates.caselles_demanades(db)
    volen = {bloc: demanades(db, bloc) for bloc, _, _ in cal}
    fetes, cobertes, guardies = Counter(), Counter(), []
    # Les guàrdies, les reunions i alguns càrrecs surten de les hores de permanència: qui ja les té plenes no
    # en fa, i ningú no passa del màxim de guàrdies.
    previstes = dict(db.execute('select codi, hores from prof_hores'))
    carrecs_dins = carrecs.hores(db, 'permanencia')
    hores_reunit = Counter()
    for (p, _), posicions in reunit.items():
        hores_reunit[p] += len(posicions)
    limit = {p: min(maxim(db), carrecs.maxim_permanencia(previstes.get(p, carrega.HORES_DOCENT))
                    - hores_reunit[p] - carrecs_dins[p])
             for p in set().union(*del_bloc.values())}
    # Primer ESO i Batxillerat, que tenen un mínim; després els cicles. Dins de cada part, una guàrdia per hora
    # a cada volta: si no n'hi ha prou, les que falten queden repartides.
    for part in (sorted(h for h in cal if es_eso(h[0])), sorted(h for h in cal if not es_eso(h[0]))):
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
                        if (seves and i not in seves and fetes[p] < limit[p]
                                and min(seves) - 1 <= i <= max(seves) + 1
                                and hora not in vetades.get(p, ()) and i not in reunit.get((p, dia), ()) and (p, dia, i) not in amb_carrec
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


# --- Càrrecs ---------------------------------------------------------------------------------

def carrecs_fixats(db):
    """Les hores de càrrec posades a mà: {(docent, càrrec): [(id, dia, franja)]}, tantes com hores té com a molt."""
    nums = {f['num'] for f in _classes(db)}  # una franja esborrada ja no compta
    fixats = {}
    for ident, codi, nom, dia, franja in db.execute('select id, codi, nom, dia, franja from carrec_fix order by id'):
        if franja in nums:
            fixats.setdefault((codi, nom), []).append((ident, dia, franja))
    return {(c['codi'], c['nom']): fixats[c['codi'], c['nom']][:c['hores']]
            for c in carrecs.tots(db) if (c['codi'], c['nom']) in fixats}


def collocacio(db, guardies=None):
    """Posa les hores de càrrec en hores lliures de l'horari generat, després de les guàrdies.

    Retorna (posades, sense_lloc): les posades són (dia, franja, docent, càrrec) i `sense_lloc`, les hores que
    no han cabut enlloc. Primer s'omplen forats, després hores just abans o després de les que ja té, i només
    si no hi ha més remei un dia sense classe o una hora que ha demanat lliure. Les mogudes a mà van on s'han posat.
    """
    classes = _classes(db)
    posicio = {f['num']: i for i, f in enumerate(classes)}
    feina = {}  # (docent, dia) → posicions amb classe, guàrdia o càrrec
    amb_horari = set()
    for dia, franja, profs in db.execute('select dia, franja, profs from sessio'):
        if franja in posicio:
            for p in carrega._separa(profs):
                feina.setdefault((p, dia), set()).add(posicio[franja])
                amb_horari.add(p)
    if not amb_horari:
        return [], 0
    for _, dia, franja, p in reparteix(db)[0] if guardies is None else guardies:
        feina[p, dia].add(posicio[franja])
    amb_classe = {p for profs, in db.execute('select profs from carrega') for p in carrega._separa(profs)}
    reunit = {(p, dia, posicio[franja]) for p, hores in dels_docents(db).items() for dia, franja in hores}
    vetades = desiderates.caselles_demanades(db, nomes_obligatories=True)
    voldria = desiderates.caselles_demanades(db)

    fixats = carrecs_fixats(db)
    for (p, _), hores in fixats.items():
        for _, dia, franja in hores:
            feina.setdefault((p, dia), set()).add(posicio[franja])

    posades, sense_lloc = [], 0
    for carrec in carrecs.tots(db):
        p = carrec['codi']
        if p in amb_classe and p not in amb_horari:
            continue  # encara no s'ha generat cap bloc on faci classe
        fixes_seves = fixats.get((p, carrec['nom']), [])
        posades += [(dia, franja, p, carrec['nom']) for _, dia, franja in fixes_seves]
        for _ in range(carrec['hores'] - len(fixes_seves)):
            opcions = []
            for dia in range(DIES):
                seves = feina.get((p, dia), set())
                for i, franja in enumerate(classes):
                    hora = (dia, franja['num'])
                    if i in seves or (p, dia, i) in reunit or hora in vetades.get(p, ()):
                        continue
                    if not seves:
                        lluny = len(classes)
                    elif min(seves) < i < max(seves):
                        lluny = 0
                    else:
                        lluny = min(abs(i - min(seves)), abs(i - max(seves)))
                    opcions.append((hora in voldria.get(p, ()), lluny, len(seves), dia, i))
            if not opcions:
                sense_lloc += 1
                continue
            *_, dia, i = min(opcions)
            feina.setdefault((p, dia), set()).add(i)
            posades.append((dia, classes[i]['num'], p, carrec['nom']))
    return posades, sense_lloc


def completa_quadre(db, docents):
    """Afegeix a les hores de cada docent els càrrecs, les reunions i les guàrdies."""
    lectius, dins = carrecs.hores(db, 'lectiva'), carrecs.hores(db, 'permanencia')
    reunions_de = {p: len(hores) for p, hores in dels_docents(db).items()}
    guardies = Counter(p for _, _, _, p in reparteix(db)[0])
    for d in docents:
        p = d['codi']
        d.update(lectius=lectius[p], reunions=reunions_de.get(p, 0), altres=dins[p], guardies=guardies[p],
                 maxim_permanencia=carrecs.maxim_permanencia(d['previstes']))
        d['permanencia'] = d['reunions'] + d['altres'] + d['guardies']
