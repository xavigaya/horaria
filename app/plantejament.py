"""Què s'ha de col·locar: ajunta les dades d'un bloc, comprova que quadrin i en fa el problema per al motor."""
import hashlib
import itertools
import json

from . import carrega, dades, desiderates, regles, sense_grup
from .dades import Error
from .idiomes import en_catala, marca, t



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
            valors = (regles.qui(codi, noms) if tipus == 'docent' else codi,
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


def posa_aules(files, grups):
    """Posa l'aula del grup a les assignacions que no en tenen. `grups` és {codi: fila del quadre}."""
    def grup_sencer(a):
        return not any(b is not a and b['grup'] == a['grup'] and b['alhora'].casefold() == a['alhora'].casefold()
                       and carrega.coincideixen(a, b) for b in files)

    for a in files:
        # Les que van alhora no, perquè el grup es reparteix. Les que es relleven per trimestres sí: cada vegada
        # hi és el grup sencer.
        if not a['aula'] and (not a['alhora'] or a.get('trimestre') and grup_sencer(a)):
            a['aula'] = grups[a['grup']]['aula']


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

    posa_aules(files, grups)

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
    limitades = regles.vetades(db)
    bloc_de = {codi: g['bloc'] for codi, g in grups.items()}

    def hi_cap(unitat, mida):
        """Si hi ha alguna tira de `mida` hores, dins de les dels grups i de les de la matèria."""
        comunes = set.intersection(*(set(hores_grup[a['grup']]) for a in unitat))
        vet = {(dia, index[franja]) for a in unitat for dia, franja in limitades.get(a['materia'], ())}
        travessa = regles.travessa_esbarjo(db, bloc_de[unitat[0]['grup']])
        return any(set(t) <= comunes and not any((dia, i) in vet for i in t)
                   for dia in range(len(regles.DIES)) for t in regles.tires(franges, mida, travessa))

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
        travessa = durada > 1 and regles.travessa_esbarjo(db, grups[hi_son[0]['grup']]['bloc'])
        if travessa:
            travessen.append(str(ident))
        tires = regles.tires(franges, durada, travessa)
        for a in hi_son:
            if not any(set(t) <= set(hores_grup[a['grup']]) for t in tires):
                raise Error(t('El grup {0} no té {1} hores seguides{2}, per a la matèria {3}.',
                              nom_grup.get(a["grup"], a["grup"]), durada,
                              '' if travessa else t(', sense esbarjo'), nom_materia.get(a["materia"], a["materia"])))
        vet = {(dia, index[franja]) for a in hi_son for dia, franja in limitades.get(a['materia'], ())}
        if vet:
            comunes = set.intersection(*(set(hores_grup[a['grup']]) for a in hi_son))
            if not any(set(t) <= comunes and not any((dia, i) in vet for i in t)
                       for dia in range(len(regles.DIES)) for t in tires):
                materies = t(' i ').join(sorted({nom_materia.get(a['materia'], a['materia']) for a in hi_son}))
                raise Error(t('La matèria {0} no té cap hora possible: revisa «Matèries a certes hores» '
                              'i les hores del grup.', materies))
            fora[str(ident)] = sorted([dia, i] for dia, i in vet)
    for (tipus, codi), hores in sorted(ocupades.items()):
        caben = carrega.DIES * len(hores_grup[codi] if tipus == 'grup' else classes)
        if hores > caben:
            raise Error(t('El docent {0} necessita {1} hores i només n\'hi caben {2}.',
                          regles.qui(codi, regles.noms_docents(db)), hores, caben) if tipus == 'docent' else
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
    _comprova_primera_hora(activitats, [g for g in primera if g not in lligats], hores_grup, regles.noms_docents(db), nom_grup)
    p = {'franges': franges, 'hores_grup': hores_grup, 'activitats': activitats, 'avisos': list(avisos),
         'avisos_traduits': list(avisos.values()), 'primera': primera}
    r = {clau: valor for clau, valor in regles.regles(db).items() if valor is not None}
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
                          'només n\'hi caben {2}.', regles.qui(x, regles.noms_docents(db)), ocupades['docent', x], caben))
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


def empremta(p):
    """Canvia si canvia res del que s'ha fet servir per generar. L'idioma no hi compta."""
    p = {clau: valor for clau, valor in p.items() if clau != 'avisos_traduits'}
    return hashlib.sha256(json.dumps(p, sort_keys=True).encode()).hexdigest()


def ocupat_per_altres_blocs(db, blocs, franges):
    """Les hores que docents i aules ja tenen als horaris generats dels blocs que no es toquen."""
    index = {f['num']: i for i, f in enumerate(franges)}
    ocupat = {}
    for bloc, dia, franja, profs, aula in db.execute('select bloc, dia, franja, profs, aula from sessio'):
        if bloc not in blocs and franja in index:
            for recurs in [('P', p) for p in carrega._separa(profs)] + ([('A', aula)] if aula else []):
                ocupat.setdefault(recurs, set()).add((dia, index[franja]))
    return ocupat


def amb_carrecs_a_ma(db, p, bloc):
    """El problema d'un bloc, sense classe a les hores de càrrec mogudes a mà des d'un altre: van com les reunions."""
    index = {f['num']: i for i, f in enumerate(p['franges'])}
    docents = {x for _, _, hi_son in p['activitats'] for a in hi_son for x in carrega._separa(a['profs'])}
    reunions = {x: list(hores) for x, hores in p.get('reunions', {}).items()}
    for codi, dia, franja in db.execute('select codi, dia, franja from carrec_fix where bloc<>?', (bloc,)):
        if codi in docents and franja in index:
            reunions.setdefault(codi, []).append([dia, index[franja]])
    return {**p, 'reunions': reunions} if reunions else p
