"""Genera l'horari d'un bloc, o de tots, i el desa.

`plantejament` diu què s'ha de col·locar, `motor` ho col·loca amb el FET i `vistes` ho ensenya.
"""
import datetime
import hashlib
import json
import time

from . import anterior, carrega, dades, desiderates, fixades, motor, perque, plantejament, propostes
from .dades import Error
from .idiomes import marca, t

SEGONS = 120  # temps màxim per trobar una solució
SEGONS_DIAGNOSTIC = 15  # temps per esbrinar quina regla ho impedeix
SEGONS_PREFERENCIA = 10  # temps de cada prova amb preferències
SEGONS_PREFERENCIES = 150  # temps total per anar-ne afegint
# Què s'està fent, per a la pantalla.
AMB_TOT, SENSE_PREFERENCIES, AFLUIXANT, AFEGINT, BUSCANT_PERQUE = marca([
    'Buscant un horari amb totes les desiderates', 'Buscant un horari', 'Buscant un horari sense les «Hores al dia»',
    'Afegint-hi desiderates', 'No surt: buscant què ho impedeix'])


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
        if ident not in llocs:  # de les fixades només n'hi ha unes quantes
            continue
        dia, inici = llocs[ident]
        hores = {(dia, i) for i in classes[classes.index(inici):][:durada]}
        for a in hi_son:
            for x in carrega._separa(a['profs']):
                feina.setdefault(x, set()).update(hores)
    return feina


def _amb_preferencies(p, preferencies, llocs, ocupat, sense_forats, segons, control):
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
        nou = motor.col_loca({**p, 'lliures': _ajunta(acceptades, grup)}, ocupat, sense_forats, True, segons,
                             control=control)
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
    p = plantejament.problema(db, *blocs)
    ocupat = {}  # en generar-ho tot no es conserva res d'abans, i els càrrecs es tornen a repartir
    if bloc is not None:
        # Dels altres blocs només compten els docents i les aules que també són en aquest.
        files = [a for _, _, hi_son in p['activitats'] for a in hi_son]
        seus = {('P', x) for a in files for x in carrega._separa(a['profs'])} | {('A', a['aula']) for a in files}
        ocupat = {recurs: hores for recurs, hores in plantejament.ocupat_per_altres_blocs(db, blocs, p['franges']).items()
                  if recurs in seus}
        p = plantejament.amb_carrecs_a_ma(db, p, bloc)
    llocs, soltes = fixades.de_les_activitats(db, p, blocs)
    if llocs:
        p = {**p, 'fixades': llocs}
    # El que se substituirà: si algú ho ha retocat mentrestant, no s'ha de perdre.
    substituit = [db.execute(f'select * from {taula}' + (' where bloc=?' if bloc is not None else '') + ' order by rowid',
                             (bloc,) if bloc is not None else ()).fetchall()
                  for taula in ('sessio', 'generat', 'retoc', 'carrec_fix')]
    return {'blocs': blocs, 'bloc_de': {a['grup']: bloc_de[a['grup']] for _, _, hi_son in p['activitats'] for a in hi_son},
            'problema': p, 'ocupat': ocupat, 'substituit': substituit, 'soltes': soltes}


def _vigent(db, bloc, entrada):
    """Si les dades continuen sent les que es van llegir per generar."""
    def sense_idioma(e):
        return {**e, 'problema': {clau: valor for clau, valor in e['problema'].items() if clau != 'avisos_traduits'}}

    try:
        return sense_idioma(_entrada(db, bloc)) == sense_idioma(entrada)
    except Error:  # amb les dades d'ara ni tan sols es podria generar
        return False


def empremta(db, bloc):
    """Canvia si, amb les dades d'ara, el motor hauria de resoldre un problema diferent. Per saber si unes propostes valen."""
    try:
        e = _entrada(db, bloc)
    except Error:
        return ''
    problema = {clau: valor for clau, valor in e['problema'].items() if clau != 'avisos_traduits'}
    ocupat = sorted([list(recurs), sorted(hores)] for recurs, hores in e['ocupat'].items())
    return hashlib.sha256(json.dumps([problema, ocupat, e['bloc_de']], sort_keys=True).encode()).hexdigest()


def _una_altra(p, preferencies, tot_hi_cap, ocupat, sense_forats, segons, control):
    """Una altra col·locació, quan ja se sap què s'hi pot demanar. None si aquesta vegada no surt."""
    segons_prova = min(segons, SEGONS_PREFERENCIA)
    if tot_hi_cap:
        control.fase = AMB_TOT
        return motor.col_loca({**p, 'lliures': _ajunta(p['lliures'], preferencies)}, ocupat, sense_forats, True, segons_prova,
                              control=control)
    control.fase = SENSE_PREFERENCIES
    llocs = motor.col_loca(p, ocupat, sense_forats, True, segons, control=control)
    if llocs and preferencies:
        control.fase = AFEGINT
        llocs = _amb_preferencies(p, preferencies, llocs, ocupat, sense_forats, segons_prova, control)
    return llocs


def genera(db, bloc=None, sense_forats=True, segons=SEGONS, control=None, quantes=1, confirmats=()):
    """Genera l'horari d'un bloc, o de tots alhora si no se'n diu cap, i el desa substituint el que hi havia.

    Si se'n demana més d'un, no se substitueix res: es desen com a propostes, i ja se'n triarà una.
    `confirmats` són les propostes amb retocs que se sap que es perdran (vegeu `propostes.retocats`).
    """
    if quantes not in range(1, propostes.MAXIM + 1):
        raise Error(t('Es poden generar entre 1 i {0} propostes.', propostes.MAXIM))
    control = control or motor.Control()
    if not motor.troba_fet():
        raise Error(t('No trobo el motor d\'horaris FET. S\'ha d\'instal·lar (paquet «fet»).'))
    with db:
        db.execute('begin')  # tot es llegeix del mateix moment, encara que algú estigui desant canvis
        if quantes > 1:  # ara, per no fer esperar en va, i abans de desar, perquè pot haver canviat
            propostes.comprova_confirmats(db, bloc, confirmats)
        entrada = _entrada(db, bloc)
    blocs, bloc_de, p, ocupat = (entrada[x] for x in ('blocs', 'bloc_de', 'problema', 'ocupat'))
    plenes = plantejament.aules_plenes(db, p, ocupat)
    if plenes:  # no cal ni provar-ho: el motor hi buscaria en va durant minuts
        raise Error('\n'.join(curt for curt, _ in plenes), '\n'.join(detall for _, detall in plenes))
    fixades.comprova(db, p, ocupat)
    inici = datetime.datetime.now()
    obligatories, preferencies = _desiderates(p)
    if p.get('fixades'):  # una preferència que ja trenca una classe fixada no es pot complir: ni es prova
        fixes = _feina(p, p['fixades'])
        preferencies = [(x, caselles) for x, caselles in preferencies if not caselles & fixes.get(x, set())]
    p = {**p, 'lliures': obligatories}
    segons_prova = min(segons, SEGONS_PREFERENCIA)
    llocs, tot_hi_cap = None, False
    if quantes > 1:
        control.proposta = (1, quantes)
    if preferencies:  # primer es mira si hi cap tot el que es demana
        control.fase = AMB_TOT
        llocs = motor.col_loca({**p, 'lliures': _ajunta(obligatories, preferencies)}, ocupat, sense_forats, True,
                          segons_prova, control=control)
        tot_hi_cap = bool(llocs)
    if not llocs:
        informe = {}
        control.fase = SENSE_PREFERENCIES
        llocs = motor.col_loca(p, ocupat, sense_forats, True, segons, informe, control=control)
        unitats = [unitat for unitat, _, _ in p['activitats']]
        if not llocs and len(unitats) > len(set(unitats)):  # alguna matèria té més d'una sessió
            # Si no hi cap respectant les «Hores al dia», s'afluixa i es diu.
            p = {**p, 'dies_flexibles': True}
            control.fase = AFLUIXANT
            llocs = motor.col_loca(p, ocupat, sense_forats, True, min(segons, SEGONS_DIAGNOSTIC), control=control)
        if not llocs:
            control.fase = BUSCANT_PERQUE
            motiu, detall = perque.explica(db, p, ocupat, sense_forats, min(segons, SEGONS_DIAGNOSTIC), blocs, informe,
                                           control)
            if ocupat and p.get('regles'):
                motiu += t(' També pots provar «Genera tots els blocs».')
            raise Error(t('No s\'ha trobat cap horari que ho compleixi tot. {0} Tens tots els detalls al '
                          '«Registre».', motiu),
                        detall)
        if preferencies:
            control.fase = AFEGINT
            llocs = _amb_preferencies(p, preferencies, llocs, ocupat, sense_forats, segons_prova, control)

    trobades = [llocs]
    for n in range(2, quantes + 1):
        control.proposta = (n, quantes)
        una = _una_altra(p, preferencies, tot_hi_cap, ocupat, sense_forats, segons, control)
        trobades += [una] if una else []

    # Les hores d'una sessió són les franges de classe següents a la de començament (pot saltar l'esbarjo).
    nums = [f['num'] for f in p['franges'] if f['tipus'] == 'classe']
    horaris = [{'bloc': bloc, 'retoc': [], 'carrec_fix': [], 'sessio': [
        (0, bloc_de[a['grup']], dia, num, a['grup'], a['materia'], a['profs'], a['aula'],
         a.get('trimestre', 0), int(ident in p.get('fixades', {})))
        for ident, (_, durada, hi_son) in enumerate(p['activitats'], 1)
        for dia, hora in [trobada[ident]]
        for num in nums[nums.index(p['franges'][hora]['num']):][:durada] for a in hi_son]} for trobada in trobades]
    for horari in horaris:  # l'empremta es posa al final, quan ningú més no pot canviar res
        horari['generat'] = [(b, inici.strftime('%d/%m/%Y %H:%M'), int(sense_forats), '', 0) for b in blocs]
    if quantes > 1:
        horaris = propostes.diferents(horaris)
    with db:
        # A partir d'aquí ningú més no pot desar res fins que s'acabi; consultar, sí.
        db.execute('begin immediate')
        control.comprova()
        if not _vigent(db, bloc, entrada):
            raise Error(t('Les dades han canviat mentre es generava l\'horari. No s\'ha desat el resultat i es '
                          'conserva l\'horari que hi havia. Torna\'l a generar.'))
        empremtes = {b: plantejament.empremta(plantejament.problema(db, b)) for b in blocs}
        for horari in horaris:
            horari['generat'] = [(b, quan, forats, empremtes[b], 0) for b, quan, forats, _, _ in horari['generat']]
        if quantes > 1:
            propostes.comprova_confirmats(db, bloc, confirmats)
            propostes.desa(db, bloc, horaris, empremta(db, bloc))
        else:
            anterior.posa(db, horaris[0])
        control.acaba()  # l'últim de tot: si s'ha aturat, es desfà el que s'acaba d'escriure
    resultat = {'hores': len(horaris[0]['sessio']), 'segons': round((datetime.datetime.now() - inici).total_seconds()),
                'blocs': blocs, 'soltes': fixades.explica_soltes(db, p, entrada['soltes']),
                'repetides': bool(p.get('dies_flexibles'))}
    if quantes > 1:
        return {**resultat, 'propostes': len(horaris)}
    return {**resultat, 'incompleixen': desiderates.sense_complir(db, p.get('desiderates', {}))}
