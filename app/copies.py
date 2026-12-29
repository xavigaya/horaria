"""Còpies de seguretat del fitxer de dades. Es desen a la carpeta «copies», al costat del fitxer."""
import datetime
import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
import time
from contextlib import closing
from pathlib import Path

from .dades import Error, obre_lectura
from .idiomes import marca, t

MAXIM_AUTOMATIQUES = 30
MINUTS_ENTRE_CANVIS = 10
DIES_SENSE_COPIA_FORA = 14  # a partir de quan es recorda de desar-ne una fora de l'ordinador
ESPERA = 10  # segons que s'espera si un altre programa té agafat el fitxer de dades
_OCUPAT = (5, 6)  # els codis de SQLite quan el fitxer està agafat
_CORRUPTE = (11, 26)  # i quan està malmès o no és cap base de dades

MOTIUS = marca({
    'manual': 'Feta a mà',
    'inici': 'En obrir el programa',
    'importar': 'Abans d\'importar un fitxer',
    'canviar': 'Abans de modificar o esborrar',
    'recuperar': 'Abans de recuperar una còpia',
    'generar': 'Abans de generar un horari',
})
_NOM = re.compile(r'^(\d{8}-\d{6}-\d{6})-(' + '|'.join(MOTIUS) + r')\.db$')
_FORMAT = '%Y%m%d-%H%M%S-%f'


def carpeta(cami):
    return cami.parent / 'copies' / cami.stem


def llista(cami):
    """Les còpies que hi ha, de la més nova a la més antiga."""
    copies = []
    for fitxer in sorted(carpeta(cami).glob('*.db'), reverse=True):
        trobat = _NOM.match(fitxer.name)
        if trobat:
            try:
                quan = datetime.datetime.strptime(trobat[1], _FORMAT)
            except ValueError:  # una data que no existeix: aquest fitxer no l'ha fet el programa
                continue
            copies.append({'nom': fitxer.name, 'data': quan.strftime('%d/%m/%Y %H:%M:%S'),
                           'motiu': trobat[2], 'explicacio': t(MOTIUS[trobat[2]])})
    return copies


def _connecta(fitxer, copia=False):
    """Obre un fitxer només per llegir-lo. Una còpia no es modifica mai, ni per acabar un canvi que hi quedés a mitges."""
    return obre_lectura(fitxer, ESPERA, acaba=not copia)


def _agafat(error):
    return (getattr(error, 'sqlite_errorcode', None) or 0) & 0xff in _OCUPAT


def _sencera(db):
    """Si la base de dades està bé per dins i és de l'Horaria."""
    return (db.execute('pragma integrity_check').fetchall() == [('ok',)]
            and db.execute("select 1 from sqlite_master where type='table' and name='bloc'").fetchone() is not None)


def es_corrupcio(error):
    """Si un error de SQLite vol dir que el fitxer està malmès, i no que ara no es pugui llegir."""
    return (getattr(error, 'sqlite_errorcode', None) or 0) & 0xff in _CORRUPTE


def _corrupta(cami, copia=False):
    """Si les dades d'un horari o d'una còpia estan espatllades de debò.

    Que ara no es puguin llegir (agafades, sense permís, disc que falla) no ho vol dir: llavors és un error de SQLite.
    """
    try:
        with closing(_connecta(cami, copia=copia)) as db:
            return not _sencera(db)
    except sqlite3.Error as e:
        if es_corrupcio(e):
            return True
        raise


def malmesa(copia, si_ocupada=True):
    """Si una còpia no serveix, perquè està espatllada o perquè no es pot llegir. Una que no serveix no s'esborra mai.

    D'una que té agafada un altre programa no se sap: es retorna `si_ocupada`.
    """
    try:
        return _corrupta(copia, copia=True)
    except sqlite3.Error as e:
        return si_ocupada if _agafat(e) else True


def _diari(fitxer):
    """El fitxer on SQLite apunta com desfer un canvi a mitges."""
    return fitxer.with_name(fitxer.name + '-journal')


def _bytes(fitxer):
    return [f.read_bytes() for f in (fitxer, _diari(fitxer)) if f.exists()]


def estat(cami):
    """La llista per a la pantalla: també diu quines còpies estan malmeses."""
    return [{**c, 'malmesa': malmesa(carpeta(cami) / c['nom'], si_ocupada=False)} for c in llista(cami)]


def _contingut(cami):
    with closing(sqlite3.connect(cami)) as db:
        return list(db.iterdump())


def _cal(cami, motiu):
    """Les còpies automàtiques només es fan si aporten alguna cosa respecte de l'última que serveix."""
    if motiu == 'manual':
        return True
    ultima = next((c for c in llista(cami) if not malmesa(carpeta(cami) / c['nom'])), None)
    if not ultima:
        return True
    if _contingut(cami) == _contingut(carpeta(cami) / ultima['nom']):
        return False
    if motiu == 'canviar' and ultima['motiu'] == 'canviar':
        # Si s'esborren moltes files seguides, n'hi ha prou amb la còpia d'abans de la primera.
        quan = datetime.datetime.strptime(_NOM.match(ultima['nom'])[1], _FORMAT)
        return datetime.datetime.now() - quan > datetime.timedelta(minutes=MINUTS_ENTRE_CANVIS)
    return True


def _aboca(origen, desti):
    """Copia una base de dades sobre una altra. Si alguna està agafada massa estona, `TimeoutError`."""
    termini = time.monotonic() + ESPERA

    def mira(estat, *_):  # sense això, `backup` esperaria per sempre un fitxer agafat
        if estat in _OCUPAT and time.monotonic() > termini:
            raise TimeoutError

    origen.backup(desti, progress=mira)


def _copia(cami, desti, tal_com_es):
    """Fa la còpia amb un altre nom i només li posa el definitiu quan està acabada."""
    a_mitges = desti.with_suffix('.part')
    try:
        if tal_com_es:
            if _diari(cami).exists():
                shutil.copyfile(_diari(cami), _diari(desti))
            shutil.copyfile(cami, a_mitges)
        else:
            with closing(sqlite3.connect(cami)) as origen, closing(sqlite3.connect(a_mitges)) as nova:
                _aboca(origen, nova)
        os.replace(a_mitges, desti)
    except BaseException:
        _diari(desti).unlink(missing_ok=True)
        raise
    finally:
        a_mitges.unlink(missing_ok=True)


def fes(cami, motiu):
    """Fa una còpia i retorna el seu nom, o None si no calia.

    Si les dades d'ara estan malmeses, també es guarden, tal com estan: potser se'n pot treure alguna cosa.
    """
    if not cami.exists():
        return None
    espatllades = _corrupta(cami)
    if espatllades:
        anteriors = llista(cami)
        if anteriors and _bytes(carpeta(cami) / anteriors[0]['nom']) == _bytes(cami):
            return None
    elif not _cal(cami, motiu):
        return None
    carpeta(cami).mkdir(parents=True, exist_ok=True)
    nom = f'{datetime.datetime.now().strftime(_FORMAT)}-{motiu}.db'
    _copia(cami, carpeta(cami) / nom, espatllades)
    _retira_les_velles(cami)
    return nom


def _retira_les_velles(cami):
    """Es conserven totes les fetes a mà i les últimes automàtiques. Les malmeses no compten ni s'esborren mai."""
    automatiques = [c for c in llista(cami) if c['motiu'] != 'manual']
    if len(automatiques) <= MAXIM_AUTOMATIQUES:
        return
    bones = [c for c in automatiques if not malmesa(carpeta(cami) / c['nom'])]
    for sobrant in bones[MAXIM_AUTOMATIQUES:]:
        (carpeta(cami) / sobrant['nom']).unlink()


def _escriu(memoria, cami):
    """Substitueix les dades d'un horari, d'un sol cop: si falla a mig fer, es queden com estaven."""
    try:
        try:
            with closing(sqlite3.connect(cami, timeout=0)) as desti:
                _aboca(memoria, desti)
        except sqlite3.Error as e:
            if not es_corrupcio(e):
                raise
            _substitueix(memoria, cami)
    except (sqlite3.Error, OSError) as e:  # TimeoutError és un OSError
        raise _no_s_ha_pogut() from e


def _substitueix(memoria, cami):
    """Posa un fitxer nou al lloc d'un de malmès: SQLite no pot escriure sobre un que no entén.

    El malmès ja és a les còpies, amb el seu diari. Aquí SQLite ja ha provat d'obrir-lo per escriure: si tenia un
    diari, l'ha processat; i ningú més no hi pot tenir res a mig desar, perquè tampoc no l'entendria.
    """
    if not os.access(cami, os.W_OK):  # canviar-lo per un altre se saltaria el permís
        raise PermissionError(cami)
    with tempfile.TemporaryDirectory(dir=cami.parent, prefix='recupera-') as temporal:
        nou = Path(temporal) / 'nou.db'
        with closing(sqlite3.connect(nou)) as desti:
            _aboca(memoria, desti)
        shutil.copymode(cami, nou)
        os.replace(nou, cami)


def _no_s_ha_pogut():
    return Error(t('No s\'ha pogut recuperar la còpia. Les dades no s\'han canviat. Torna-ho a provar.'))


def _identitat(cami):
    """L'institut i el curs de l'horari d'ara; res, si està massa malmès per llegir-ho."""
    try:
        with closing(_connecta(cami)) as db:
            return db.execute("select clau, valor from info where clau in ('institut', 'curs')").fetchall()
    except sqlite3.Error as e:
        if _agafat(e):
            raise _no_s_ha_pogut() from e
        return []


def recupera(cami, nom):
    """Torna les dades a com eren en una còpia. Abans desa com estan ara."""
    if nom not in (c['nom'] for c in llista(cami)):
        raise Error(t('Aquesta còpia no existeix.'))
    with closing(sqlite3.connect(':memory:')) as memoria:
        # Es prepara tot a la memòria i es comprova; el fitxer de l'horari només es toca al final.
        try:
            with closing(_connecta(carpeta(cami) / nom, copia=True)) as origen:
                _aboca(origen, memoria)
            sencera = _sencera(memoria)
        except TimeoutError as e:
            raise _no_s_ha_pogut() from e
        except sqlite3.Error as e:
            if _agafat(e):
                raise _no_s_ha_pogut() from e
            raise Error(t('Aquesta còpia està malmesa i no es pot recuperar.')) from e
        if not sencera:
            raise Error(t('Aquesta còpia està malmesa i no es pot recuperar.'))
        with memoria:
            # L'institut i el curs es mantenen: diuen quin horari és, i les còpies antigues potser no els tenen. La
            # resta d'`info` (els codis d'iEduca i les dates dels trimestres) és la de la còpia.
            memoria.execute('create table if not exists info(clau text primary key, valor text)')
            memoria.executemany('insert or replace into info values(?,?)', _identitat(cami))
        try:
            fes(cami, 'recuperar')
        except (sqlite3.Error, OSError) as e:  # sense la còpia de com està ara, no es toca res
            raise _no_s_ha_pogut() from e
        _escriu(memoria, cami)


# --- Les còpies que es desen fora de l'ordinador ----------------------------------------------

def _anotacio(cami):
    return carpeta(cami) / 'descarrega.json'


def _empremta(contingut):
    return hashlib.sha256(contingut).hexdigest()


def anota_descarrega(cami, contingut):
    """Apunta que s'han descarregat totes les dades, i com eren. Es crida quan ja s'han enviat. Si no es pot apuntar, la descàrrega no ha de fallar."""
    try:
        carpeta(cami).mkdir(parents=True, exist_ok=True)
        _anotacio(cami).write_text(json.dumps({'quan': datetime.date.today().isoformat(), 'empremta': _empremta(contingut)}),
                                   encoding='utf-8')
    except OSError:
        pass


def copia_fora(cami, db):
    """Si cal recordar que es desi una còpia fora de l'ordinador, i quants dies fa de l'última (None si no n'hi ha)."""
    try:
        anotat = json.loads(_anotacio(cami).read_text(encoding='utf-8'))
        dies, empremta = (datetime.date.today() - datetime.date.fromisoformat(anotat['quan'])).days, anotat['empremta']
    except (OSError, ValueError, KeyError, TypeError):  # mai, o no se sap: només si ja hi ha feina feta
        return {'cal': db.execute('select 1 from carrega').fetchone() is not None, 'dies': None}
    return {'cal': dies >= DIES_SENSE_COPIA_FORA and empremta != _empremta(db.serialize()), 'dies': dies}
