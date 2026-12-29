"""L'horari que hi havia abans de l'última generació: què ha canviat, i com tornar-hi.

Només se'n desa un. En tornar-hi, el que hi havia passa a ser l'anterior: sempre es pot tornar a canviar d'idea.
"""
import hashlib
import json
from collections import Counter

from . import carrega, regles
from .dades import Error
from .idiomes import nom_dia, t

CAMPS = {
    'sessio': ('rowid', 'bloc', 'dia', 'franja', 'grup', 'materia', 'profs', 'aula', 'trimestre', 'fixada'),
    'generat': ('bloc', 'quan', 'sense_forats', 'empremta', 'retocat'),
    'retoc': ('id', 'bloc', 'canvis'),
    'carrec_fix': ('id', 'codi', 'nom', 'dia', 'franja', 'bloc'),
}


def d_ara(db, bloc):
    """L'horari d'un bloc, o de tots si no se'n diu cap."""
    on, valors = ('', ()) if bloc is None else (' where bloc=?', (bloc,))
    return {'bloc': bloc, **{taula: db.execute(f'select {", ".join(camps)} from {taula}{on} order by rowid', valors).fetchall()
                             for taula, camps in CAMPS.items()}}


def esborra(db, bloc):
    """Treu l'horari d'un bloc, o tots. Qui la crida confirma els canvis (`with db`)."""
    for taula in CAMPS:
        db.execute(f'delete from {taula}' + ('' if bloc is None else ' where bloc=?'), () if bloc is None else (bloc,))


def desa(db, bloc):
    """Desa l'horari d'ara com a anterior, abans de substituir-lo. Qui la crida confirma els canvis."""
    ara = d_ara(db, bloc)
    db.execute('delete from anterior')
    if ara['generat']:
        db.execute('insert into anterior(contingut) values(?)', (json.dumps(ara, ensure_ascii=False),))


def _llegeix(db):
    """(l'horari anterior, la clau que el distingeix de qualsevol altre), o (None, '')."""
    fila = db.execute('select contingut from anterior').fetchone()
    return (json.loads(fila[0]), hashlib.sha256(fila[0].encode()).hexdigest()[:16]) if fila else (None, '')


def vigent(db, horari):
    """L'horari sense els càrrecs que, des que es va desar, s'han esborrat o han canviat de nom."""
    carrecs = set(db.execute('select codi, nom from carrec'))
    return {**horari, 'carrec_fix': [c for c in horari['carrec_fix'] if tuple(c[1:3]) in carrecs]}


def posa(db, horari):
    """Substitueix l'horari d'ara per aquest, i el d'ara queda com a anterior. Qui la crida confirma els canvis."""
    horari = vigent(db, horari)
    desa(db, horari['bloc'])
    esborra(db, horari['bloc'])
    nous = {}  # (taula, número de fila d'abans) → el d'ara, perquè encara es puguin desfer els retocs
    for taula in ('sessio', 'carrec_fix'):
        camps = CAMPS[taula][1:]
        for ident, *valors in horari[taula]:
            nous[taula, ident] = db.execute(f'insert into {taula}({", ".join(camps)}) values({",".join("?" * len(camps))})',
                                            valors).lastrowid
    db.executemany('insert into generat(bloc, quan, sense_forats, empremta, retocat) values(?,?,?,?,?)', horari['generat'])
    for _, bloc, canvis in horari['retoc']:
        canvis = json.loads(canvis)
        if isinstance(canvis, dict):
            canvis = {'carrecs': [[nous.get(('carrec_fix', i), 0), *r] for i, *r in canvis['carrecs']]}
        else:
            canvis = [[nous[('sessio', i)], *r] for i, *r in canvis if ('sessio', i) in nous]
        db.execute('insert into retoc(bloc, canvis) values(?,?)', (bloc, json.dumps(canvis)))


def torna(db, clau):
    """Canvia l'horari d'ara per l'anterior, si encara és el de la `clau` que s'ha ensenyat. Retorna'n els blocs."""
    with db:
        db.execute('begin immediate')
        vell, clau_d_ara = _llegeix(db)
        if not vell:
            raise Error(t('No hi ha cap horari anterior.'))
        if clau != clau_d_ara:
            raise Error(t('Mentrestant s\'ha generat un altre horari i l\'anterior ja no és el que veies. Torna-ho a mirar.'))
        posa(db, vell)
    return {'blocs': [g[0] for g in vell['generat']]}


def canvis(db, bloc):
    """Què ha canviat al bloc des de l'horari anterior, o None si no n'hi ha cap per comparar.

    Cada fila és una matèria d'un grup, amb les hores que ha deixat i les que ha agafat.
    """
    vell, clau_de_vell = _llegeix(db)
    if not vell or bloc not in [g[0] for g in vell['generat']]:
        return None
    ordre = {f['num']: (i, f['inici']) for i, f in enumerate(carrega.franges(db))}

    def hores(files):
        """{(grup, matèria, trimestre): les seves hores}, cada una amb els docents i l'aula."""
        resultat = {}
        for _, del_bloc, dia, franja, grup, materia, profs, aula, trimestre, _ in files:
            if del_bloc == bloc:
                resultat.setdefault((grup, materia, trimestre), Counter())[dia, franja, profs, aula] += 1
        return resultat

    abans, ara = hores(vell['sessio']), hores(d_ara(db, bloc)['sessio'])
    noms = regles.noms_docents(db)
    nom_grup, nom_materia = carrega.noms(db, 'grups'), carrega.noms(db, 'materies')
    files, grups, docents = [], set(), set()

    def text(quines, amb_detall):
        surt = []
        for dia, franja, profs, aula in sorted(quines.elements(), key=lambda h: (h[0], ordre.get(h[1], (99,)), *h[2:])):
            detall = ' · '.join(x for x in (profs, aula) if x)
            surt.append(f'{nom_dia(dia)} {ordre.get(franja, (0, "?"))[1]}' + (f' ({detall})' if amb_detall and detall else ''))
        return list(dict.fromkeys(surt))

    for clau in sorted(set(abans) | set(ara), key=lambda c: (nom_grup.get(c[0], c[0]), nom_materia.get(c[1], c[1]), c[2])):
        buit = Counter()
        deixa, agafa = abans.get(clau, buit) - ara.get(clau, buit), ara.get(clau, buit) - abans.get(clau, buit)
        if not deixa and not agafa:
            continue
        grup, materia, trimestre = clau
        materia = nom_materia.get(materia, materia)
        if trimestre:
            materia = t('{0} · {1} trim.', materia, t(carrega.NOM_TRIMESTRE[trimestre]))
        seus = {x for h in [*deixa, *agafa] for x in carrega._separa(h[2])}
        grups.add(grup)
        docents |= seus
        # El docent i l'aula només es diuen si també han canviat, o si han canviat entre les mateixes hores.
        qui_i_on = lambda quines: Counter(h[2:] for h in quines.elements())
        detall = bool(deixa and agafa) and (qui_i_on(deixa) != qui_i_on(agafa)
                                            or bool({h[:2] for h in deixa} & {h[:2] for h in agafa}))
        files.append({'grup': nom_grup.get(grup, grup), 'materia': materia,
                      'docents': ', '.join(regles.qui(x, noms) for x in sorted(seus)),
                      'abans': text(deixa, detall), 'ara': text(agafa, detall)})
    blocs = [g[0] for g in vell['generat']]
    # Si es van generar tots junts, també se substitueixen els blocs que abans no en tenien: es quedaran sense.
    sense = [b for b, in db.execute('select bloc from generat order by rowid') if vell['bloc'] is None and b not in blocs]
    return {'quan': next(g[1] for g in vell['generat'] if g[0] == bloc), 'clau': clau_de_vell, 'blocs': blocs, 'sense': sense,
            'files': files, 'grups': len(grups), 'docents': len(docents)}
