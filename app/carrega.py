"""Franges horàries i càrrega lectiva: qui fa què, amb quin grup i quantes hores."""
import re

from . import dades
from .dades import Error, desdoblaments, es_eso
from .idiomes import marca, t
from .importa import _capcalera, _cella, _text, accepta, capcalera_de, llegeix, plantilla_amb_exemple

HORES_DOCENT = 18  # hores lectives setmanals d'una jornada completa
DIES = 5
INICI_TARDA = '15:00'
TORNS = ('mati', 'tarda', 'tot')

# Columnes de l'Excel, amb els altres noms que també s'accepten.
COLUMNES = {
    'grup': ('grup', 'codi grup'),
    'materia': ('materia', 'codi materia', 'codi mat'),
    'profs': ('professor', 'docent', 'codi prof', 'professor o placa'),
    'hores': ('hores',),
    'repartiment': ('repartiment', 'sessions'),
    'alhora': ('alhora',),
    'aula': ('aula', 'codi aula'),
    'trimestre': ('trimestre',),
}
TRIMESTRES = {'': 0, '0': 0, '1': 1, '1r': 1, '2': 2, '2n': 2, '3': 3, '3r': 3}
NOM_TRIMESTRE = marca({1: '1r', 2: '2n', 3: '3r'})
# Columnes de la plantilla: títol, exemple i explicació.
PLANTILLA = [
    (marca('Grup'), '1ESOA', marca('El codi o el nom del grup, tal com és al programa.')),
    (marca('Matèria'), 'MAT', marca('El codi de la matèria o mòdul.')),
    (marca('Professor'), 'P001', marca('El codi. Si n\'hi ha més d\'un (codocència), separa\'ls amb comes. Buit si no se sap.')),
    (marca('Hores'), '3', marca('Hores setmanals.')),
    (marca('Repartiment'), '2+1', marca('Com es reparteixen les hores. Buit: totes d\'una hora.')),
    (marca('Alhora'), 'OPT1', marca('Les files amb la mateixa etiqueta van a la mateixa hora (optatives, desdoblaments). '
                       'Normalment es deixa buit.')),
    (marca('Aula'), 'A01', marca('El codi de l\'aula. Buit: la del grup, si la fila no va «Alhora».')),
    (marca('Trimestre'), '1', marca('1, 2 o 3 si la matèria només es fa un trimestre. Buit: tot el curs. Les files que es '
                       'relleven han de tenir la mateixa etiqueta a «Alhora».')),
]
TITOLS = [titol for titol, _, _ in PLANTILLA]
INSTRUCCIONS = marca([
    'Una fila per cada matèria i grup.',
    'En importar, se substitueix la càrrega de les parelles grup i matèria que surten al fitxer.',
])


def _enter(valor, nom, minim, maxim):
    text = _text(valor)
    if not text.isdecimal() or not minim <= int(text) <= maxim:
        raise Error(t('{0}: cal un número entre {1} i {2}.', nom, minim, maxim))
    return int(text)


def _separa(text):
    return [p.strip() for p in re.split(r'[,;]', text or '') if p.strip()]


# --- Franges ----------------------------------------------------------------------------------

def franges(db):
    """Les franges, en l'ordre del dia."""
    files = db.execute('select num, inici, final, tipus from franja order by inici')
    return [dict(zip(('num', 'inici', 'final', 'tipus'), f)) for f in files]


def _hora(valor, nom):
    trobat = re.fullmatch(r'(\d{1,2})[:.h](\d\d)', _text(valor))
    if not trobat or int(trobat[1]) > 23 or int(trobat[2]) > 59:
        raise Error(t('{0} ha de ser una hora, com ara 08:40.', nom))
    return f'{int(trobat[1]):02}:{trobat[2]}'


def desa_franja(db, x, mode):
    num = _enter(x.get('num'), t('Número'), 1, 99)
    inici, final = _hora(x.get('inici'), t('L\'inici')), _hora(x.get('final'), t('El final'))
    tipus = 'esbarjo' if x.get('tipus') == 'esbarjo' else 'classe'
    if inici >= final:
        raise Error(t('El final ha de ser més tard que l\'inici.'))
    actuals = franges(db)
    if mode == 'nova' and any(f['num'] == num for f in actuals):
        raise Error(t('Ja hi ha una franja amb el número {0}.', num))
    for f in actuals:
        if f['num'] != num and inici < f['final'] and f['inici'] < final:
            raise Error(t('Es trepitja amb la franja {0} ({1}–{2}).', f["num"], f["inici"], f["final"]))
    with db:
        db.execute('insert or replace into franja values(?,?,?,?)', (num, inici, final, tipus))


def esborra_franja(db, num):
    with db:
        db.execute('delete from franja where num=?', (num,))


def usos_de_les_franges(db):
    """{número de franja: on es fa servir}, per dir-ho abans d'esborrar-la.

    En esborrar una franja, tot això no s'esborra: queda amagat, i torna si es recrea el número.
    """
    from . import desiderates, regles, sense_grup, vistes  # aquí dins: fan servir aquest mòdul

    demanades = [{franja for _, franja in d['hores']} for d in desiderates.totes(db).values()]
    a_certes_hores = [{franja for _, franja in hores} for hores in regles.vetades(db).values()]
    recomptes = (  # on surt, i les franges de cada cosa que hi surt
        (t('Horari generat'), [{f} for f, in db.execute('select franja from sessio')]),
        (t('Desiderates'), demanades),
        (t('Reunions'), [{r['franja']} for r in sense_grup.reunions(db)] + [set(r['franges']) for r in sense_grup.fixes(db)]),
        (t('Matèries a certes hores'), a_certes_hores),
        (t('Hores de càrrec posades a mà'), [{f} for f, in db.execute('select franja from carrec_fix')]),
        (t('Grups que hi comencen o acaben'), [set(f) for f in db.execute('select desde, fins from grup_config')]),
    )
    usos = {}
    for f in franges(db):
        linies = [f'{on}: {quants}' for on, coses in recomptes if (quants := sum(f['num'] in c for c in coses))]
        if linies:
            usos[f['num']] = linies
    return usos


def hores_del_grup(classes, torn, desde=None, fins=None):
    """Les franges en què un grup pot tenir classe: les del seu torn, retallades si s'ha demanat."""
    inicis = {f['num']: f['inici'] for f in classes}
    return [f for f in classes
            if (torn == 'tot' or (f['inici'] < INICI_TARDA) == (torn == 'mati'))
            and inicis.get(desde, '00:00') <= f['inici'] <= inicis.get(fins, '23:59')]


def _primera_per_defecte(bloc):
    return es_eso(bloc)


def noms(db, taula):
    """{codi: com s'ensenya} dels grups o de les matèries: pel nom, o pel codi si no en tenen."""
    return {codi: nom or codi for codi, nom in db.execute(f'select codi, nom from {taula}')}


# --- Assignacions -----------------------------------------------------------------------------

def assignacions(db):
    camps = ('id', 'grup', 'materia', 'profs', 'hores', 'repartiment', 'alhora', 'aula', 'trimestre')
    files = db.execute(f'select {", ".join(camps)} from carrega order by grup, materia, profs, trimestre')
    return [dict(zip(camps, f)) for f in files]


def coincideixen(a, b):
    """Si dues assignacions es fan en alguna mateixa època del curs."""
    return not a.get('trimestre') or not b.get('trimestre') or a['trimestre'] == b['trimestre']


def _codis(db):
    """Els codis de cada llista (`dades.Codis`), i els noms dels grups → codis."""
    codis = {taula: dades.codis(db, taula) for taula in dades.CAMPS}
    codis['noms_de_grup'] = noms = {}
    for codi, nom in db.execute('select codi, nom from grups order by codi'):
        if nom:
            noms.setdefault(_capcalera(nom), []).append(codi)
    return codis


def _codi_o_nom_de_grup(grup, codis):
    """El que s'ha escrit per dir un grup: si no és cap codi, pot ser el nom."""
    if codis['grups'].troba(grup):
        return grup
    trobats = codis['noms_de_grup'].get(_capcalera(grup), [])
    if len(trobats) > 1:
        raise Error(t('«{0}» és el nom de més d\'un grup ({1}): posa-hi el codi.', grup, ", ".join(trobats)))
    return trobats[0] if trobats else grup


def _revisa(x, codis):
    """Comprova una assignació i la retorna neta."""
    def codi(taula, valor, nom):
        if not valor:
            raise Error(t('Falta {0}.', nom))
        desat = codis[taula].troba(valor)
        if not desat:
            raise Error(t('No existeix {0} «{1}».', nom, valor))
        return desat

    grup = codi('grups', _codi_o_nom_de_grup(_text(x.get('grup')), codis), t('el grup'))
    materia = codi('materies', _text(x.get('materia')), t('la matèria'))
    profs = []
    for p in _separa(_text(x.get('profs'))):
        p = codi('professorat', p, t('el docent'))
        if p not in profs:
            profs.append(p)
    hores = _enter(x.get('hores'), t('Hores'), 1, 40)
    repartiment = _text(x.get('repartiment')).replace(' ', '')
    if repartiment:
        if not re.fullmatch(r'\d+(\+\d+)*', repartiment):
            raise Error(t('El repartiment s\'escriu així: 2+1.'))
        parts = [int(p) for p in repartiment.split('+')]
        if 0 in parts or sum(parts) != hores:
            raise Error(t('El repartiment {0} no suma {1} hores.', repartiment, hores))
    aula = _text(x.get('aula'))
    trimestre = TRIMESTRES.get(_text(x.get('trimestre')).lower())
    if trimestre is None:
        raise Error(t('El trimestre ha de ser 1, 2 o 3, o quedar buit si és tot el curs.'))
    return {'grup': grup, 'materia': materia, 'profs': ', '.join(profs), 'hores': hores, 'trimestre': trimestre,
            'repartiment': repartiment, 'alhora': _text(x.get('alhora')),
            'aula': codi('aules', aula, 'l\'aula') if aula else ''}


def _insereix(db, a):
    db.execute('insert into carrega(grup, materia, profs, hores, repartiment, alhora, aula, trimestre) '
               'values(:grup, :materia, :profs, :hores, :repartiment, :alhora, :aula, :trimestre)', a)


def desa(db, x):
    """Crea una assignació o, si porta `id`, la canvia."""
    a = _revisa(x, _codis(db))
    ident = x.get('id')
    repetida = db.execute('select id from carrega where grup=:grup and materia=:materia and profs=:profs '
                          'and trimestre=:trimestre', a).fetchone()
    if repetida and a['profs'] and repetida[0] != ident:
        raise Error(t('Aquest docent ja té aquesta matèria amb aquest grup. Edita l\'assignació que hi '
                      'ha.'))
    with db:
        if not ident:
            _insereix(db, a)
        elif not db.execute('update carrega set grup=:grup, materia=:materia, profs=:profs, hores=:hores, '
                            'repartiment=:repartiment, alhora=:alhora, aula=:aula, trimestre=:trimestre where id=:id',
                            {**a, 'id': ident}).rowcount:
            raise Error(t('Aquesta assignació ja no existeix.'))


def esborra(db, ident):
    with db:
        db.execute('delete from carrega where id=?', (ident,))


def importa(db, contingut):
    """Importa la càrrega d'un Excel. O hi entra tot, o no es canvia res."""
    return importa_files(db, llegeix(contingut))


def importa_files(db, files):
    for inici, fila in enumerate(files[:10]):
        capcalera = capcalera_de(fila)
        posicions = {camp: capcalera.index(nom) for camp, noms in COLUMNES.items()
                     for nom in reversed(noms) if nom in capcalera}
        if {'grup', 'materia', 'hores'} <= posicions.keys():
            break
    else:
        raise Error(t('No trobo les columnes «Grup», «Matèria» i «Hores».'))

    codis = _codis(db)
    bones, errors, vistes, saltades = [], [], {}, 0
    for numero, fila in enumerate(files[inici + 1:], inici + 2):
        x = {camp: _cella(fila[i]) if i < len(fila) else '' for camp, i in posicions.items()}
        if not x['grup'] and not x['materia']:
            saltades += any(_cella(v) for v in fila)
            continue
        try:
            a = _revisa(x, codis)
        except Error as e:
            errors.append(t('Fila {0}: {1}', numero, e))
            continue
        clau = (a['grup'], a['materia'], a['profs'], a['trimestre'])
        if a['profs'] and clau in vistes:
            errors.append(t('Fila {0}: repeteix la fila {1}.', numero, vistes[clau]))
        vistes[clau] = numero
        bones.append(a)
    if errors:
        mes = t('\n… i {0} errors més.', len(errors) - 8) if len(errors) > 8 else ''
        raise Error(t('No s\'ha importat res. Corregeix el fitxer:\n') + '\n'.join(errors[:8]) + mes)

    substituides = 0
    with db:
        for grup, materia in {(a['grup'], a['materia']) for a in bones}:
            substituides += db.execute('delete from carrega where grup=? and materia=?', (grup, materia)).rowcount
        for a in bones:
            _insereix(db, a)
    return {'importades': len(bones), 'substituides': substituides, 'saltada': saltades}


def plantilla():
    return plantilla_amb_exemple(marca('Càrrega'), PLANTILLA, INSTRUCCIONS)


# --- Quadre d'hores ---------------------------------------------------------------------------

def _suma(files):
    """Hores d'un conjunt d'assignacions. Les que van alhora només compten una vegada."""
    soltes, alhora = 0, {}
    for a in files:
        if a['alhora']:
            clau = a['alhora'].casefold()
            alhora[clau] = max(a['hores'], alhora.get(clau, 0))
        else:
            soltes += a['hores']
    return soltes + sum(alhora.values())


def desa_previsio(db, x):
    """Les hores que ha de fer un docent, o la configuració d'un grup."""
    codi = _text(x.get('codi'))
    if x.get('tipus') == 'docent':
        if not db.execute('select 1 from professorat where codi=?', (codi,)).fetchone():
            raise Error(t('El codi «{0}» no existeix.', codi))
        with db:
            db.execute('insert or replace into prof_hores values(?,?)', (codi, _enter(x.get('hores'), t('Hores'), 0, 40)))
        return
    fila = _revisa_grup(db, x)
    with db:
        _escriu_grup(db, fila)
        _comprova_nivells(db)


def _revisa_grup(db, x):
    """Comprova la configuració d'un grup i retorna la fila que s'ha de desar."""
    codi = _text(x.get('codi'))
    grup = db.execute('select bloc from grups where codi=?', (codi,)).fetchone()
    if not grup:
        raise Error(t('El codi «{0}» no existeix.', codi))
    hores = _enter(x.get('hores'), t('Hores'), 1, 60) if _text(x.get('hores')) else None
    torn = x.get('torn')
    if torn not in TORNS:
        raise Error(t('Tria el torn.'))
    aula = _text(x.get('aula'))
    if aula and not db.execute('select 1 from aules where codi=?', (aula,)).fetchone():
        raise Error(t('No existeix l\'aula «{0}».', aula))

    classes = [f for f in franges(db) if f['tipus'] == 'classe']

    def franja(valor, nom):
        if not _text(valor):
            return None
        num = _enter(valor, nom, 1, 99)
        if num not in [f['num'] for f in classes]:
            raise Error(t('{0}: no hi ha cap franja de classe amb el número {1}.', nom, num))
        return num

    desde, fins = franja(x.get('desde'), t('Començament')), franja(x.get('fins'), t('Final'))
    if classes and not hores_del_grup(classes, torn, desde, fins):
        raise Error(t('Amb aquest torn i aquestes hores, el grup no té cap hora de classe.'))
    primera = None if _text(x.get('primera')) == '' else int(_text(x.get('primera')) == '1')
    # El que coincideix amb el que ja es faria no es desa: així segueix el torn i les franges si canvien.
    del_torn = hores_del_grup(classes, torn)
    if del_torn and desde == del_torn[0]['num']:
        desde = None
    if del_torn and fins == del_torn[-1]['num']:
        fins = None
    if primera == _primera_per_defecte(grup[0]):
        primera = None
    return codi, hores, torn, aula, desde, fins, primera, _revisa_origens(db, x, codi, grup[0])


def _revisa_origens(db, x, codi, bloc):
    """Els grups d'on surt un desdoblament, com es desen. Si no se'n diu res, es queden els que hi havia."""
    if x.get('origens') is None:
        return ', '.join(desdoblaments(db).get(codi, ()))
    codis, triats = _codis(db), []
    for escrit in _separa(_text(x['origens'])):
        origen = codis['grups'].troba(_codi_o_nom_de_grup(escrit, codis))
        if not origen:
            raise Error(t('Desdoblament de: no existeix el grup «{0}».', escrit))
        if origen == codi:
            raise Error(t('«{0}» no pot ser un desdoblament d\'ell mateix.', codi))
        if db.execute('select bloc from grups where codi=?', (origen,)).fetchone()[0] != bloc:
            raise Error(t('«{0}» és d\'un altre bloc: un desdoblament ha de ser del mateix.', origen))
        if origen not in triats:
            triats.append(origen)
    return ', '.join(sorted(triats))


def _comprova_nivells(db):
    """Un desdoblament surt de grups sencers, no d'un altre desdoblament."""
    de = desdoblaments(db)
    for fill, origens in de.items():
        for origen in origens:
            if origen in de:
                raise Error(t('«{0}» no pot sortir de «{1}», que ja és un desdoblament: posa-hi el grup '
                              'sencer.', fill, origen))


# --- Desdoblaments: grups que comparteixen alumnes ----------------------------------------------

def parelles(origens, grups):
    """Les parelles (grup sencer, desdoblament) que tenen alumnes en comú, entre els `grups` que hi ha."""
    return [(origen, fill) for fill, seus in sorted(origens.items()) for origen in seus
            if fill in grups and origen in grups]


def no_hi_caben(grups, classes, origens):
    """Un avís per a cada parella amb més hores de les que els seus alumnes poden fer."""
    per_codi = {g['codi']: g for g in grups}
    lliures = {c: [f['num'] for f in hores_del_grup(classes, g['torn'], g['desde'], g['fins'])]
               for c, g in per_codi.items()}
    nom = lambda c: per_codi[c]['nom'] or c
    avisos = []
    for origen, fill in parelles(origens, per_codi):
        a, b = per_codi[origen]['assignades'], per_codi[fill]['assignades']
        caben = DIES * len(set(lliures[origen]) | set(lliures[fill]))
        if a and b and a + b > caben:
            avisos.append(t('Els alumnes de {0} que fan {1} tenen {2} hores ({3} + {4}) i només n\'hi '
                            'caben {5}.', nom(origen), nom(fill), a + b, a, b, caben))
    return avisos


def _escriu_grup(db, fila):
    db.execute('insert or replace into grup_config(codi, hores, torn, aula, desde, fins, a_primera, origens) '
               'values(?,?,?,?,?,?,?,?)', fila)


# --- Importar les hores per grup --------------------------------------------------------------

# Les mateixes columnes que la descàrrega d'«Hores per grup».
PLANTILLA_GRUPS = [
    (marca('Grup'), '1ESOA', marca('El codi o el nom del grup, tal com és al programa.')),
    (marca('Torn'), marca('Matí'), marca('Matí, Tarda o Tot el dia.')),
    (marca('Horari'), '08:00–14:30', marca('La primera i l\'última hora en què pot fer classe, com a les franges.')),
    (marca('Comença a primera'), marca('Sí'), marca('Sí o No: si comença cada dia a la primera hora.')),
    (marca('Aula'), 'A01', marca('El codi de l\'aula del grup.')),
    (marca('Previstes'), '30', marca('Hores setmanals previstes.')),
    (marca('Desdoblament de'), '', marca('Si el grup és una part d\'un altre, el codi o el nom del grup sencer. Si té alumnes de més '
                            'd\'un, separa\'ls amb comes. Per treure-ho, escriu-hi «Cap».')),
]
INSTRUCCIONS_GRUPS = marca([
    'Una fila per grup. Només cal la columna «Grup» i les que vulguis canviar.',
    'Una cel·la buida no canvia res.',
])
COLUMNES_GRUPS = {
    'codi': ('grup', 'codi grup'), 'hores': ('previstes', 'hores previstes', 'hores setmanals', 'hores'),
    'torn': ('torn',), 'horari': ('horari',), 'primera': ('comenca a primera',), 'aula': ('aula', 'codi aula'),
    'origens': ('desdoblament de',),
}


NOMS_TORN = marca({'mati': 'Matí', 'tarda': 'Tarda', 'tot': 'Tot el dia'})
# El que s'accepta a les cel·les, en qualsevol idioma.
TORNS_ESCRITS = {'tot': 'tot', **accepta({nom: torn for torn, nom in NOMS_TORN.items()})}
SI_NO = accepta({marca('Sí'): '1', marca('No'): '0'})
CAP = accepta({marca('Cap'): ''})


def plantilla_grups():
    return plantilla_amb_exemple(marca('Hores per grup'), PLANTILLA_GRUPS, INSTRUCCIONS_GRUPS)


def _fila_de_grup(x, actual, codis, classes):
    """El que diu una fila, completat amb el que el grup ja té."""
    torn = TORNS_ESCRITS.get(_capcalera(x['torn'])) if x.get('torn') else actual['torn']
    if not torn:
        raise Error(t('A «Torn» hi ha d\'anar Matí, Tarda o Tot el dia.'))
    escrit = _capcalera(x.get('primera', ''))
    primera = SI_NO.get(escrit) if escrit else '1' if actual['primera'] else '0'
    if primera is None:
        raise Error(t('A «Comença a primera» hi ha d\'anar Sí o No.'))

    # L'horari escrit només compta si és diferent del que ja es fa: en canviar de torn, l'antic no serveix.
    desde, fins = actual['desde'], actual['fins']
    horari = re.sub(r'\s', '', x.get('horari', ''))
    if torn != actual['torn']:
        desde, fins = None, None
    if horari:
        hores = [h.zfill(5) for h in re.split('[–—-]', horari)]
        if hores != [actual['inici'], actual['final']]:
            inicis = {f['inici']: f['num'] for f in classes}
            finals = {f['final']: f['num'] for f in classes}
            if len(hores) != 2 or hores[0] not in inicis or hores[1] not in finals:
                raise Error(t('Horari «{0}»: escriu l\'inici i el final de dues hores de classe, com ara '
                              '08:40–14:50.', x["horari"]))
            desde, fins = inicis[hores[0]], finals[hores[1]]

    aula = x.get('aula') or actual['aula']
    origens = x.get('origens') or None  # buit: no canvia res
    if origens and _capcalera(origens) in CAP:
        origens = ''
    return {'codi': actual['codi'], 'hores': x.get('hores') or actual['previstes'], 'torn': torn,
            'aula': codis['aules'].troba(aula) or aula, 'desde': desde, 'fins': fins, 'primera': primera,
            'origens': origens}


def importa_grups(db, contingut):
    """Importa les hores per grup. O hi entra tot, o no es canvia res."""
    files = llegeix(contingut)
    for inici, fila in enumerate(files[:10]):
        capcalera = capcalera_de(fila)
        posicions = {camp: capcalera.index(nom) for camp, noms in COLUMNES_GRUPS.items()
                     for nom in reversed(noms) if nom in capcalera}
        if 'codi' in posicions and len(posicions) > 1:
            break
    else:
        raise Error(t('No trobo la columna «Grup» i cap de les altres: «Torn», «Horari», «Comença a '
                      'primera», «Aula», «Previstes» o «Desdoblament de».'))
    if 'materia' in capcalera:
        raise Error(t('Aquest fitxer porta matèries: importa\'l a la pestanya «Assignacions».'))

    codis = _codis(db)
    classes = [f for f in franges(db) if f['tipus'] == 'classe']
    actuals = {g['codi']: g for g in quadre(db)['grups']}
    # El quadre porta les hores efectives; per desar cal el que hi ha escrit (buit: el del torn).
    escrites = {c: (desde, fins) for c, desde, fins in db.execute('select codi, desde, fins from grup_config')}
    bones, errors, vistes, saltades = [], [], {}, 0
    for numero, fila in enumerate(files[inici + 1:], inici + 2):
        x = {camp: _cella(fila[i]) if i < len(fila) else '' for camp, i in posicions.items()}
        if not x['codi']:
            saltades += any(_cella(v) for v in fila)
            continue
        try:
            codi = codis['grups'].troba(_codi_o_nom_de_grup(x['codi'], codis))
            if not codi:
                raise Error(t('No existeix el grup «{0}».', x["codi"]))
            if codi in vistes:
                raise Error(t('repeteix el grup de la fila {0}.', vistes[codi]))
            vistes[codi] = numero
            desde, fins = escrites.get(codi, (None, None))
            actual = {**actuals[codi], 'desde': desde, 'fins': fins}
            bones.append(_revisa_grup(db, _fila_de_grup(x, actual, codis, classes)))
        except Error as e:
            errors.append(t('Fila {0}: {1}', numero, e))
    if errors:
        mes = t('\n… i {0} errors més.', len(errors) - 8) if len(errors) > 8 else ''
        raise Error(t('No s\'ha importat res. Corregeix el fitxer:\n') + '\n'.join(errors[:8]) + mes)

    with db:
        for bona in bones:
            _escriu_grup(db, bona)
        _comprova_nivells(db)
    return {'importades': len(bones), 'saltada': saltades}


def quadre(db):
    """Compara les hores assignades amb les previstes, per a cada docent i cada grup."""
    totes = assignacions(db)
    classes = [f for f in franges(db) if f['tipus'] == 'classe']
    previstes = dict(db.execute('select codi, hores from prof_hores'))
    docents = [{'codi': codi, 'nom': nom, 'departament': departament, 'previstes': previstes.get(codi, HORES_DOCENT),
                'assignades': _suma([a for a in totes if codi in _separa(a['profs'])])}
               for codi, nom, departament in db.execute('select codi, nom, departament from professorat order by codi')]

    from . import sense_grup  # aquí dins: fa servir aquest mòdul

    sense_grup.completa_quadre(db, docents)

    config = {f[0]: f[1:] for f in db.execute(
        'select codi, hores, torn, aula, desde, fins, a_primera from grup_config')}
    grups, origens = [], desdoblaments(db)
    for codi, nom, bloc in db.execute('select codi, nom, bloc from grups order by codi'):
        hores, torn, aula, desde, fins, primera = config.get(
            codi, (None, 'mati' if es_eso(bloc) else 'tot', '', None, None, None))
        lliures = hores_del_grup(classes, torn, desde, fins)
        grups.append({'codi': codi, 'nom': nom, 'bloc': bloc, 'torn': torn, 'aula': aula, 'previstes': hores,
                      'desde': desde, 'fins': fins, 'origens': origens.get(codi, []),
                      'primera': _primera_per_defecte(bloc) if primera is None else bool(primera),
                      'inici': lliures[0]['inici'] if lliures else '', 'final': lliures[-1]['final'] if lliures else '',
                      'disponibles': DIES * len(lliures),
                      'assignades': _suma([a for a in totes if a['grup'] == codi])})

    hores_alhora = {}
    for a in totes:
        if a['alhora']:
            hores_alhora.setdefault(a['alhora'].casefold(), (a['alhora'], set()))[1].add(a['hores'])
    avisos = [t('Alhora «{0}»: les files no tenen les mateixes hores.', nom)
              for nom, hores in hores_alhora.values() if len(hores) > 1]
    return {'docents': docents, 'grups': grups,
            'avisos': avisos + no_hi_caben(grups, classes, origens)
            + _avisos_de_trimestres(totes, noms(db, 'grups'), noms(db, 'materies'))}


def _avisos_de_trimestres(totes, nom_grup, nom_materia):
    """Hores que un grup tindria lliures una part del curs."""
    avisos, relleus = [], {}
    for a in totes:
        if a['alhora']:
            relleus.setdefault((a['grup'], a['alhora'].casefold()), (a['alhora'], set()))[1].add(a['trimestre'])
        elif a['trimestre']:
            avisos.append(t('{0} · {1} és d\'un trimestre i no té «Alhora»: aquella hora queda lliure la '
                            'resta del curs.',
                            nom_grup.get(a["grup"], a["grup"]), nom_materia.get(a["materia"], a["materia"])))
    for (grup, _), (nom, trimestres) in relleus.items():
        if 0 not in trimestres and len(trimestres) < 3:
            falten = t(' i ').join(t(nom_t) for num, nom_t in NOM_TRIMESTRE.items() if num not in trimestres)
            avisos.append(t('Alhora «{0}»: el grup {1} no hi té res al {2} trimestre.',
                            nom, nom_grup.get(grup, grup), falten))
    return avisos


def tot(db):
    from . import carrecs  # aquí dins: fa servir aquest mòdul

    return {'assignacions': assignacions(db), 'franges': franges(db), 'quadre': quadre(db),
            'carrecs': carrecs.tots(db), 'usos_franja': usos_de_les_franges(db)}
