"""Genera l'horari d'un bloc amb el FET i en fa les graelles per grup, docent i aula.

El FET (AGPL) és un programa lliure que s'executa a part; aquí no hi ha codi seu. No rep cap codi del centre:
docents, aules, grups i matèries hi van amb noms neutres.
"""
import datetime
import hashlib
import itertools
import json
import os
import shutil
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from . import carrega, dades, desiderates, perque, sense_grup
from .dades import Error
from .idiomes import en_catala, marca, t

DIES = ('Dilluns', 'Dimarts', 'Dimecres', 'Dijous', 'Divendres')
SEGONS = 120  # temps màxim per trobar una solució
SEGONS_DIAGNOSTIC = 15  # temps per esbrinar quina regla ho impedeix
SEGONS_PREFERENCIA = 10  # temps de cada prova amb preferències
SEGONS_PREFERENCIES = 150  # temps total per anar-ne afegint
PES_DIES_DIFERENTS = 95  # les sessions d'una matèria en dies diferents: gairebé sempre
VISTES = ('grup', 'docent', 'aula', 'guardia')


def troba_fet():
    """El motor FET: el que diu FET_CL, el que ve amb l'instal·lador (carpeta `fet`) o el que hi hagi a l'ordinador."""
    inclos = shutil.which('fet-cl', path=Path(__file__).parent.parent / 'fet' / 'bin')
    return os.environ.get('FET_CL') or inclos or shutil.which('fet-cl')


# --- Les regles del centre -------------------------------------------------------------------

# Cada regla: (mínim, màxim) del valor. Sense valor, la regla no s'aplica.
REGLES = {
    'forats': (0, 20),  # hores lliures entre classes d'un docent, com a màxim per setmana
    'minim': (2, 6),  # hores de classe d'un docent el dia que en té
}


def regles(db):
    desades = dict(db.execute('select clau, valor from regla'))
    return {clau: desades.get(clau) for clau in REGLES}


def desa_regles(db, x):
    with db:
        for clau, (menys, mes) in REGLES.items():
            valor = str(x.get(clau) if x.get(clau) is not None else '').strip()
            if valor and not (valor.isdigit() and menys <= int(valor) <= mes):
                raise Error(t('La regla ha de ser un número del {0} al {1}.', menys, mes))
            db.execute('insert or replace into regla values(?,?)', (clau, int(valor) if valor else None))


def travessa_esbarjo(db, bloc):
    """Si les sessions de més d'una hora del bloc poden tenir l'esbarjo al mig. De sèrie, només als cicles."""
    fila = db.execute('select valor from regla where clau=?', (f'esbarjo:{bloc}',)).fetchone()
    return not dades.es_eso(bloc) if not fila or fila[0] is None else bool(fila[0])


def desa_esbarjo(db, x):
    bloc = x.get('bloc')
    if bloc not in dades.blocs(db):
        raise Error(t('Aquest bloc no existeix.'))
    with db:
        db.execute('insert or replace into regla values(?,?)', (f'esbarjo:{bloc}', int(bool(x.get('travessa')))))


def _tires(franges, durada, travessa):
    """Les tires de franges de classe que pot ocupar una sessió.

    Han de ser seguides; si es permet travessar l'esbarjo, n'hi ha prou que no passin del matí a la tarda.
    """
    classes = [i for i, f in enumerate(franges) if f['tipus'] == 'classe']
    tarda = lambda i: franges[i]['inici'] >= carrega.INICI_TARDA
    segueix = lambda a, b: b == a + 1 or (travessa and tarda(a) == tarda(b))
    tires = [classes[k:k + durada] for k in range(len(classes) - durada + 1)]
    return [t for t in tires if all(segueix(a, b) for a, b in zip(t, t[1:]))]


def vetades(db):
    """Per a cada matèria amb hores limitades, {(dia, número de franja)} on no es pot fer."""
    classes = {f['num'] for f in carrega.franges(db) if f['tipus'] == 'classe'}
    hores = {}
    for materia, dia, franja in db.execute('select materia, dia, franja from materia_vetada'):
        if franja in classes:  # una franja esborrada ja no compta
            hores.setdefault(materia, set()).add((dia, franja))
    return hores


def desa_vetades(db, x):
    """Substitueix les hores on una matèria no es pot fer. `vetades` és una llista de [dia, franja]."""
    materia = str(x.get('materia') or '')
    if not db.execute('select 1 from materies where codi=?', (materia,)).fetchone():
        raise Error(t('No existeix la matèria «{0}».', materia))
    classes = {f['num'] for f in carrega.franges(db) if f['tipus'] == 'classe'}
    noves = x.get('vetades')
    if not isinstance(noves, list) or not all(
            isinstance(h, list) and len(h) == 2 and h[0] in range(len(DIES)) and h[1] in classes for h in noves):
        raise Error(t('Aquestes hores no són vàlides.'))
    with db:
        db.execute('delete from materia_vetada where materia=?', (materia,))
        db.executemany('insert into materia_vetada values(?,?,?)', [(materia, dia, franja) for dia, franja in noves])


# --- Què s'ha de col·locar -------------------------------------------------------------------

def _unitats(files, bloc_de):
    """Les files que es col·loquen juntes."""
    unitats = {}
    for a in files:  # el mateix nom d'«Alhora» a dos blocs no vol dir que vagin junts
        unitats.setdefault((bloc_de[a['grup']], a['alhora'].casefold()) if a['alhora'] else a['id'], []).append(a)
    return list(unitats.values())


def _blocs_d_hores(hores, mida):
    return [mida] * (hores // mida) + ([hores % mida] if hores % mida else [])


def repartiments(db, files, bloc_de, hi_cap=lambda unitat, mida: True):
    """{id de la fila: durades de les seves sessions}.

    El «Repartiment» escrit mana. Sense, les hores s'ajunten en blocs de les «Hores al dia» de la matèria (1 a ESO
    i Batxillerat i 2 als cicles si no s'hi diu res). `hi_cap` diu si un bloc d'aquella mida es pot col·locar.
    """
    de_la_materia = dict(db.execute('select codi, hores_dia from materies'))
    parts = {}
    for unitat in _unitats(files, bloc_de):
        escrits = {}  # hores → repartiment: les files «Alhora» sense el seu segueixen el d'una altra
        for a in unitat:
            if a['repartiment']:
                parts[a['id']] = sorted(map(int, a['repartiment'].split('+')), reverse=True)
                escrits.setdefault(a['hores'], parts[a['id']])
        mida = min(int(de_la_materia.get(a['materia']) or (1 if dades.es_eso(bloc_de[a['grup']]) else 2))
                   for a in unitat)
        while mida > 1 and not hi_cap(unitat, mida):
            mida -= 1
        # Les files «Alhora» amb més hores que una altra allarguen les seves sessions, perquè continuïn coincidint.
        fets, abans, sequencia = {}, 0, []
        for hores in sorted({a['hores'] for a in unitat if not a['repartiment'] and a['hores'] not in escrits}):
            sequencia = sequencia + _blocs_d_hores(hores - abans, mida)
            fets[hores], abans = sequencia, hores
        for a in unitat:
            if not a['repartiment']:
                parts[a['id']] = escrits.get(a['hores']) or fets[a['hores']]
    return parts


def _activitats(files, bloc_de, durades):
    """Ajunta les files que van alhora. Cada activitat és (unitat, durada, files que hi participen)."""
    activitats = []
    for unitat, grup in enumerate(_unitats(files, bloc_de)):
        parts = [durades[a['id']] for a in grup]
        for i in range(max(map(len, parts))):
            hi_son = [(a, p[i]) for a, p in zip(grup, parts) if i < len(p)]
            if len({d for _, d in hi_son}) > 1:
                raise Error(t('Les files amb «Alhora» {0} no es poden fer coincidir: posa-hi el mateix '
                              'repartiment.', grup[0]["alhora"]))
            activitats.append((unitat, hi_son[0][1], [a for a, _ in hi_son]))
    return activitats


def _comprova_alhora(activitats, nom_materia):
    """Les files que van alhora es col·loquen juntes: aquí es mira que ningú no hagi de ser a dos llocs.

    Retorna els avisos de coses que poden ser correctes però convé mirar: {en català: en l'idioma triat}.
    """
    avisos = {}
    for _, _, hi_son in activitats:
        if len(hi_son) < 2:
            continue
        nom = hi_son[0]['alhora']
        for trimestre in carrega.NOM_TRIMESTRE:  # el que es fa en trimestres diferents no coincideix mai
            ara = [a for a in hi_son if a.get('trimestre', trimestre) == trimestre]
            aules, materies = {}, {}
            for a in ara:
                for p in carrega._separa(a['profs']):
                    materies.setdefault(p, set()).add(nom_materia.get(a['materia'], a['materia']))
                    if a['aula']:
                        aules.setdefault(p, set()).add(a['aula'])
            for p, on in sorted(aules.items()):
                if len(on) > 1:
                    raise Error(t('Alhora «{0}»: el docent {1} hauria de ser a la vegada a les aules '
                                  '{2}.', nom, p, t(' i ').join(sorted(on))))
            for a, b in itertools.combinations(ara, 2):
                docents = set(carrega._separa(a['profs'])) & set(carrega._separa(b['profs']))
                if a['aula'] and a['aula'] == b['aula'] and a['materia'] != b['materia'] and not docents:
                    raise Error(t('Alhora «{0}»: {1} i {2} no es poden fer a la vegada a l\'aula {3} amb '
                                  'docents diferents.',
                                  nom, nom_materia.get(a["materia"], a["materia"]), nom_materia.get(b["materia"], b["materia"]), a["aula"]))
            text = marca('Alhora «{0}»: el docent {1} hi fa {2} a la vegada. Comprova-ho.')
            for p, m in materies.items():
                if len(m) > 1:
                    avisos[en_catala(text, nom, p, ' i '.join(sorted(m)))] = t(text, nom, p, t(' i ').join(sorted(m)))
    return dict(sorted(avisos.items()))


def noms_docents(db):
    """{codi: nom} del professorat que en té."""
    return {codi: nom for codi, nom in db.execute('select codi, nom from professorat') if nom}


def _qui(codi, noms):
    return f'{codi} ({noms[codi]})' if codi in noms else codi


def noms_de(codis, noms):
    """Els noms d'una llista de codis com «P001, P002»."""
    return ', '.join(noms[c] for c in codis.split(', ') if c in noms)


def _comprova_primera_hora(activitats, primera, hores_grup, noms, nom_grup):
    """Atura de seguida un cas impossible que el FET buscaria en va durant minuts.

    Si totes les classes d'uns grups que comencen cada dia a primera hora són d'un mateix docent (o a una mateixa
    aula), cada dia de classe de cada grup gasta una primera hora d'aquest docent, i només n'hi ha una per dia.
    """
    d_un = {}  # (docent o aula, franja inicial) → {grup: dies que necessita}
    for grup in primera:
        seves = [(u, hi_son) for u, _, hi_son in activitats if any(a['grup'] == grup for a in hi_son)]
        if not seves or not hores_grup[grup] or any({a['grup'] for a in hi_son} != {grup} for _, hi_son in seves):
            continue  # els grups que van junts amb altres poden compartir la mateixa primera hora
        recursos = [{('docent', p) for a in hi_son for p in carrega._separa(a['profs'])}
                    | {('aula', a['aula']) for a in hi_son if a['aula']} for _, hi_son in seves]
        # Les sessions d'una matèria van en dies diferents: la que en té més marca els dies.
        unitats = [u for u, _ in seves]
        dies = min(carrega.DIES, max(unitats.count(u) for u in unitats))
        for recurs in set.intersection(*recursos):
            d_un.setdefault((recurs, hores_grup[grup][0]), {})[grup] = dies
    for ((tipus, codi), _), grups in sorted(d_un.items()):
        total = sum(grups.values())
        if total > carrega.DIES:
            valors = (_qui(codi, noms) if tipus == 'docent' else codi,
                      ', '.join(sorted(nom_grup.get(g, g) for g in grups)), total, carrega.DIES)
            text = (t('El docent {0} és l\'únic de {1}, que han de començar cada dia a primera hora: serien {2} primeres '
                      'hores i la setmana només té {3} dies.', *valors) if tipus == 'docent' else
                    t('L\'aula {0} és l\'única de {1}, que han de començar cada dia a primera hora: serien {2} primeres '
                      'hores i la setmana només té {3} dies.', *valors))
            raise Error(text + ' ' + t('Posa «Comença cada dia a la primera hora: No» a algun d\'aquests grups (a '
                                       '«Càrrega», «Hores per grup»).'))


def aules_plenes(db, p, ocupat):
    """Les aules amb més hores de classe que hores on es poden fer, segons les hores dels grups que hi van.

    Es mira per trossos del dia: les classes que només poden anar dins d'un tros (per exemple el matí) han de
    cabre en les hores d'aquell tros. Retorna, per a cada aula plena, (què s'ensenya, explicació per al registre).
    """
    de_l_aula = {}  # aula → [(hores on es pot fer, durada, files que hi van)]
    for _, durada, hi_son in p['activitats']:
        poden = frozenset.intersection(*(frozenset(p['hores_grup'][a['grup']]) for a in hi_son))
        for aula in {a['aula'] for a in hi_son if a['aula']}:
            de_l_aula.setdefault(aula, []).append((poden, durada, [a for a in hi_son if a['aula'] == aula]))
    nom_grup, nom_materia = carrega.noms(db, 'grups'), carrega.noms(db, 'materies')
    plenes = []
    for aula, llista in sorted(de_l_aula.items()):
        trossos = {poden for poden, _, _ in llista}
        pitjor = None  # (hores que sobren, -mida, tros, hi caben, ocupades per altres blocs, classes)
        for tros in trossos | {a | b for a in trossos for b in trossos}:
            dins = [(durada, files) for poden, durada, files in llista if poden <= tros]
            fora = sum(1 for _, i in ocupat.get(('A', aula), ()) if i in tros)
            caben = carrega.DIES * len(tros) - fora
            sobren = sum(durada for durada, _ in dins) - caben
            if sobren > 0 and (not pitjor or (sobren, -len(tros)) > pitjor[:2]):
                pitjor = (sobren, -len(tros), tros, caben, fora, dins)
        if not pitjor:
            continue
        sobren, _, tros, caben, fora, dins = pitjor
        cal = caben + sobren
        tarda = {p['franges'][i]['inici'] >= carrega.INICI_TARDA for i in tros}
        quan = (t('a la tarda') if tarda == {True} else t('al matí') if tarda == {False}
                else t('a les hores dels seus grups'))
        curt = (t('L\'aula {0} necessita {1} hores {2} i només n\'hi caben {3}: en sobren {4}. Passa\'n a '
                  'una altra aula (a «Càrrega») o canvia el torn d\'algun grup («Hores per grup»).',
                  aula, cal, quan, caben, sobren))

        grups = {}  # grup → {matèria: hores}
        for durada, files in dins:
            for grup, materia in sorted({(a['grup'], a['materia']) for a in files}):
                materies = grups.setdefault(nom_grup.get(grup, grup), {})
                nom = nom_materia.get(materia, materia)
                materies[nom] = materies.get(nom, 0) + durada
        linies = [t('Aula {0}: {1} h de classe {2} ({3}–{4}), hi caben {5} h, en sobren {6}.',
                    aula, cal, quan, p["franges"][min(tros)]["inici"], p["franges"][max(tros)]["final"], caben, sobren)]
        if fora:
            linies.append(t('Els horaris d\'altres blocs ja hi ocupen {0} h.', fora))
        for grup, materies in sorted(grups.items()):
            linies.append(f'· {grup} ({sum(materies.values())} h): '
                          + '; '.join(f'{m} {h} h' for m, h in sorted(materies.items())))
        plenes.append((curt, '\n'.join(linies)))
    return plenes


def problema(db, *blocs):
    """Tot el que cal per generar un bloc, o uns quants alhora, comprovat."""
    franges = carrega.franges(db)
    grups = {g['codi']: g for g in carrega.quadre(db)['grups'] if g['bloc'] in blocs}
    files = [a for a in carrega.assignacions(db) if a['grup'] in grups]
    if not files:
        raise Error(t('Aquest bloc no té cap assignació. Afegeix-ne al pas «Càrrega».'))
    for a in files:
        if not a['trimestre']:  # així els horaris sense trimestres no consten com a canviats
            del a['trimestre']

    def grup_sencer(a):
        return not any(b is not a and b['grup'] == a['grup'] and b['alhora'].casefold() == a['alhora'].casefold()
                       and carrega.coincideixen(a, b) for b in files)

    for a in files:
        # Sense aula pròpia, la del grup; les que van alhora no, perquè el grup es reparteix. Les que es
        # relleven per trimestres sí: cada vegada hi és el grup sencer.
        if not a['aula'] and (not a['alhora'] or a.get('trimestre') and grup_sencer(a)):
            a['aula'] = grups[a['grup']]['aula']

    classes = [i for i, f in enumerate(franges) if f['tipus'] == 'classe']
    index = {f['num']: i for i, f in enumerate(franges)}
    hores_grup = {codi: [index[f['num']] for f in carrega.hores_del_grup(
        [franges[i] for i in classes], g['torn'], g['desde'], g['fins'])] for codi, g in grups.items()}
    # Els desdoblaments comparteixen alumnes amb el grup sencer: no poden tenir classe a la mateixa hora.
    origens = {codi: g['origens'] for codi, g in grups.items() if g['origens']}
    amb_feina = {a['grup'] for a in files}
    comparteixen = carrega.parelles(origens, amb_feina)
    sobren = carrega.no_hi_caben(grups.values(), [franges[i] for i in classes], origens)
    if sobren:
        raise Error('\n'.join(sobren) + t('\nRevisa «Càrrega»: les hores assignades o fins a quina hora '
                                          'fan classe.'))
    limitades = vetades(db)
    bloc_de = {codi: g['bloc'] for codi, g in grups.items()}

    def hi_cap(unitat, mida):
        """Si hi ha alguna tira de `mida` hores, dins de les dels grups i de les de la matèria."""
        comunes = set.intersection(*(set(hores_grup[a['grup']]) for a in unitat))
        vet = {(dia, index[franja]) for a in unitat for dia, franja in limitades.get(a['materia'], ())}
        travessa = travessa_esbarjo(db, bloc_de[unitat[0]['grup']])
        return any(set(t) <= comunes and not any((dia, i) in vet for i in t)
                   for dia in range(len(DIES)) for t in _tires(franges, mida, travessa))

    activitats = _activitats(files, bloc_de, repartiments(db, files, bloc_de, hi_cap))

    nom_grup, nom_materia = carrega.noms(db, 'grups'), carrega.noms(db, 'materies')
    fora = {}  # activitat → hores on no es pot fer, per les matèries que porta
    travessen = []  # sessions de més d'una hora que poden tenir l'esbarjo al mig
    ocupades = {}  # hores que aquest bloc demana a cada grup, docent i aula
    for ident, (_, durada, hi_son) in enumerate(activitats, 1):
        for tipus, codis in (('grup', {a['grup'] for a in hi_son}),  # les aules, a aules_plenes
                             ('docent', {p for a in hi_son for p in carrega._separa(a['profs'])})):
            for codi in codis:
                ocupades[tipus, codi] = ocupades.get((tipus, codi), 0) + durada
        travessa = durada > 1 and travessa_esbarjo(db, grups[hi_son[0]['grup']]['bloc'])
        if travessa:
            travessen.append(str(ident))
        tires = _tires(franges, durada, travessa)
        for a in hi_son:
            if not any(set(t) <= set(hores_grup[a['grup']]) for t in tires):
                raise Error(t('El grup {0} no té {1} hores seguides{2}, per a la matèria {3}.',
                              nom_grup.get(a["grup"], a["grup"]), durada,
                              '' if travessa else t(', sense esbarjo'), nom_materia.get(a["materia"], a["materia"])))
        vet = {(dia, index[franja]) for a in hi_son for dia, franja in limitades.get(a['materia'], ())}
        if vet:
            comunes = set.intersection(*(set(hores_grup[a['grup']]) for a in hi_son))
            if not any(set(t) <= comunes and not any((dia, i) in vet for i in t)
                       for dia in range(len(DIES)) for t in tires):
                materies = t(' i ').join(sorted({nom_materia.get(a['materia'], a['materia']) for a in hi_son}))
                raise Error(t('La matèria {0} no té cap hora possible: revisa «Matèries a certes hores» '
                              'i les hores del grup.', materies))
            fora[str(ident)] = sorted([dia, i] for dia, i in vet)
    for (tipus, codi), hores in sorted(ocupades.items()):
        caben = carrega.DIES * len(hores_grup[codi] if tipus == 'grup' else classes)
        if hores > caben:
            raise Error(t('El docent {0} necessita {1} hores i només n\'hi caben {2}.',
                          _qui(codi, noms_docents(db)), hores, caben) if tipus == 'docent' else
                        t('El grup {0} necessita {1} hores i només n\'hi caben {2}.', codi, hores, caben))

    for _, _, hi_son in activitats:
        van = {a['grup'] for a in hi_son}
        for un, altre in comparteixen:
            if un in van and altre in van:
                raise Error(t('Alhora «{0}»: {1} és un desdoblament de {2} i no poden tenir classe a la '
                              'mateixa hora.',
                              hi_son[0]["alhora"], nom_grup.get(altre, altre), nom_grup.get(un, un)))
    avisos = _comprova_alhora(activitats, nom_materia)
    primera = sorted(codi for codi, g in grups.items() if g['primera'])
    # Qui fa un desdoblament pot començar el dia amb el grup sencer, i al revés: aquests no s'hi compten.
    lligats = {codi for parella in comparteixen for codi in parella}
    _comprova_primera_hora(activitats, [g for g in primera if g not in lligats], hores_grup, noms_docents(db), nom_grup)
    p = {'franges': franges, 'hores_grup': hores_grup, 'activitats': activitats, 'avisos': list(avisos),
         'avisos_traduits': list(avisos.values()), 'primera': primera}
    r = {clau: valor for clau, valor in regles(db).items() if valor is not None}
    if comparteixen:
        p['comparteixen'] = [list(x) for x in comparteixen]
    if r:  # només quan n'hi ha, perquè els horaris fets sense regles no constin com a canviats
        p['regles'] = r
    docents = {x for a in files for x in carrega._separa(a['profs'])}
    reunions = {x: sorted([dia, index[franja]] for dia, franja in hores)
                for x, hores in sense_grup.dels_docents(db).items() if x in docents}
    if reunions:
        p['reunions'] = reunions
    demanades = {}  # docent → [obligatòria, hores que vol lliures] de cada petició
    for x, llista in desiderates.de_cadascu(db).items():
        if x not in docents or not llista:
            continue
        demanades[x] = [[obligatoria, sorted([dia, index[num]] for dia, num in caselles)]
                        for _, _, caselles, obligatoria in llista]
    for x in sorted(docents):
        vetades_x = {(dia, i) for obligatoria, hores in demanades.get(x, ()) if obligatoria for dia, i in hores}
        vetades_x |= {(dia, i) for dia, i in reunions.get(x, ())}
        caben = carrega.DIES * len(classes) - len(vetades_x)
        if ocupades.get(('docent', x), 0) > caben:
            raise Error(t('El docent {0} necessita {1} hores i, amb les reunions i les desiderates obligatòries, '
                          'només n\'hi caben {2}.', _qui(x, noms_docents(db)), ocupades['docent', x], caben))
    # A les hores d'una reunió de tothom, un grup amb tot el professorat posat no pot tenir classe.
    de_tots = {(r['dia'], index[franja]) for r in sense_grup.fixes(db) if r['tots'] for franja in r['franges']}
    for codi, hores in sorted(hores_grup.items()):
        caben = carrega.DIES * len(hores) - sum(1 for _, i in de_tots if i in hores)
        if (ocupades.get(('grup', codi), 0) > caben
                and all(a['profs'] for a in files if a['grup'] == codi)):
            raise Error(t('El grup {0} necessita {1} hores i, amb les reunions de tot el professorat, només n\'hi '
                          'caben {2}.', nom_grup.get(codi, codi), ocupades['grup', codi], caben))
    if demanades:
        p['desiderates'] = demanades
    if fora:
        p['vetades'] = fora
    if travessen:
        p['travessen'] = travessen
    return p


def _empremta(p):
    """Canvia si canvia res del que s'ha fet servir per generar. L'idioma no hi compta."""
    p = {clau: valor for clau, valor in p.items() if clau != 'avisos_traduits'}
    return hashlib.sha256(json.dumps(p, sort_keys=True).encode()).hexdigest()


def _ocupat_per_altres_blocs(db, blocs, franges):
    """Les hores que docents i aules ja tenen als horaris generats dels blocs que no es toquen."""
    index = {f['num']: i for i, f in enumerate(franges)}
    ocupat = {}
    for bloc, dia, franja, profs, aula in db.execute('select bloc, dia, franja, profs, aula from sessio'):
        if bloc not in blocs and franja in index:
            for recurs in [('P', p) for p in carrega._separa(profs)] + ([('A', aula)] if aula else []):
                ocupat.setdefault(recurs, set()).add((dia, index[franja]))
    return ocupat


def _amb_carrecs_a_ma(db, p, bloc):
    """El problema d'un bloc, sense classe a les hores de càrrec mogudes a mà des d'un altre: van com les reunions."""
    index = {f['num']: i for i, f in enumerate(p['franges'])}
    docents = {x for _, _, hi_son in p['activitats'] for a in hi_son for x in carrega._separa(a['profs'])}
    reunions = {x: list(hores) for x, hores in p.get('reunions', {}).items()}
    for codi, dia, franja in db.execute('select codi, dia, franja from carrec_fix where bloc<>?', (bloc,)):
        if codi in docents and franja in index:
            reunions.setdefault(codi, []).append([dia, index[franja]])
    return {**p, 'reunions': reunions} if reunions else p


# --- El fitxer del FET -----------------------------------------------------------------------

def _node(pare, nom, text=None):
    node = ET.SubElement(pare, nom)
    if text is not None:
        node.text = str(text)
    return node


def _omple(pare, camps):
    """`camps` és una llista de (nom, valor); un valor que és una llista fa un node amb fills."""
    for nom, valor in camps:
        if isinstance(valor, list):
            _omple(_node(pare, nom), valor)
        else:
            _node(pare, nom, valor)


def _restriccio(llista, tipus, camps=(), pes=100):
    _omple(_node(llista, tipus), [('Weight_Percentage', pes), *camps, ('Active', 'true'), ('Comments', None)])


def escriu(p, ocupat, sense_forats, amb_primera, cami):
    """Escriu el fitxer del FET i retorna com s'hi diu cada docent, aula i grup. Al FET només hi ha les hores de classe: l'hora H0 és la primera franja de classe."""
    classes = [i for i, f in enumerate(p['franges']) if f['tipus'] == 'classe']
    hora_fet = {i: f'H{k}' for k, i in enumerate(classes)}
    caselles_fet = lambda etiqueta, caselles: [
        (etiqueta, [('Day', DIES[d]), ('Hour', hora_fet[h])]) for d, h in sorted(caselles)]
    ocupat = {recurs: {(d, h) for d, h in hores if h in hora_fet} for recurs, hores in ocupat.items()}
    arrel = ET.Element('fet', version='7.0.8')
    _omple(arrel, [('Mode', 'Official'), ('Institution_Name', 'Centre'), ('Comments', None)])
    _omple(arrel, [('Days_List', [('Number_of_Days', len(DIES))] + [('Day', [('Name', d)]) for d in DIES])])
    _omple(arrel, [('Hours_List', [('Number_of_Hours', len(classes))]
                    + [('Hour', [('Name', h)]) for h in hora_fet.values()])])

    noms = {}
    nom = lambda tipus, codi: noms.setdefault((tipus, codi), f'{tipus}{len(noms)}')
    # Les aules van com si fossin docents: així cap no pot tenir dues classes a la mateixa hora.
    activitats = [(unitat, durada,
                   sorted({nom('P', x) for a in hi_son for x in carrega._separa(a['profs'])}
                          | {nom('A', a['aula']) for a in hi_son if a['aula']}),
                   sorted({nom('G', a['grup']) for a in hi_son}))
                  for unitat, durada, hi_son in p['activitats']]

    # Amb regles del professorat, les hores que un docent ja té en altres blocs hi van com a classes fixades:
    # així compten per als forats i per al mínim del dia. Si no, n'hi ha prou de marcar-les com a ocupades.
    # Les reunions no: el FET no compta com a forat una hora no disponible, i una reunió a la tarda no ha de
    # convertir en forats les hores del migdia.
    regles_prof = p.get('regles', {})
    docents = [clau for clau in noms if clau[0] == 'P']
    fixes = [(noms[clau], dia, hora) for clau in docents for dia, hora in sorted(ocupat.get(clau, ()))
             ] if regles_prof else []
    hores_docent = {noms[clau]: 0 for clau in docents}
    for x in [x for _, durada, profs, _ in activitats for x in profs * durada] + [x for x, _, _ in fixes]:
        if x in hores_docent:
            hores_docent[x] += 1

    # Els alumnes que un grup sencer i un desdoblament tenen en comú són un subgrup de tots dos: així el FET no
    # els posa dues classes a la mateixa hora, i les hores lliures i la primera hora les mira per alumne.
    comuns = {}
    for n, parella in enumerate(p.get('comparteixen', [])):
        for codi in parella:
            comuns.setdefault(noms['G', codi], []).append(f'C{n}')

    _omple(arrel, [
        ('Subjects_List', [('Subject', [('Name', f'M{u}')]) for u in sorted({u for u, *_ in activitats})]
                          + ([('Subject', [('Name', 'FIXA')])] if fixes else [])),
        ('Activity_Tags_List', None),
        ('Teachers_List', [('Teacher', [('Name', x)]) for (tipus, _), x in noms.items() if tipus != 'G']),
        ('Students_List', [('Year', [('Name', x), ('Number_of_Students', 0),
                                     *[('Group', [('Name', c), ('Number_of_Students', 0)]) for c in comuns.get(x, ())]])
                           for (tipus, _), x in noms.items() if tipus == 'G']),
        ('Activities_List', [('Activity', [
            *[('Teacher', x) for x in profs], ('Subject', materia), *[('Students', g) for g in grups],
            ('Duration', durada), ('Total_Duration', durada), ('Id', ident), ('Activity_Group_Id', 0),
            ('Active', 'true')]) for ident, (materia, durada, profs, grups) in enumerate(
                [(f'M{u}', durada, profs, grups) for u, durada, profs, grups in activitats]
                + [('FIXA', 1, [x], []) for x, _, _ in fixes], 1)]),
        ('Buildings_List', None),
        ('Rooms_List', None),
    ])

    temps = _node(arrel, 'Time_Constraints_List')
    _restriccio(temps, 'ConstraintBasicCompulsoryTime')
    # Un alumne pot venir a les hores del grup sencer i a les del desdoblament, que poden ser diferents: al FET, el
    # grup té lliures les de tots dos, i són les seves classes les que no poden sortir de les seves hores.
    alumnes = {codi: set(lliures) for codi, lliures in p['hores_grup'].items()}
    for un, altre in p.get('comparteixen', []):
        alumnes[un] |= set(p['hores_grup'][altre])
        alumnes[altre] |= set(p['hores_grup'][un])
    for ident, (_, _, hi_son) in enumerate(p['activitats'], 1):
        seus = {a['grup'] for a in hi_son}
        if any(alumnes[g] != set(p['hores_grup'][g]) for g in seus):
            bones = [(d, i) for d in range(len(DIES)) for i in classes
                     if all(i in p['hores_grup'][g] for g in seus)]
            _restriccio(temps, 'ConstraintActivityPreferredTimeSlots', [
                ('Activity_Id', ident), ('Number_of_Preferred_Time_Slots', len(bones)),
                *[('Preferred_Time_Slot', [('Preferred_Day', DIES[d]), ('Preferred_Hour', hora_fet[i])])
                  for d, i in bones]])
    for codi, lliures in alumnes.items():
        fora = [(d, i) for i in classes if i not in lliures for d in range(len(DIES))]
        if ('G', codi) in noms and fora:
            _restriccio(temps, 'ConstraintStudentsSetNotAvailableTimes', [
                ('Students', noms['G', codi]), ('Number_of_Not_Available_Times', len(fora)),
                *caselles_fet('Not_Available_Time', fora)])
    # Les hores de reunió i les que un docent vol lliures: no hi pot fer classe, però no compten com a classe.
    sense_classe = {}
    for quines in ('reunions', 'lliures'):
        for x, hores in p.get(quines, {}).items():
            sense_classe.setdefault(('P', x), set()).update((d, h) for d, h in hores if h in hora_fet)
    no_pot = {recurs: set(hores) for recurs, hores in ocupat.items() if not (fixes and recurs[0] == 'P')}
    for recurs, hores in sense_classe.items():
        no_pot.setdefault(recurs, set()).update(hores - ocupat.get(recurs, set()))
    for recurs, caselles in sorted(no_pot.items()):
        if recurs in noms and caselles:
            _restriccio(temps, 'ConstraintTeacherNotAvailableTimes', [
                ('Teacher', noms[recurs]), ('Number_of_Not_Available_Times', len(caselles)),
                *caselles_fet('Not_Available_Time', caselles)])
    for ident, (_, durada, _, _) in enumerate(activitats, 1):
        if durada > 1:  # on pot començar perquè les hores quedin seguides
            tires = _tires(p['franges'], durada, str(ident) in p.get('travessen', []))
            _restriccio(temps, 'ConstraintActivityPreferredStartingTimes', [
                ('Activity_Id', ident), ('Number_of_Preferred_Starting_Times', len(tires) * len(DIES)),
                *[('Preferred_Starting_Time', [('Preferred_Starting_Day', DIES[d]),
                                               ('Preferred_Starting_Hour', hora_fet[t[0]])])
                  for d in range(len(DIES)) for t in tires]])
    for ident, vet in p.get('vetades', {}).items():
        bones = [(d, i) for d in range(len(DIES)) for i in classes if [d, i] not in vet]
        _restriccio(temps, 'ConstraintActivityPreferredTimeSlots', [
            ('Activity_Id', ident), ('Number_of_Preferred_Time_Slots', len(bones)),
            *[('Preferred_Time_Slot', [('Preferred_Day', DIES[d]), ('Preferred_Hour', hora_fet[i])]) for d, i in bones]])
    minim = regles_prof.get('minim')
    # Quants dies té cada docent amb alguna hora on es pugui posar classe.
    dies_possibles = {noms[recurs]: sum(1 for d in range(len(DIES)) if any((d, i) not in hores for i in classes))
                      for recurs, hores in sense_classe.items() if recurs in noms}
    for unitat in sorted({u for u, *_ in activitats}):
        ids = [i for i, a in enumerate(activitats, 1) if a[0] == unitat]
        # Amb un mínim d'hores al dia, qui té poques hores ve pocs dies. Demanar (ni que sigui al 95 %) que les
        # sessions vagin en més dies que aquests deixa el FET encallat.
        dies = len(DIES)
        if minim:
            dies = min([dies] + [hores_docent[x] // minim for i in ids for x in activitats[i - 1][2]
                                 if hores_docent.get(x, 0) >= minim])
        # Passa el mateix si la matèria només es pot fer uns quants dies.
        vet = p.get('vetades', {}).get(str(ids[0]), [])
        dies = min(dies, sum(1 for d in range(len(DIES)) if any([d, i] not in vet for i in classes)))
        dies = min([dies] + [dies_possibles.get(x, len(DIES)) for i in ids for x in activitats[i - 1][2]])
        # Dues sessions d'una matèria el mateix dia passarien de les seves «Hores al dia»: s'exigeix del tot. Si no
        # caben totes en dies diferents, almenys no s'hi ajunten dues de llargues.
        pes_tots = PES_DIES_DIFERENTS if p.get('dies_flexibles') else 100
        llargues = [] if p.get('dies_flexibles') else [i for i in ids if activitats[i - 1][1] > 1]
        # Amb més sessions que dies se'n fan grups de tants com dies: així es reparteixen i no s'amunteguen.
        grups_de = [ids[k:k + dies] for k in range(0, len(ids), dies)] if dies else []
        for juntes, pes in (*((g, pes_tots) for g in grups_de), (llargues, 100)):
            if 1 < len(juntes) <= dies:
                _restriccio(temps, 'ConstraintMinDaysBetweenActivities', [
                    ('Consecutive_If_Same_Day', 'true'), ('Number_of_Activities', len(juntes)),
                    *[('Activity_Id', i) for i in juntes], ('MinDays', 1)], pes)
    for ident, (_, dia, hora) in enumerate(fixes, len(activitats) + 1):
        _restriccio(temps, 'ConstraintActivityPreferredStartingTime', [
            ('Activity_Id', ident), ('Preferred_Day', DIES[dia]), ('Preferred_Hour', hora_fet[hora]),
            ('Permanently_Locked', 'true')])
    for x, total in hores_docent.items():
        if 'forats' in regles_prof:
            _restriccio(temps, 'ConstraintTeacherMaxGapsPerWeek', [
                ('Teacher_Name', x), ('Max_Gaps', regles_prof['forats'])])
        if total >= regles_prof.get('minim', total + 1):  # amb menys hores que el mínim no es pot demanar
            _restriccio(temps, 'ConstraintTeacherMinHoursDaily', [
                ('Teacher_Name', x), ('Minimum_Hours_Daily', regles_prof['minim']), ('Allow_Empty_Days', 'true')])
    if sense_forats:
        _restriccio(temps, 'ConstraintStudentsMaxGapsPerWeek', [('Max_Gaps', 0)])
    if amb_primera:
        for codi in p['primera']:
            if ('G', codi) in noms:  # cada dia que té classe, comença a la seva primera hora
                _restriccio(temps, 'ConstraintStudentsSetEarlyMaxBeginningsAtSecondHour', [
                    ('Max_Beginnings_At_Second_Hour', 0), ('Students', noms['G', codi])])

    espai = _node(arrel, 'Space_Constraints_List')
    _restriccio(espai, 'ConstraintBasicCompulsorySpace')
    ET.ElementTree(arrel).write(cami, encoding='utf-8', xml_declaration=True)
    return noms


def executa(fet, entrada, sortida, segons):
    """Retorna {activitat: (dia, hora)}, o None si no hi ha solució dins del temps."""
    ordre = [fet, f'--inputfile={entrada}', f'--outputdir={sortida}', f'--timelimitseconds={segons}',
             '--htmllevel=0'] + [f'--writetimetables{x}=false' for x in (
                 'statistics', 'xml', 'activities', 'dayshorizontal', 'daysvertical', 'timehorizontal',
                 'timevertical', 'subgroups', 'groups', 'years', 'teachers', 'teachersfreeperiods', 'rooms',
                 'subjects', 'activitytags')]
    try:
        subprocess.run(ordre, capture_output=True, timeout=segons + 30,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except subprocess.TimeoutExpired:
        return None
    for fitxer in Path(sortida).rglob('*_data_and_timetable.fet'):
        if 'highest' in fitxer.parent.name:
            continue
        # Segons la versió del FET, el dia és a `Day` o a `Preferred_Day`, i l'hora igual.
        return {int(x.findtext('Activity_Id')): (DIES.index(x.findtext('Day') or x.findtext('Preferred_Day')),
                                                 int((x.findtext('Hour') or x.findtext('Preferred_Hour'))[1:]))
                for x in ET.parse(fitxer).getroot().iter('ConstraintActivityPreferredStartingTime')}
    return None


def _col_loca(p, ocupat, sense_forats, amb_primera, segons, informe=None):
    """Prova de col·locar totes les activitats. Retorna {activitat: (dia, franja on comença)}, o None.

    Si es dona un diccionari `informe`, hi deixa el que el FET ha escrit sobre com li ha anat.
    """
    with tempfile.TemporaryDirectory(prefix='horaria_') as temporal:
        entrada = Path(temporal) / 'bloc.fet'
        noms = escriu(p, ocupat, sense_forats, amb_primera, entrada)
        llocs = executa(troba_fet(), entrada, Path(temporal) / 'sortida', segons)
        if informe is not None:
            informe.update(perque.llegeix_fet(Path(temporal) / 'sortida' / 'logs'), noms=noms, segons=segons)
    ids = range(1, len(p['activitats']) + 1)  # les classes fixades dels altres blocs van després
    if not llocs or not all(i in llocs for i in ids):
        return None
    classes = [i for i, f in enumerate(p['franges']) if f['tipus'] == 'classe']
    return {i: (llocs[i][0], classes[llocs[i][1]]) for i in ids}


def _desiderates(p):
    """Separa les hores obligatòries, {docent: caselles}, de les preferències, [(docent, caselles)].

    Les preferències van per torns (la primera de cadascú, després la segona…): si no hi caben totes, no en
    surt sempre perjudicat el mateix.
    """
    obligatories, per_docent = {}, {}
    for x, llista in p.get('desiderates', {}).items():
        for obligatoria, hores in llista:
            caselles = {(dia, i) for dia, i in hores}
            if obligatoria:
                obligatories.setdefault(x, set()).update(caselles)
            else:
                per_docent.setdefault(x, []).append(caselles)
    voltes = max(map(len, per_docent.values()), default=0)
    preferencies = [(x, llista[n]) for n in range(voltes) for x, llista in sorted(per_docent.items()) if n < len(llista)]
    return obligatories, preferencies


def _ajunta(lliures, peticions):
    resultat = {x: set(caselles) for x, caselles in lliures.items()}
    for x, caselles in peticions:
        resultat.setdefault(x, set()).update(caselles)
    return resultat


def _feina(p, llocs):
    """{docent: caselles on té classe} d'una col·locació."""
    classes = [i for i, f in enumerate(p['franges']) if f['tipus'] == 'classe']
    feina = {}
    for ident, (_, durada, hi_son) in enumerate(p['activitats'], 1):
        dia, inici = llocs[ident]
        hores = {(dia, i) for i in classes[classes.index(inici):][:durada]}
        for a in hi_son:
            for x in carrega._separa(a['profs']):
                feina.setdefault(x, set()).update(hores)
    return feina


def _amb_preferencies(p, preferencies, llocs, ocupat, sense_forats, segons):
    """Afegeix preferències mentre l'horari continuï sortint. Retorna la millor col·locació trobada.

    Totes alhora ja no hi han cabut: es proven per meitats, i les meitats que fallen, per quarts, etc.
    """
    def meitats(grup):
        return [g for g in (grup[:len(grup) // 2], grup[len(grup) // 2:]) if g] if len(grup) > 1 else []

    acceptades, cua = p['lliures'], meitats(preferencies)
    termini = time.monotonic() + SEGONS_PREFERENCIES
    while cua and time.monotonic() < termini:
        grup = cua.pop(0)
        feina = _feina(p, llocs)
        ja = [(x, c) for x, c in grup if not c & feina.get(x, set())]  # ja es compleixen: es donen per bones
        acceptades = _ajunta(acceptades, ja)
        grup = [q for q in grup if q not in ja]
        if not grup:
            continue
        nou = _col_loca({**p, 'lliures': _ajunta(acceptades, grup)}, ocupat, sense_forats, True, segons)
        if nou:
            llocs, acceptades = nou, _ajunta(acceptades, grup)
        else:
            cua += meitats(grup)
    return llocs


def _entrada(db, bloc):
    """Tot el que es llegeix per generar un bloc, o tots si no se'n diu cap. Si en canvia res, el resultat no val."""
    bloc_de = dict(db.execute('select codi, bloc from grups'))
    if bloc is None:  # tots els que tenen alguna assignació
        amb_feina = {bloc_de.get(a['grup']) for a in carrega.assignacions(db)}
        blocs = [b for b in dades.blocs(db) if b in amb_feina]
        if not blocs:
            raise Error(t('Encara no hi ha cap assignació. Afegeix-ne al pas «Càrrega».'))
    else:
        blocs = [bloc]
    p = problema(db, *blocs)
    ocupat = {}  # en generar-ho tot no es conserva res d'abans, i els càrrecs es tornen a repartir
    if bloc is not None:
        # Dels altres blocs només compten els docents i les aules que també són en aquest.
        files = [a for _, _, hi_son in p['activitats'] for a in hi_son]
        seus = {('P', x) for a in files for x in carrega._separa(a['profs'])} | {('A', a['aula']) for a in files}
        ocupat = {recurs: hores for recurs, hores in _ocupat_per_altres_blocs(db, blocs, p['franges']).items()
                  if recurs in seus}
        p = _amb_carrecs_a_ma(db, p, bloc)
    # El que se substituirà: si algú ho ha retocat mentrestant, no s'ha de perdre.
    substituit = [db.execute(f'select * from {taula}' + (' where bloc=?' if bloc is not None else '') + ' order by rowid',
                             (bloc,) if bloc is not None else ()).fetchall()
                  for taula in ('sessio', 'generat', 'retoc', 'carrec_fix')]
    return {'blocs': blocs, 'bloc_de': {a['grup']: bloc_de[a['grup']] for _, _, hi_son in p['activitats'] for a in hi_son},
            'problema': p, 'ocupat': ocupat, 'substituit': substituit}


def _vigent(db, bloc, entrada):
    """Si les dades continuen sent les que es van llegir per generar."""
    def sense_idioma(e):
        return {**e, 'problema': {clau: valor for clau, valor in e['problema'].items() if clau != 'avisos_traduits'}}

    try:
        return sense_idioma(_entrada(db, bloc)) == sense_idioma(entrada)
    except Error:  # amb les dades d'ara ni tan sols es podria generar
        return False


def genera(db, bloc=None, sense_forats=True, segons=SEGONS):
    """Genera l'horari d'un bloc, o de tots alhora si no se'n diu cap, i el desa substituint el que hi havia."""
    if not troba_fet():
        raise Error(t('No trobo el motor d\'horaris FET. S\'ha d\'instal·lar (paquet «fet»).'))
    with db:
        db.execute('begin')  # tot es llegeix del mateix moment, encara que algú estigui desant canvis
        entrada = _entrada(db, bloc)
    blocs, bloc_de, p, ocupat = (entrada[x] for x in ('blocs', 'bloc_de', 'problema', 'ocupat'))
    plenes = aules_plenes(db, p, ocupat)
    if plenes:  # no cal ni provar-ho: el motor hi buscaria en va durant minuts
        raise Error('\n'.join(curt for curt, _ in plenes), '\n'.join(detall for _, detall in plenes))
    inici = datetime.datetime.now()
    obligatories, preferencies = _desiderates(p)
    p = {**p, 'lliures': obligatories}
    segons_prova = min(segons, SEGONS_PREFERENCIA)
    llocs = None
    if preferencies:  # primer es mira si hi cap tot el que es demana
        llocs = _col_loca({**p, 'lliures': _ajunta(obligatories, preferencies)}, ocupat, sense_forats, True,
                          segons_prova)
    if not llocs:
        informe = {}
        llocs = _col_loca(p, ocupat, sense_forats, True, segons, informe)
        unitats = [unitat for unitat, _, _ in p['activitats']]
        if not llocs and len(unitats) > len(set(unitats)):  # alguna matèria té més d'una sessió
            # Si no hi cap respectant les «Hores al dia», s'afluixa i es diu.
            p = {**p, 'dies_flexibles': True}
            llocs = _col_loca(p, ocupat, sense_forats, True, min(segons, SEGONS_DIAGNOSTIC))
        if not llocs:
            motiu, detall = perque.explica(db, p, ocupat, sense_forats, min(segons, SEGONS_DIAGNOSTIC), blocs, informe)
            if ocupat and p.get('regles'):
                motiu += t(' També pots provar «Genera tots els blocs».')
            raise Error(t('No s\'ha trobat cap horari que ho compleixi tot. {0} Tens tots els detalls al '
                          '«Registre».', motiu),
                        detall)
        if preferencies:
            llocs = _amb_preferencies(p, preferencies, llocs, ocupat, sense_forats, segons_prova)

    # Les hores d'una sessió són les franges de classe següents a la de començament (pot saltar l'esbarjo).
    nums = [f['num'] for f in p['franges'] if f['tipus'] == 'classe']
    sessions = [(bloc_de[a['grup']], dia, num, a['grup'], a['materia'], a['profs'], a['aula'],
                 a.get('trimestre', 0))
                for ident, (_, durada, hi_son) in enumerate(p['activitats'], 1)
                for dia, hora in [llocs[ident]]
                for num in nums[nums.index(p['franges'][hora]['num']):][:durada] for a in hi_son]
    with db:
        # A partir d'aquí ningú més no pot desar res fins que s'acabi; consultar, sí.
        db.execute('begin immediate')
        if not _vigent(db, bloc, entrada):
            raise Error(t('Les dades han canviat mentre es generava l\'horari. No s\'ha desat el resultat i es '
                          'conserva l\'horari que hi havia. Torna\'l a generar.'))
        if bloc is None:
            db.execute('delete from sessio')
            db.execute('delete from generat')
            db.execute('delete from retoc')
            db.execute('delete from carrec_fix')
        else:
            db.execute('delete from sessio where bloc=?', (bloc,))
            db.execute('delete from retoc where bloc=?', (bloc,))
            db.execute('delete from carrec_fix where bloc=?', (bloc,))
        db.executemany('insert into sessio(bloc, dia, franja, grup, materia, profs, aula, trimestre) '
                       'values(?,?,?,?,?,?,?,?)', sessions)
        db.executemany('insert or replace into generat(bloc, quan, sense_forats, empremta) values(?,?,?,?)',
                       [(b, inici.strftime('%d/%m/%Y %H:%M'), int(sense_forats), _empremta(problema(db, b)))
                        for b in blocs])
    return {'hores': len(sessions), 'segons': round((datetime.datetime.now() - inici).total_seconds()),
            'blocs': blocs, 'repetides': bool(p.get('dies_flexibles')), 'incompleixen': _peticions_no_complertes(db, p.get('desiderates', {}))}


def _peticions_no_complertes(db, docents):
    """Quantes peticions d'aquests docents no es compleixen a l'horari desat."""
    fallen = desiderates.incompliments(db)
    return sum(len(fallen.get(x, ())) for x in docents)


# --- Ensenyar l'horari -----------------------------------------------------------------------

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
        p = problema(db, bloc)
        plenes = aules_plenes(db, p, _ocupat_per_altres_blocs(db, [bloc], p['franges']))
        avisos, empremta = [curt for curt, _ in plenes] + p['avisos_traduits'], _empremta(p)
    except Error as e:
        avisos, empremta = [str(e)], None  # el que ara impediria generar
    generat = None
    if fila:
        generat = {'quan': fila[0], 'sense_forats': bool(fila[1]), 'canviat': empremta != fila[2]}
    guardies, mancances = sense_grup.reparteix(db)
    del_bloc = {c for c, in db.execute('select codi from grups where bloc=?', (bloc,))}
    retocats = [b for b, in db.execute('select bloc from generat where retocat order by bloc')]
    return {'retocats': retocats, 'disponible': bool(troba_fet()), 'generat': generat, 'codis': codis(db, bloc), 'avisos': avisos,
            'regles': regles(db), 'travessa': travessa_esbarjo(db, bloc),
            'guardies': {'docents': sense_grup.demanades(db, bloc), 'maxim': sense_grup.maxim(db),
                         'falten': sum(1 for b, _, _ in mancances if b == bloc)},
            'carrecs_sense_lloc': sense_grup.collocacio(db, guardies)[1],
            'departaments': sense_grup.departaments(db), 'reunions': sense_grup.reunions(db),
            'reunions_fixes': sense_grup.fixes(db),
            'franges': [f for f in carrega.franges(db) if f['tipus'] == 'classe'],
            'noms': noms_docents(db),
            'incompleixen': _peticions_no_complertes(db, {p for s in _sessions(db) if s['bloc'] == bloc
                                                          for p in carrega._separa(s['profs'])}),
            'materies': sorted({a['materia'] for a in carrega.assignacions(db) if a['grup'] in del_bloc}),
            'vetades': {m: sorted(map(list, hores)) for m, hores in vetades(db).items()}}


def _graella_de_guardies(db, bloc):
    """Qui fa guàrdia al bloc a cada hora, i quants en falten."""
    guardies, mancances = sense_grup.reparteix(db)
    noms = noms_docents(db)

    def casella(franja, dia):
        docents = [p for b, d, f, p in guardies if (b, d, f) == (bloc, dia, franja)]
        falten = mancances.get((bloc, dia, franja), 0)
        if not docents and not falten:
            return []
        return [['\n'.join(_qui(p, noms) for p in docents) or t('Ningú'), t('En falten {0}', falten) if falten else '']]

    return {'files': [{'franja': f, 'caselles': [casella(f['num'], d) for d in range(len(DIES))]}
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

    noms = noms_docents(db)
    nom_grup, nom_materia = carrega.noms(db, 'grups'), carrega.noms(db, 'materies')

    def linies(clau, grups):
        trimestre, materia, profs, aula = clau
        materia = nom_materia.get(materia, materia)
        if trimestre:
            materia = t('{0} · {1} trim.', materia, t(carrega.NOM_TRIMESTRE[trimestre]))
        profs = '\n'.join(_qui(p, noms) for p in profs.split(', ')) if profs else ''  # un a sota l'altre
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
        for d in range(len(DIES))]} for f in carrega.franges(db)]}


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
    noms = noms_docents(db)
    return (['Bloc', 'Dia', 'Inici', 'Final', 'Grup', 'Matèria', 'Professor', 'Aula', 'Nom del professorat',
             'Trimestre'],
            [[s['bloc'], t(DIES[s['dia']]), franges[s['franja']][1]['inici'], franges[s['franja']][1]['final'],
              s['grup'], s['materia'], s['profs'], s['aula'], noms_de(s['profs'], noms), s['trimestre'] or '']
             for s in sessions])
