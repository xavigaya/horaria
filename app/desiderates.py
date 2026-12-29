"""Les desiderates: les hores que cada docent voldria no tenir classe.

Totes acaben sent caselles (dia, franja) en què el docent no vol feina. Les marcades com a obligatòries es
compleixen sempre; les altres, si l'horari surt. No es demanen mai els motius.
"""
import json
import re

from . import carrega, dades, importa
from .dades import Error
from .idiomes import en_tots, marca, t

DIES = marca(('Dilluns', 'Dimarts', 'Dimecres', 'Dijous', 'Divendres'))
PARTS = marca({'mati': 'Matí', 'tarda': 'Tarda', 'dia': 'Tot el dia'})
VORES = marca({'mati': 'Matí', 'tarda': 'Tarda'})
LIMIT_PER_DEFECTE = 4  # hores soltes que pot demanar cada docent

CAMPS = ('hores', 'lliure_dia', 'lliure_part', 'sense_primera', 'sense_ultima',
         'obliga_hores', 'obliga_lliure', 'obliga_vores')
# Columnes de l'Excel. El «Nom» i el «Compliment» són només per llegir.
TITOLS = ('Codi', 'Nom', *DIES, 'Dia lliure', 'Part lliure', 'Sense primera hora', 'Sense última hora',
          'Hores obligatòries', 'Lliure obligatori', 'Primera i última obligatòries', 'Compliment')
INSTRUCCIONS = marca((
    'Una fila per docent. Deixa la fila buida si no demana res: el programa no hi canvia res.',
    'Dilluns a Divendres: les hores que es volen lliures, amb l\'hora en què comencen i separades per comes. '
    'Per exemple: 8:40, 9:35',
    'Dia lliure: un dia de la setmana. Part lliure: Matí, Tarda o Tot el dia (si es deixa buit, tot el dia).',
    'Sense primera hora i Sense última hora: Matí o Tarda.',
    'Les columnes «obligatòries» són per a la direcció: Sí si s\'ha de complir sempre.',
    'No s\'hi han de posar mai els motius.',
))


# --- Desar i llegir --------------------------------------------------------------------------

def limit(db):
    fila = db.execute('select valor from regla where clau=?', ('desiderates_hores',)).fetchone()
    return LIMIT_PER_DEFECTE if not fila or fila[0] is None else fila[0]


def desa_limit(db, x):
    valor = carrega._enter(x.get('limit'), t('Hores per docent'), 0, 40)
    with db:
        db.execute('insert or replace into regla values(?,?)', ('desiderates_hores', valor))


def totes(db):
    """{codi: desiderata} del professorat que en té."""
    resultat = {}
    for fila in db.execute(f'select codi, {", ".join(CAMPS)} from desiderata order by codi'):
        d = dict(zip(CAMPS, fila[1:]))
        d['hores'] = json.loads(d['hores'])
        for camp in ('obliga_hores', 'obliga_lliure', 'obliga_vores'):
            d[camp] = bool(d[camp])
        resultat[fila[0]] = d
    return resultat


def _classes(db):
    return [f for f in carrega.franges(db) if f['tipus'] == 'classe']


def _revisa(db, x, maxim=None):
    """Comprova una desiderata i la retorna neta."""
    maxim = limit(db) if maxim is None else maxim
    codi = str(x.get('codi') or '').strip()
    if not db.execute('select 1 from professorat where codi=?', (codi,)).fetchone():
        raise Error(t('No existeix el docent «{0}».', codi))
    nums = {f['num'] for f in _classes(db)}
    hores = x.get('hores') or []
    if not isinstance(hores, list) or not all(
            isinstance(h, list) and len(h) == 2 and h[0] in range(len(DIES)) and h[1] in nums for h in hores):
        raise Error(t('Aquestes hores no són vàlides.'))
    hores = sorted([list(h) for h in {tuple(h) for h in hores}])
    if len(hores) > maxim:
        raise Error(t('{0} demana {1} hores lliures i el màxim és {2}.', codi, len(hores), maxim))
    dia = x.get('lliure_dia')
    dia = None if dia in (None, '') else carrega._enter(dia, t('Dia lliure'), 0, len(DIES) - 1)
    part = (x.get('lliure_part') or 'dia') if dia is not None else ''
    primera, ultima = x.get('sense_primera') or '', x.get('sense_ultima') or ''
    if (part and part not in PARTS) or any(v and v not in VORES for v in (primera, ultima)):
        raise Error(t('Aquesta desiderata no és vàlida.'))
    return codi, {'hores': hores, 'lliure_dia': dia, 'lliure_part': part,
                  'sense_primera': primera, 'sense_ultima': ultima,
                  **{c: bool(x.get(c)) for c in ('obliga_hores', 'obliga_lliure', 'obliga_vores')}}


def _escriu(db, codi, d):
    """Desa una desiderata ja comprovada; si no demana res, treu la que hi havia."""
    if not (d['hores'] or d['lliure_dia'] is not None or d['sense_primera'] or d['sense_ultima']):
        db.execute('delete from desiderata where codi=?', (codi,))
        return
    valors = {**d, 'hores': json.dumps(d['hores'])}
    marques = ','.join('?' * (len(CAMPS) + 1))
    db.execute(f'insert or replace into desiderata(codi, {", ".join(CAMPS)}) values({marques})',
               [codi, *(valors[c] for c in CAMPS)])


def desa(db, x):
    codi, d = _revisa(db, x)
    with db:
        _escriu(db, codi, d)


def esborra(db, codi):
    with db:
        db.execute('delete from desiderata where codi=?', (codi,))


# --- Què demana cadascú ----------------------------------------------------------------------

def _del_torn(classes, torn):
    return [f for f in classes if (f['inici'] < carrega.INICI_TARDA) == (torn == 'mati')]


def peticions(d, classes):
    """Les peticions d'una desiderata: (tipus, text, caselles {(dia, número de franja)}, obligatòria).

    Cada hora solta és una petició a part, perquè se'n puguin complir unes i no unes altres.
    """
    inicis = {f['num']: f['inici'] for f in classes}
    resultat = []
    if d['lliure_dia'] is not None:
        part = d['lliure_part']
        franges = classes if part == 'dia' else _del_torn(classes, part)
        text = t('{0} lliure', t(DIES[d["lliure_dia"]])) + ('' if part == 'dia' else f' ({t(PARTS[part]).lower()})')
        resultat.append(('lliure', text, {(d['lliure_dia'], f['num']) for f in franges}, d['obliga_lliure']))
    for camp, posicio in (('sense_primera', 0), ('sense_ultima', -1)):
        franges = _del_torn(classes, d[camp]) if d[camp] else []
        if franges:
            torn = t(VORES[d[camp]]).lower()
            resultat.append(('vora', (t('Sense primera hora ({0})', torn) if posicio == 0
                                      else t('Sense última hora ({0})', torn)),
                             {(dia, franges[posicio]['num']) for dia in range(len(DIES))}, d['obliga_vores']))
    resultat += [('hora', f'{t(DIES[dia])} {inicis[num]}', {(dia, num)}, d['obliga_hores'])
                 for dia, num in d['hores'] if num in inicis]  # una franja esborrada ja no compta
    return [r for r in resultat if r[2]]


def de_cadascu(db):
    """{codi: les seves peticions}."""
    classes = _classes(db)
    return {codi: peticions(d, classes) for codi, d in totes(db).items()}


def caselles_demanades(db, nomes_obligatories=False):
    """{codi: caselles que demana lliures}."""
    resultat = {}
    for codi, llista in de_cadascu(db).items():
        for _, _, caselles, obligatoria in llista:
            if obligatoria or not nomes_obligatories:
                resultat.setdefault(codi, set()).update(caselles)
    return resultat


def incompliments(db):
    """Per a cada docent amb desiderata i horari, el que no s'ha complert: [(text, si era obligatori)]."""
    from . import sense_grup  # aquí dins: les guàrdies també miren les desiderates

    ocupat = {}
    for dia, franja, profs in db.execute('select dia, franja, profs from sessio'):
        for p in carrega._separa(profs):
            ocupat.setdefault(p, set()).add((dia, franja))
    guardies = sense_grup.reparteix(db)[0]
    for _, dia, franja, p in guardies:
        ocupat.setdefault(p, set()).add((dia, franja))
    for dia, franja, p, _ in sense_grup.collocacio(db, guardies)[0]:
        ocupat.setdefault(p, set()).add((dia, franja))
    for p, reunions in sense_grup.dels_docents(db).items():
        if p in ocupat:  # sense horari encara no hi ha res per jutjar
            ocupat[p] |= set(reunions)
    return {codi: [(text, bool(obligatoria)) for _, text, caselles, obligatoria in llista if caselles & ocupat[codi]]
            for codi, llista in de_cadascu(db).items() if codi in ocupat}


def estat(db):
    """El que ensenya la pantalla."""
    tenen, fallen = totes(db), incompliments(db)
    docents = [{'codi': codi, 'nom': nom or '', 'departament': departament or '',
                'desiderata': tenen.get(codi), 'incompleix': fallen.get(codi)}
               for codi, nom, departament in db.execute(
                   'select codi, nom, departament from professorat order by codi')]
    return {'docents': docents, 'limit': limit(db), 'franges': _classes(db)}


# --- Excel -----------------------------------------------------------------------------------

def files(db):
    """Una fila per docent, amb les columnes de `TITOLS`."""
    ara = estat(db)
    inicis = {f['num']: f['inici'] for f in ara['franges']}

    def si(valor):
        return t('Sí') if valor else ''

    resultat = []
    for docent in ara['docents']:
        d, fallen = docent['desiderata'], docent['incompleix']
        fila = [docent['codi'], docent['nom']]
        if d:
            fila += [', '.join(inicis[n] for dia, n in d['hores'] if dia == i and n in inicis) for i in range(len(DIES))]
            fila += [t(DIES[d['lliure_dia']]) if d['lliure_dia'] is not None else '', t(PARTS.get(d['lliure_part'], '')),
                     t(VORES.get(d['sense_primera'], '')), t(VORES.get(d['sense_ultima'], '')),
                     si(d['obliga_hores']), si(d['obliga_lliure']), si(d['obliga_vores']),
                     '' if fallen is None else t('No: {0}', ', '.join(t('{0} (obligatori)', text) if obligatoria else text
                                                                      for text, obligatoria in fallen)) if fallen else t('Tot')]
        else:
            fila += [''] * (len(TITOLS) - 2)
        resultat.append(fila)
    return resultat


def importa_excel(db, contingut):
    """Importa les desiderates d'un Excel. O hi entra tot, o no es canvia res."""
    return importa_files(db, importa.llegeix(contingut))


def importa_files(db, full, maxim=None):
    dies_escrits = [[importa._capcalera(nom) for nom in en_tots(dia)] for dia in DIES]
    for inici, fila in enumerate(full[:10]):
        capcalera = importa.capcalera_de(fila)
        # També serveixen les columnes d'un formulari, com «Hores lliures [Dilluns]».
        dies = {i: n for n, dia in enumerate(DIES) for i, titol in enumerate(capcalera)
                if titol == dia.lower() or any(f'[{nom}]' in titol for nom in dies_escrits[n])}
        if 'codi' in capcalera and dies:
            break
    else:
        raise Error(t('No trobo les columnes «Codi» i els dies de la setmana.'))

    def columna(titol):
        nom = importa._capcalera(titol)
        return capcalera.index(nom) if nom in capcalera else None

    columnes = {camp: columna(titol) for camp, titol in (
        ('lliure_dia', 'Dia lliure'), ('lliure_part', 'Part lliure'), ('sense_primera', 'Sense primera hora'),
        ('sense_ultima', 'Sense última hora'), ('obliga_hores', 'Hores obligatòries'),
        ('obliga_lliure', 'Lliure obligatori'), ('obliga_vores', 'Primera i última obligatòries'))}
    codis = dades.codis(db, 'professorat')
    num_de = {f['inici']: f['num'] for f in _classes(db)}
    abans = totes(db)
    dia_de = {'': None, **importa.accepta({d: i for i, d in enumerate(DIES)})}
    part_de = {'dia': 'dia', '': '', **importa.accepta({nom: part for part, nom in PARTS.items()})}
    vora_de = {'': '', **importa.accepta({'No': '', **{nom: vora for vora, nom in VORES.items()}})}
    si_no = {'x': True, '1': True, '0': False, '': False, **importa.accepta({'Sí': True, 'No': False})}

    bones, errors, vistes = [], [], set()
    for numero, fila in enumerate(full[inici + 1:], inici + 2):
        def cella(i):
            return importa._cella(fila[i]) if i is not None and i < len(fila) else ''

        text = {camp: cella(i) for camp, i in columnes.items()}
        demana = [(n, cella(i)) for i, n in dies.items()]
        if not any(v for _, v in demana) and not any(
                text[c] for c in ('lliure_dia', 'sense_primera', 'sense_ultima')):
            continue  # una fila sense cap petició no canvia res
        codi = cella(capcalera.index('codi'))
        try:
            escrit, codi = codi, codis.troba(codi)
            if not codi:
                raise Error(t('No existeix el docent «{0}».', escrit))
            if codi in vistes:
                raise Error(t('El docent {0} surt més d\'una vegada.', codi))
            vistes.add(codi)

            def tria(camp, valors, nom):
                valor = importa._capcalera(text[camp])
                if valor not in valors:
                    raise Error(t('{0}: no entenc «{1}».', nom, text[camp]))
                return valors[valor]

            hores = []
            for dia, valor in demana:
                for tros in filter(str.strip, re.split(r'[,;]', valor)):
                    troba = re.match(r'\s*(\d{1,2})[:.h](\d{2})', tros)
                    hora = f'{int(troba[1]):02}:{troba[2]}' if troba else None
                    if hora not in num_de:
                        raise Error(t('{0}: cap hora de classe comença a les «{1}».', t(DIES[dia]), tros.strip()))
                    hores.append([dia, num_de[hora]])
            x = {'codi': codi, 'hores': hores,
                 'lliure_dia': tria('lliure_dia', dia_de, t('Dia lliure')),
                 'lliure_part': tria('lliure_part', part_de, t('Part lliure')),
                 'sense_primera': tria('sense_primera', vora_de, t('Sense primera hora')),
                 'sense_ultima': tria('sense_ultima', vora_de, t('Sense última hora'))}
            for camp, nom in (('obliga_hores', t('Hores obligatòries')), ('obliga_lliure', t('Lliure obligatori')),
                              ('obliga_vores', t('Primera i última obligatòries'))):
                # Sense la columna, es manté el que la direcció ja havia marcat.
                x[camp] = (tria(camp, si_no, nom) if columnes[camp] is not None
                           else abans.get(codi, {}).get(camp, False))
            bones.append(_revisa(db, x, maxim))
        except Error as e:
            errors.append(t('Fila {0}: {1}', numero, e))
    if errors:
        mes = t('\n… i {0} errors més.', len(errors) - 8) if len(errors) > 8 else ''
        raise Error(t('No s\'ha importat res. Corregeix el fitxer:\n') + '\n'.join(errors[:8]) + mes)
    with db:
        for codi, d in bones:
            _escriu(db, codi, d)
    return {'importades': len(bones)}


def restaura(db, full):
    """Carrega el full d'una descàrrega completa. El límit queda on calgui perquè hi càpiga tot."""
    importa_files(db, full, maxim=40)
    llargues = [len(d['hores']) for d in totes(db).values()]
    desa_limit(db, {'limit': max([LIMIT_PER_DEFECTE, *llargues])})


def sense_complir(db, docents):
    """Quantes peticions d'aquests docents no es compleixen a l'horari desat."""
    fallen = incompliments(db)
    return sum(len(fallen.get(x, ())) for x in docents)
