"""Cada horari (un institut i un curs) és un fitxer propi dins de la carpeta de dades."""
import datetime
import re
import sqlite3
import tempfile
import unicodedata
from contextlib import closing
from pathlib import Path

from . import copies, dades, exporta
from .dades import Error
from .idiomes import t

# El nom del fitxer, sense «.db». Admet els que posa el navegador en baixar-lo dues vegades: «horari (1)».
_ID = re.compile(r'^\w([\w() .-]*[\w)-])?$')
_CAPCALERA_SQLITE = b'SQLite format 3\x00'


def cami(carpeta, ident):
    """El fitxer d'un horari que ja existeix."""
    if not ident or not _ID.match(ident) or not (carpeta / f'{ident}.db').is_file():
        raise Error(t('Tria un institut i un curs.'))
    return carpeta / f'{ident}.db'


def _llegeix(fitxer, copia=False):
    """Nom i mida d'un horari o d'una còpia, sense modificar el fitxer."""
    with closing(dades.obre_lectura(fitxer, acaba=not copia)) as db:
        taules = {n for n, in db.execute("select name from sqlite_master where type='table'")}
        if not {'bloc', 'grups', 'professorat'} <= taules:
            return None
        info = dict(db.execute('select clau, valor from info')) if 'info' in taules else {}
        compta = lambda t: db.execute(f'select count(*) from {t}').fetchone()[0] if t in taules else 0
        return {'id': fitxer.stem, 'institut': info.get('institut', ''), 'curs': info.get('curs', ''),
                'grups': compta('grups'), 'docents': compta('professorat'), 'assignacions': compta('carrega')}


def etiqueta(fitxer):
    """Com s'anomena un horari: institut i curs."""
    try:
        horari = _llegeix(fitxer)
    except sqlite3.Error:  # malmès o agafat: per al registre, n'hi ha prou amb el nom del fitxer
        horari = None
    if not horari:
        return fitxer.stem
    return ' · '.join(x for x in (horari['institut'], horari['curs']) if x) or fitxer.stem


def _primera_copia_bona(fitxer):
    """El que diu la còpia més nova que ara es pugui llegir, o None."""
    for c in copies.llista(fitxer):
        copia = copies.carpeta(fitxer) / c['nom']
        try:
            if not copies.malmesa(copia) and (horari := _llegeix(copia, copia=True)):
                return horari
        except sqlite3.Error:
            pass
    return None


def tots(carpeta, amb_malmesos=True):
    """Els horaris que hi ha, i els malmesos: els que no es poden llegir però tenen alguna còpia bona.

    Buscar-la pot ser lent: sense `amb_malmesos`, no es fa.
    """
    bons, malmesos = [], []
    for fitxer in sorted(carpeta.glob('*.db')):
        if not _ID.match(fitxer.stem):
            continue
        try:
            horari = _llegeix(fitxer)
        except sqlite3.Error as e:
            if not copies.es_corrupcio(e):  # agafat o sense permís: no vol dir que estigui malament
                continue
            horari = None
        if horari:
            bons.append(horari)
        elif amb_malmesos and (de_la_copia := _primera_copia_bona(fitxer)):
            malmesos.append({'id': fitxer.stem, 'institut': de_la_copia['institut'] or fitxer.stem,
                             'curs': de_la_copia['curs'], 'malmes': True})
    return sorted(bons, key=lambda h: (h['curs'], h['institut'].casefold()), reverse=True), malmesos


def llista(carpeta):
    return tots(carpeta, amb_malmesos=False)[0]


def _revisa(carpeta, institut, curs, excepte=None):
    institut = ' '.join(str(institut or '').split())
    curs = str(curs or '').strip()
    if not institut:
        raise Error(t('Escriu el nom de l\'institut.'))
    anys = re.fullmatch(r'(\d{4})-(\d{4})', curs)
    if not anys or int(anys[2]) != int(anys[1]) + 1:
        raise Error(t('El curs s\'escriu així: 2027-2028.'))
    bons, malmesos = tots(carpeta)  # un de malmès es pot recuperar: el seu nom no es pot repetir
    for h in bons + malmesos:
        if h['id'] != excepte and h['curs'] == curs and h['institut'].casefold() == institut.casefold():
            raise Error(t('Ja hi ha un horari de «{0}» per al curs {1}.', h["institut"], curs))
    return institut, curs


def pla(text):
    """El text en minúscules, sense accents ni espais, per a un nom de fitxer."""
    text = unicodedata.normalize('NFKD', text.replace('œ', 'oe')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', text).strip('-')


def _nom_de_fitxer(institut, curs):
    return f'{pla(institut) or "horari"}_{curs}'


def nom_descarrega(fitxer):
    """El nom per als fitxers que es descarreguen d'un horari: institut i curs, si en té."""
    horari = _llegeix(fitxer)
    return _nom_de_fitxer(horari['institut'], horari['curs']) if horari and horari['institut'] else fitxer.stem


def nom_copia(fitxer):
    """El nom d'una descàrrega que serveix de còpia de seguretat: amb la data i l'hora, perquè no es confonguin."""
    return f'{nom_descarrega(fitxer)}_{datetime.datetime.now():%Y-%m-%d_%H-%M-%S}'


def _nou_id(carpeta, institut, curs):
    base = _nom_de_fitxer(institut, curs)
    ident, n = base, 2
    while (carpeta / f'{ident}.db').exists():
        ident, n = f'{base}-{n}', n + 1
    return ident


def _posa_nom(db, institut, curs):
    with db:
        db.executemany('insert or replace into info values(?,?)', [('institut', institut), ('curs', curs)])


def anomena(carpeta, ident, institut, curs):
    """Posa o canvia l'institut i el curs d'un horari."""
    fitxer = cami(carpeta, ident)
    institut, curs = _revisa(carpeta, institut, curs, excepte=ident)
    with closing(dades.obre(fitxer)) as db:
        _posa_nom(db, institut, curs)


def _prepara(nou, origen, contingut):
    """Omple el fitxer d'un horari nou a partir d'un altre horari o d'un fitxer."""
    if origen:
        with closing(sqlite3.connect(origen)) as a, closing(sqlite3.connect(nou)) as b:
            a.backup(b)
    elif contingut and contingut.startswith(_CAPCALERA_SQLITE):
        nou.write_bytes(contingut)
        try:
            if not _llegeix(nou):
                raise Error(t('Aquest fitxer no és de l\'Horaria.'))
        except sqlite3.Error as e:
            raise Error(t('Aquest fitxer està malmès.')) from e
    elif contingut is not None:
        if not contingut.startswith(b'PK'):
            raise Error(t('Tria l\'Excel de «Descarrega-ho tot» o el fitxer .db de «Descarrega les '
                          'dades».'))
        with closing(dades.obre(nou)) as db:
            exporta.importa_tot(db, contingut)


def importa(carpeta, contingut, institut='', curs=''):
    """Porta un horari sencer tal com és. Del fitxer .db en conserva també l'horari generat i els retocs.

    El nom surt del fitxer si no es diu. Si falta o ja n'hi ha un d'igual, no crea res i retorna què cal demanar.
    """
    carpeta.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=carpeta) as temporal:
        nou = Path(temporal) / 'nou.db'
        _prepara(nou, None, contingut)
        del_fitxer = _llegeix(nou)
        institut, curs = institut or del_fitxer['institut'], curs or del_fitxer['curs']
        try:
            institut, curs = _revisa(carpeta, institut, curs)
        except Error as e:
            return {'cal_nom': str(e), 'institut': institut, 'curs': curs}
        with closing(dades.obre(nou)) as db:
            _posa_nom(db, institut, curs)
            generat = bool(db.execute('select 1 from sessio').fetchone())
        ident = _nou_id(carpeta, institut, curs)
        nou.rename(carpeta / f'{ident}.db')
    return {'id': ident, 'generat': generat}


def crea(carpeta, institut, curs, origen='', contingut=None, amb_carrega=True):
    """Crea un horari: de zero, copiant-ne un altre (`origen`) o des d'un fitxer (`contingut`)."""
    institut, curs = _revisa(carpeta, institut, curs)
    carpeta.mkdir(parents=True, exist_ok=True)
    font = cami(carpeta, origen) if origen else None
    ident = _nou_id(carpeta, institut, curs)
    # Es prepara en una carpeta a part: si alguna cosa falla, no queda cap horari a mig fer.
    with tempfile.TemporaryDirectory(dir=carpeta) as temporal:
        nou = Path(temporal) / 'nou.db'
        _prepara(nou, font, contingut)
        with closing(dades.obre(nou)) as db:
            _posa_nom(db, institut, curs)
            with db:
                # Un horari nou comença sense res generat.
                db.execute('delete from sessio')
                db.execute('delete from generat')
                db.execute('delete from retoc')
                db.execute('delete from anterior')
                db.execute('delete from proposta')
                db.execute('delete from carrec_fix')
                if origen:  # les desiderates són de cada curs: no es copien d'un altre
                    db.execute('delete from desiderata')
                if not amb_carrega:
                    db.execute('delete from carrega')
                    db.execute('delete from carrec')
        nou.rename(carpeta / f'{ident}.db')
    return ident
