"""El que convé mirar abans de generar, aplegat en una sola llista. No impedeix generar: només ho avisa."""
from . import carrega, dades, plantejament, regles
from .idiomes import t


def punts(db, bloc):
    """[{titol, detalls, pestanya}] del bloc: què cal mirar i a quina pestanya de «Càrrega» s'arregla."""
    quadre = carrega.quadre(db)
    grups = {g['codi']: g for g in quadre['grups'] if g['bloc'] == bloc}
    files = [a for a in carrega.assignacions(db) if a['grup'] in grups]
    materies = carrega.noms(db, 'materies')
    hores = lambda fetes, previstes: t('{0} de {1} h', fetes, previstes)
    nom_grup = lambda g: g['nom'] or g['codi']
    classe = lambda a: f"{nom_grup(grups[a['grup']])} · {materies.get(a['materia'], a['materia'])}"

    no_quadren = []
    for g in grups.values():
        if g['assignades'] > g['disponibles']:
            no_quadren.append(f"{nom_grup(g)}: {hores(g['assignades'], g['disponibles'])} " + t('(no hi caben)'))
        elif g['assignades'] and g['previstes'] is not None and g['assignades'] != g['previstes']:
            no_quadren.append(f"{nom_grup(g)}: {hores(g['assignades'], g['previstes'])}")
    sense_docent = [classe(a) for a in files if not a['profs']]
    plantejament.posa_aules(files, grups)
    sense_aula = [classe(a) for a in files if not a['aula']] if dades.tot(db)['aules'] else []

    noms, seus = regles.noms_docents(db), {p for a in files for p in carrega._separa(a['profs'])}
    fan = [(d, d['assignades'] + d['lectius']) for d in quadre['docents'] if d['codi'] in seus]
    docent = lambda d, fetes: f"{regles.qui(d['codi'], noms)}: {hores(fetes, d['previstes'])}"
    llista = [
        (t('Grups sense cap assignació'), [nom_grup(g) for g in grups.values() if not g['assignades']], 'assignacions'),
        (t('Grups amb hores que no quadren'), no_quadren, 'grups'),
        (t('Assignacions sense docent'), sense_docent, 'assignacions'),
        (t('Assignacions sense aula'), sense_aula, 'assignacions'),
        (t('Docents amb més hores de les previstes'), [docent(d, n) for d, n in fan if n > d['previstes']], 'docents'),
        (t('Docents amb menys hores de les previstes'), [docent(d, n) for d, n in fan if n < d['previstes']], 'docents'),
        (t('Assignacions per revisar (de tots els blocs)'), quadre['avisos'], 'assignacions'),
    ]
    return [{'titol': titol, 'detalls': detalls, 'pestanya': pestanya} for titol, detalls, pestanya in llista if detalls]
