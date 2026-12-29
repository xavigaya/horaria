"""Les classes fixades: en tornar a generar es queden on són.

Es fixen a «Retoca», i la marca és a cada hora de classe (`sessio.fixada`). En generar, se'n busca l'activitat: pot
haver canviat el docent o l'aula, però ha de continuar sent la mateixa matèria del mateix grup.
"""
import itertools
from collections import Counter

from . import carrega, regles
from .dades import Error
from .idiomes import nom_dia, t


def quantes(db, bloc):
    """Les hores de classe fixades d'un bloc. Les que van alhora compten una vegada per grup."""
    return db.execute('select count(*) from (select distinct dia, franja, grup, materia from sessio '
                      'where bloc=? and fixada)', (bloc,)).fetchone()[0]


def de_les_activitats(db, p, blocs):
    """({activitat: (dia, franja on comença)}, les hores fixades que ja no són a la càrrega)."""
    classes = [i for i, f in enumerate(p['franges']) if f['tipus'] == 'classe']
    pos = {p['franges'][i]['num']: k for k, i in enumerate(classes)}
    lliures = Counter()  # (grup, matèria, trimestre, docents, dia, posició) → hores fixades encara sense activitat
    for bloc, grup, materia, trimestre, profs, dia, franja in db.execute(
            'select bloc, grup, materia, trimestre, profs, dia, franja from sessio where fixada'):
        if bloc in blocs:
            lliures[grup, materia, trimestre, profs, dia, pos.get(franja, -1)] += 1
    llocs = {}
    if not lliures:
        return llocs, []
    activitats = sorted(enumerate(p['activitats'], 1), key=lambda a: -a[1][1])  # primer les més llargues
    for exactes in (True, False):  # primer, les que no han canviat gens
        for ident, (_, durada, hi_son) in activitats:
            if ident in llocs:
                continue
            files = [(a['grup'], a['materia'], a.get('trimestre', 0), a['profs']) for a in hi_son]
            for dia, inici in sorted({clau[4:] for clau, n in lliures.items() if n}):
                agafa = _agafa(lliures, files, dia, range(inici, inici + durada), exactes)
                if inici >= 0 and agafa:
                    lliures -= agafa
                    llocs[ident] = (dia, classes[inici])
                    break
    return llocs, sorted((clau[0], clau[1], clau[4], classes[clau[5]] if clau[5] >= 0 else -1) for clau in lliures.elements())


def _agafa(lliures, files, dia, posicions, exactes):
    """Les hores fixades que fan servir aquestes files en aquestes posicions, o None si no hi són."""
    if exactes:
        agafa = Counter((*fila, dia, pos) for fila in files for pos in posicions)
        return agafa if agafa <= lliures else None
    agafa = Counter()
    for grup, materia, trimestre, _ in files:
        seves = []
        for pos in posicions:
            una = next((clau for clau, n in lliures.items() if n > agafa[clau]
                        and (*clau[:3], *clau[4:]) == (grup, materia, trimestre, dia, pos)), None)
            if una:
                seves.append(una)
        if len(seves) == len(posicions):  # n'hi ha prou amb una de les que van alhora: potser les altres són noves
            agafa.update(seves)
    return agafa or None


def comprova(db, p, ocupat):
    """Atura de seguida el que el motor buscaria en va: una classe fixada on no pot ser."""
    llocs = p.get('fixades', {})
    if not llocs:
        return
    classes = [i for i, f in enumerate(p['franges']) if f['tipus'] == 'classe']
    noms, grups, materies = regles.noms_docents(db), carrega.noms(db, 'grups'), carrega.noms(db, 'materies')
    obligades = {x: {tuple(h) for obligatoria, hores in llista for h in hores if obligatoria}
                 for x, llista in p.get('desiderates', {}).items()}
    reunions = {x: {tuple(h) for h in hores} for x, hores in p.get('reunions', {}).items()}
    comparteixen = {frozenset(parella) for parella in p.get('comparteixen', ())}
    motius, a_cada_hora = [], {}

    def classe(ident):
        hi_son = p['activitats'][ident - 1][2]
        dia, inici = llocs[ident]
        que = ' + '.join(dict.fromkeys(f'{grups.get(a["grup"], a["grup"])} · {materies.get(a["materia"], a["materia"])}'
                                       for a in hi_son))
        return f'{que}, {nom_dia(dia)} {p["franges"][inici]["inici"]}'

    for ident, (dia, inici) in sorted(llocs.items()):
        _, durada, hi_son = p['activitats'][ident - 1]
        tira = classes[classes.index(inici):][:durada]
        docents = {x for a in hi_son for x in carrega._separa(a['profs'])}
        aules = {a['aula'] for a in hi_son if a['aula']}
        apunta = lambda motiu: motius.append(f'{classe(ident)}: {motiu}')
        if tira not in regles.tires(p['franges'], durada, str(ident) in p.get('travessen', ())):
            apunta(t('la sessió quedaria partida.'))
        if any(i not in p['hores_grup'][a['grup']] for a in hi_son for i in tira):
            apunta(t('és fora de les hores del grup.'))
        if any([dia, i] in p.get('vetades', {}).get(str(ident), ()) for i in tira):
            apunta(t('la matèria no es pot fer a aquesta hora.'))
        for x in sorted(docents):
            hores = {(dia, i) for i in tira}
            if hores & reunions.get(x, set()):
                apunta(t('{0} hi té una reunió o un càrrec.', regles.qui(x, noms)))
            if hores & obligades.get(x, set()):
                apunta(t('{0} hi té una desiderata obligatòria.', regles.qui(x, noms)))
            if hores & ocupat.get(('P', x), set()):
                apunta(t('{0} hi té classe en un altre bloc.', regles.qui(x, noms)))
        for aula in sorted(aules):
            if {(dia, i) for i in tira} & ocupat.get(('A', aula), set()):
                apunta(t('l\'aula {0} és ocupada per un altre bloc.', aula))
        seus = {a['grup'] for a in hi_son}
        for i in tira:
            a_cada_hora.setdefault((dia, i), []).append((ident, docents | {('A', x) for x in aules}, seus))
    for juntes in a_cada_hora.values():
        for (un, seus, g1), (altre, dels_altres, g2) in itertools.combinations(juntes, 2):
            if seus & dels_altres or g1 & g2 or any(frozenset((a, b)) in comparteixen for a in g1 for b in g2):
                motius.append(t('{0}: xoca amb {1}.', classe(un), classe(altre)))
    if motius:
        raise Error(t('Hi ha classes fixades que no poden ser on són. A «Retoca», mou-les o deixa-les anar:') + '\n'
                    + '\n'.join(dict.fromkeys(motius)))


def explica_soltes(db, p, soltes):
    """Les hores que estaven fixades i ja no són a la càrrega, per dir-ho a la pantalla."""
    grups, materies = carrega.noms(db, 'grups'), carrega.noms(db, 'materies')
    return [f'{grups.get(grup, grup)} · {materies.get(materia, materia)}, {nom_dia(dia)}'
            + (f' {p["franges"][i]["inici"]}' if i >= 0 else '') for grup, materia, dia, i in soltes]
