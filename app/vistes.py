"""Ensenya l'horari generat: l'estat d'un bloc, i les graelles per grup, docent, aula i guàrdies."""
from . import anterior, carrega, comprova, desiderates, fixades, genera, motor, plantejament, propostes, regles, sense_grup
from .dades import Error
from .idiomes import t

VISTES = ('grup', 'docent', 'aula', 'guardia')


def _sessions(db):
    camps = ('bloc', 'dia', 'franja', 'grup', 'materia', 'profs', 'aula', 'trimestre')
    return [dict(zip(camps, f)) for f in db.execute(f'select {",".join(camps)} from sessio')]


def _codis_de(sessio, vista):
    if vista == 'docent':
        return carrega._separa(sessio['profs'])
    codi = sessio['grup' if vista == 'grup' else 'aula']
    return [codi] if codi else []


def codis(db, bloc):
    """Els grups, docents i aules que surten a l'horari del bloc."""
    del_bloc = [s for s in _sessions(db) if s['bloc'] == bloc]
    llistes = {v: sorted({c for s in del_bloc for c in _codis_de(s, v)}) for v in ('grup', 'docent', 'aula')}
    # De guàrdies n'hi ha una sola graella per bloc.
    llistes['guardia'] = ['Guàrdies'] if del_bloc and sense_grup.demanades(db, bloc) else []
    return llistes


def estat(db, bloc):
    """Què es pot veure del bloc triat."""
    fila = db.execute('select quan, sense_forats, empremta from generat where bloc=?', (bloc,)).fetchone()
    try:
        p = plantejament.problema(db, bloc)
        plenes = plantejament.aules_plenes(db, p, plantejament.ocupat_per_altres_blocs(db, [bloc], p['franges']))
        avisos, empremta = [curt for curt, _ in plenes] + p['avisos_traduits'], plantejament.empremta(p)
    except Error as e:
        avisos, empremta = [str(e)], None  # el que ara impediria generar
    generat = None
    if fila:
        generat = {'quan': fila[0], 'sense_forats': bool(fila[1]), 'canviat': empremta != fila[2]}
    guardies, mancances = sense_grup.reparteix(db)
    del_bloc = {c for c, in db.execute('select codi from grups where bloc=?', (bloc,))}
    retocats = [b for b, in db.execute('select bloc from generat where retocat order by bloc')]
    return {'retocats': retocats, 'disponible': bool(motor.troba_fet()), 'generat': generat, 'codis': codis(db, bloc), 'avisos': avisos,
            'comprovacio': comprova.punts(db, bloc),
            'fixades': fixades.quantes(db, bloc), 'canvis': anterior.canvis(db, bloc) if fila else None,
            'propostes': propostes.llista(db, bloc, genera.empremta),
            'regles': regles.regles(db), 'travessa': regles.travessa_esbarjo(db, bloc),
            'guardies': {'docents': sense_grup.demanades(db, bloc), 'maxim': sense_grup.maxim(db),
                         'falten': sum(1 for b, _, _ in mancances if b == bloc)},
            'carrecs_sense_lloc': sense_grup.collocacio(db, guardies)[1],
            'departaments': sense_grup.departaments(db), 'reunions': sense_grup.reunions(db),
            'reunions_fixes': sense_grup.fixes(db),
            'franges': [f for f in carrega.franges(db) if f['tipus'] == 'classe'],
            'noms': regles.noms_docents(db),
            'incompleixen': desiderates.sense_complir(db, {p for s in _sessions(db) if s['bloc'] == bloc
                                                          for p in carrega._separa(s['profs'])}),
            'materies': sorted({a['materia'] for a in carrega.assignacions(db) if a['grup'] in del_bloc}),
            'vetades': {m: sorted(map(list, hores)) for m, hores in regles.vetades(db).items()}}


def _graella_de_guardies(db, bloc):
    """Qui fa guàrdia al bloc a cada hora, i quants en falten."""
    guardies, mancances = sense_grup.reparteix(db)
    noms = regles.noms_docents(db)

    def casella(franja, dia):
        docents = [p for b, d, f, p in guardies if (b, d, f) == (bloc, dia, franja)]
        falten = mancances.get((bloc, dia, franja), 0)
        if not docents and not falten:
            return []
        return [['\n'.join(regles.qui(p, noms) for p in docents) or t('Ningú'), t('En falten {0}', falten) if falten else '']]

    return {'files': [{'franja': f, 'caselles': [casella(f['num'], d) for d in range(len(regles.DIES))]}
                      for f in carrega.franges(db)]}


def graella(db, bloc, vista, codi):
    """La setmana d'un grup, docent o aula: per a cada franja i dia, les classes com a parelles de línies.

    Del docent i de l'aula surten les classes de tots els blocs; del grup, les del seu. Del docent també les
    guàrdies, les reunions i els càrrecs.
    """
    if vista not in VISTES:
        raise Error(t('Aquesta vista no existeix.'))
    if vista == 'guardia':
        return _graella_de_guardies(db, bloc)
    triades = {}
    for s in _sessions(db):
        if codi in _codis_de(s, vista) and (vista != 'grup' or s['bloc'] == bloc):
            # Els grups que van junts amb el mateix docent i aula es mostren en una sola entrada.
            clau = (s['trimestre'], s['materia'], s['profs'], s['aula'])
            triades.setdefault((s['franja'], s['dia']), {}).setdefault(clau, set()).add(s['grup'])

    noms = regles.noms_docents(db)
    nom_grup, nom_materia = carrega.noms(db, 'grups'), carrega.noms(db, 'materies')

    def linies(clau, grups):
        trimestre, materia, profs, aula = clau
        materia = nom_materia.get(materia, materia)
        if trimestre:
            materia = t('{0} · {1} trim.', materia, t(carrega.NOM_TRIMESTRE[trimestre]))
        profs = '\n'.join(regles.qui(p, noms) for p in profs.split(', ')) if profs else ''  # un a sota l'altre
        llista = sorted(nom_grup.get(g, g) for g in grups)  # un a sota l'altre, i la matèria a part
        que = ('\n' if len(llista) > 1 else ' · ').join(['\n'.join(llista), materia])
        primera, segona = {'grup': (materia, (profs, aula)), 'docent': (que, (aula,)), 'aula': (que, (profs,))}[vista]
        return [primera, ('\n' if '\n' in profs else ' · ').join(x for x in segona if x)]

    altres = {}  # (franja, dia) → guàrdies, reunions i càrrecs del docent
    if vista == 'docent':
        guardies = sense_grup.reparteix(db)[0]
        for b, dia, franja, p in guardies:
            if p == codi:
                altres[franja, dia] = [[t('Guàrdia'), b]]
        for (dia, franja), departament in sense_grup.dels_docents(db).get(codi, {}).items():
            altres.setdefault((franja, dia), []).extend([sense_grup.nom_reunio(titol), detall] for titol, detall in departament)
        for dia, franja, p, carrec in sense_grup.collocacio(db, guardies)[0]:
            if p == codi:
                altres.setdefault((franja, dia), []).append([carrec, t('Càrrec')])

    return {'files': [{'franja': f, 'caselles': [
        [linies(c, g) for c, g in sorted(triades.get((f['num'], d), {}).items())] + altres.get((f['num'], d), [])
        for d in range(len(regles.DIES))]} for f in carrega.franges(db)]}


def llista_de_sessions(db):
    """Totes les sessions generades, amb les reunions, les guàrdies i els càrrecs, per a la descàrrega completa."""
    franges = {f['num']: (i, f) for i, f in enumerate(carrega.franges(db))}
    nom_grup, nom_materia = carrega.noms(db, 'grups'), carrega.noms(db, 'materies')
    totes = [{**s, 'grup': nom_grup.get(s['grup'], s['grup']), 'materia': nom_materia.get(s['materia'], s['materia'])}
             for s in _sessions(db)]
    sense = lambda bloc, dia, franja, materia, profs: {
        'bloc': bloc, 'dia': dia, 'franja': franja, 'grup': '', 'materia': materia, 'profs': profs, 'aula': '',
        'trimestre': 0}
    if totes:
        guardies = sense_grup.reparteix(db)[0]
        totes += [sense(b, d, f, t('Guàrdia'), p) for b, d, f, p in guardies]
        totes += [sense('', d, f, carrec, p) for d, f, p, carrec in sense_grup.collocacio(db, guardies)[0]]
        for r in sense_grup.reunions(db):
            docents = [p for p, in db.execute('select codi from professorat where departament=? order by codi',
                                              (r['departament'],))]
            totes.append(sense('', r['dia'], r['franja'], t('Reunió de departament {0}', r['departament']),
                               ', '.join(docents)))
        totes += [sense('', r['dia'], franja, r['nom'],
                        t('Tot el professorat') if r['tots'] else ', '.join(r['docents']))
                  for r in sense_grup.fixes(db) for franja in r['franges']]
    sessions = sorted((s for s in totes if s['franja'] in franges),
                      key=lambda s: (s['bloc'], s['dia'], franges[s['franja']][0], s['grup'], s['trimestre']))
    noms = regles.noms_docents(db)
    return (['Bloc', 'Dia', 'Inici', 'Final', 'Grup', 'Matèria', 'Professor', 'Aula', 'Nom del professorat',
             'Trimestre'],
            [[s['bloc'], t(regles.DIES[s['dia']]), franges[s['franja']][1]['inici'], franges[s['franja']][1]['final'],
              s['grup'], s['materia'], s['profs'], s['aula'], regles.noms_de(s['profs'], noms), s['trimestre'] or '']
             for s in sessions])
