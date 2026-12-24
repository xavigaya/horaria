"""Franges horàries i càrrega lectiva: qui fa què, amb quin grup i quantes hores."""
import io
import re

import openpyxl

from .dades import BLOC_INICIAL, Error
from .importa import _capcalera, _text, llegeix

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
}
TITOLS = ['Grup', 'Matèria', 'Professor', 'Hores', 'Repartiment', 'Alhora']
INSTRUCCIONS = [
    'Una fila per cada matèria i grup. Escriu els codis tal com són al programa.',
    'Professor: el codi. Si n\'hi ha més d\'un (codocència), separa\'ls amb comes. Buit si encara no se sap.',
    'Hores: hores setmanals.',
    'Repartiment: com es reparteixen les hores, per exemple 2+1. Buit vol dir totes d\'una hora.',
    'Alhora: les files amb la mateixa etiqueta van a la mateixa hora (optatives, desdoblaments, grups que s\'ajunten).',
    'En importar, se substitueix la càrrega de les parelles grup i matèria que surten al fitxer.',
]


def _enter(valor, nom, minim, maxim):
    text = _text(valor)
    if not text.isdecimal() or not minim <= int(text) <= maxim:
        raise Error(f'{nom}: cal un número entre {minim} i {maxim}.')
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
        raise Error(f'{nom} ha de ser una hora, com ara 08:40.')
    return f'{int(trobat[1]):02}:{trobat[2]}'


def desa_franja(db, x, mode):
    num = _enter(x.get('num'), 'Número', 1, 99)
    inici, final = _hora(x.get('inici'), 'L\'inici'), _hora(x.get('final'), 'El final')
    tipus = 'esbarjo' if x.get('tipus') == 'esbarjo' else 'classe'
    if inici >= final:
        raise Error('El final ha de ser més tard que l\'inici.')
    actuals = franges(db)
    if mode == 'nova' and any(f['num'] == num for f in actuals):
        raise Error(f'Ja hi ha una franja amb el número {num}.')
    for f in actuals:
        if f['num'] != num and inici < f['final'] and f['inici'] < final:
            raise Error(f'Es trepitja amb la franja {f["num"]} ({f["inici"]}–{f["final"]}).')
    with db:
        db.execute('insert or replace into franja values(?,?,?,?)', (num, inici, final, tipus))


def esborra_franja(db, num):
    with db:
        db.execute('delete from franja where num=?', (num,))


# --- Assignacions -----------------------------------------------------------------------------

def assignacions(db):
    camps = ('id', 'grup', 'materia', 'profs', 'hores', 'repartiment', 'alhora')
    files = db.execute(f'select {", ".join(camps)} from carrega order by grup, materia, profs')
    return [dict(zip(camps, f)) for f in files]


def _codis(db):
    """Per a cada llista, el codi escrit de qualsevol manera → el codi desat."""
    return {taula: {c.casefold(): c for c, in db.execute(f'select codi from {taula}')}
            for taula in ('grups', 'materies', 'professorat')}


def _revisa(x, codis):
    """Comprova una assignació i la retorna neta."""
    def codi(taula, valor, nom):
        if not valor:
            raise Error(f'Falta {nom}.')
        if valor.casefold() not in codis[taula]:
            raise Error(f'No existeix {nom} «{valor}».')
        return codis[taula][valor.casefold()]

    grup = codi('grups', _text(x.get('grup')), 'el grup')
    materia = codi('materies', _text(x.get('materia')), 'la matèria')
    profs = []
    for p in _separa(_text(x.get('profs'))):
        p = codi('professorat', p, 'el docent')
        if p not in profs:
            profs.append(p)
    hores = _enter(x.get('hores'), 'Hores', 1, 40)
    repartiment = _text(x.get('repartiment')).replace(' ', '')
    if repartiment:
        if not re.fullmatch(r'\d+(\+\d+)*', repartiment):
            raise Error('El repartiment s\'escriu així: 2+1.')
        parts = [int(p) for p in repartiment.split('+')]
        if 0 in parts or sum(parts) != hores:
            raise Error(f'El repartiment {repartiment} no suma {hores} hores.')
    return {'grup': grup, 'materia': materia, 'profs': ', '.join(profs), 'hores': hores,
            'repartiment': repartiment, 'alhora': _text(x.get('alhora'))}


def _insereix(db, a):
    db.execute('insert into carrega(grup, materia, profs, hores, repartiment, alhora) '
               'values(:grup, :materia, :profs, :hores, :repartiment, :alhora)', a)


def desa(db, x):
    """Crea una assignació o, si porta `id`, la canvia."""
    a = _revisa(x, _codis(db))
    ident = x.get('id')
    repetida = db.execute('select id from carrega where grup=:grup and materia=:materia and profs=:profs', a).fetchone()
    if repetida and a['profs'] and repetida[0] != ident:
        raise Error('Aquest docent ja té aquesta matèria amb aquest grup. Edita l\'assignació que hi ha.')
    with db:
        if not ident:
            _insereix(db, a)
        elif not db.execute('update carrega set grup=:grup, materia=:materia, profs=:profs, hores=:hores, '
                            'repartiment=:repartiment, alhora=:alhora where id=:id', {**a, 'id': ident}).rowcount:
            raise Error('Aquesta assignació ja no existeix.')


def esborra(db, ident):
    with db:
        db.execute('delete from carrega where id=?', (ident,))


def importa(db, contingut):
    """Importa la càrrega d'un Excel. O hi entra tot, o no es canvia res."""
    files = llegeix(contingut)
    for inici, fila in enumerate(files[:10]):
        capcalera = [_capcalera(x) for x in fila]
        posicions = {camp: capcalera.index(nom) for camp, noms in COLUMNES.items()
                     for nom in reversed(noms) if nom in capcalera}
        if {'grup', 'materia', 'hores'} <= posicions.keys():
            break
    else:
        raise Error('No trobo les columnes «Grup», «Matèria» i «Hores».')

    codis = _codis(db)
    bones, errors, vistes, saltades = [], [], {}, 0
    for numero, fila in enumerate(files[inici + 1:], inici + 2):
        x = {camp: _text(fila[i]) if i < len(fila) else '' for camp, i in posicions.items()}
        if not x['grup'] and not x['materia']:
            saltades += any(_text(v) for v in fila)
            continue
        try:
            a = _revisa(x, codis)
        except Error as e:
            errors.append(f'Fila {numero}: {e}')
            continue
        clau = (a['grup'], a['materia'], a['profs'])
        if a['profs'] and clau in vistes:
            errors.append(f'Fila {numero}: repeteix la fila {vistes[clau]}.')
        vistes[clau] = numero
        bones.append(a)
    if errors:
        mes = f'\n… i {len(errors) - 8} errors més.' if len(errors) > 8 else ''
        raise Error('No s\'ha importat res. Corregeix el fitxer:\n' + '\n'.join(errors[:8]) + mes)

    substituides = 0
    with db:
        for grup, materia in {(a['grup'], a['materia']) for a in bones}:
            substituides += db.execute('delete from carrega where grup=? and materia=?', (grup, materia)).rowcount
        for a in bones:
            _insereix(db, a)
    return {'importades': len(bones), 'substituides': substituides, 'saltada': saltades}


def plantilla():
    llibre = openpyxl.Workbook()
    llibre.active.title = 'Càrrega'
    llibre.active.append(TITOLS)
    full = llibre.create_sheet('Instruccions')
    full.column_dimensions['A'].width = 110
    for text in INSTRUCCIONS:
        full.append([text])
    sortida = io.BytesIO()
    llibre.save(sortida)
    return sortida.getvalue()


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
    """Les hores que ha de fer un docent, o les hores i el torn d'un grup."""
    codi = _text(x.get('codi'))
    taula = 'professorat' if x.get('tipus') == 'docent' else 'grups'
    if not db.execute(f'select 1 from {taula} where codi=?', (codi,)).fetchone():
        raise Error(f'El codi «{codi}» no existeix.')
    with db:
        if taula == 'professorat':
            hores = _enter(x.get('hores'), 'Hores', 0, 40)
            db.execute('insert or replace into prof_hores values(?,?)', (codi, hores))
        else:
            hores = _enter(x.get('hores'), 'Hores', 1, 60) if _text(x.get('hores')) else None
            if x.get('torn') not in TORNS:
                raise Error('Tria el torn.')
            db.execute('insert or replace into grup_config values(?,?,?)', (codi, hores, x['torn']))


def quadre(db):
    """Compara les hores assignades amb les previstes, per a cada docent i cada grup."""
    totes = assignacions(db)
    classes = [f for f in franges(db) if f['tipus'] == 'classe']
    disponibles = {
        'mati': DIES * sum(f['inici'] < INICI_TARDA for f in classes),
        'tarda': DIES * sum(f['inici'] >= INICI_TARDA for f in classes),
        'tot': DIES * len(classes),
    }
    previstes = dict(db.execute('select codi, hores from prof_hores'))
    docents = [{'codi': codi, 'departament': departament, 'previstes': previstes.get(codi, HORES_DOCENT),
                'assignades': _suma([a for a in totes if codi in _separa(a['profs'])])}
               for codi, departament in db.execute('select codi, departament from professorat order by codi')]

    config = {codi: (hores, torn) for codi, hores, torn in db.execute('select codi, hores, torn from grup_config')}
    grups = []
    for codi, nom, bloc in db.execute('select codi, nom, bloc from grups order by codi'):
        hores, torn = config.get(codi, (None, 'mati' if bloc == BLOC_INICIAL else 'tot'))
        grups.append({'codi': codi, 'nom': nom, 'bloc': bloc, 'torn': torn, 'previstes': hores,
                      'disponibles': disponibles[torn],
                      'assignades': _suma([a for a in totes if a['grup'] == codi])})

    hores_alhora = {}
    for a in totes:
        if a['alhora']:
            hores_alhora.setdefault(a['alhora'].casefold(), (a['alhora'], set()))[1].add(a['hores'])
    avisos = [f'Alhora «{nom}»: les files no tenen les mateixes hores.'
              for nom, hores in hores_alhora.values() if len(hores) > 1]
    return {'docents': docents, 'grups': grups, 'avisos': avisos}


def tot(db):
    return {'assignacions': assignacions(db), 'franges': franges(db), 'quadre': quadre(db)}
