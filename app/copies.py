"""Còpies de seguretat del fitxer de dades. Es desen a la carpeta «copies», al costat del fitxer."""
import datetime
import re
import sqlite3
from contextlib import closing

from .dades import Error
from .idiomes import marca, t

MAXIM_AUTOMATIQUES = 30
MINUTS_ENTRE_CANVIS = 10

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
            quan = datetime.datetime.strptime(trobat[1], _FORMAT)
            copies.append({'nom': fitxer.name, 'data': quan.strftime('%d/%m/%Y %H:%M:%S'),
                           'motiu': trobat[2], 'explicacio': t(MOTIUS[trobat[2]])})
    return copies


def _contingut(cami):
    with closing(sqlite3.connect(cami)) as db:
        return list(db.iterdump())


def _cal(cami, motiu):
    """Les còpies automàtiques només es fan si aporten alguna cosa."""
    anteriors = llista(cami)
    if motiu == 'manual' or not anteriors:
        return True
    ultima = anteriors[0]
    if _contingut(cami) == _contingut(carpeta(cami) / ultima['nom']):
        return False
    if motiu == 'canviar' and ultima['motiu'] == 'canviar':
        # Si s'esborren moltes files seguides, n'hi ha prou amb la còpia d'abans de la primera.
        quan = datetime.datetime.strptime(_NOM.match(ultima['nom'])[1], _FORMAT)
        return datetime.datetime.now() - quan > datetime.timedelta(minutes=MINUTS_ENTRE_CANVIS)
    return True


def fes(cami, motiu):
    """Fa una còpia i retorna el seu nom, o None si no calia."""
    if not cami.exists() or not _cal(cami, motiu):
        return None
    carpeta(cami).mkdir(parents=True, exist_ok=True)
    nom = f'{datetime.datetime.now().strftime(_FORMAT)}-{motiu}.db'
    with closing(sqlite3.connect(cami)) as origen, closing(sqlite3.connect(carpeta(cami) / nom)) as desti:
        origen.backup(desti)
    # Es conserven totes les fetes a mà i les últimes automàtiques.
    automatiques = [c for c in llista(cami) if c['motiu'] != 'manual']
    for sobrant in automatiques[MAXIM_AUTOMATIQUES:]:
        (carpeta(cami) / sobrant['nom']).unlink()
    return nom


def recupera(cami, nom):
    """Torna les dades a com eren en una còpia. Abans desa com estan ara."""
    if nom not in (c['nom'] for c in llista(cami)):
        raise Error(t('Aquesta còpia no existeix.'))
    with closing(sqlite3.connect(':memory:')) as memoria:
        # Es llegeix abans de fer la còpia nova, que podria retirar la més antiga.
        try:
            with closing(sqlite3.connect(carpeta(cami) / nom)) as origen:
                origen.backup(memoria)
            memoria.execute('select 1 from bloc').fetchall()
        except sqlite3.Error as e:
            raise Error(t('Aquesta còpia està malmesa i no es pot recuperar.')) from e
        fes(cami, 'recuperar')
        with closing(sqlite3.connect(cami)) as desti:
            # L'institut i el curs es mantenen: les còpies antigues potser no els tenen.
            desti.execute('create table if not exists info(clau text primary key, valor text)')
            info = desti.execute('select clau, valor from info').fetchall()
            memoria.backup(desti)
            with desti:
                desti.execute('create table if not exists info(clau text primary key, valor text)')
                desti.executemany('insert or replace into info values(?,?)', info)
