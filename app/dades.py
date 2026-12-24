"""La base de dades: un sol fitxer SQLite amb les dades bàsiques de l'horari."""
import sqlite3

BLOC_INICIAL = 'ESO i Batxillerat'

# Els camps de cada llista. El primer és sempre el codi, que no es pot repetir.
CAMPS = {
    'professorat': ('codi', 'departament'),
    'grups': ('codi', 'nom', 'bloc'),
    'materies': ('codi', 'nom', 'departament', 'bloc'),
    'aules': ('codi', 'nom'),
}
AMB_BLOC = tuple(t for t, camps in CAMPS.items() if 'bloc' in camps)


class Error(Exception):
    """Error que s'ensenya tal qual a la persona."""


def obre(cami):
    nova = not cami.exists()
    cami.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(cami)
    with db:
        db.execute('create table if not exists bloc(nom text primary key)')
        for taula, camps in CAMPS.items():
            columnes = ', '.join(f'{c} text' for c in camps[1:])
            db.execute(f'create table if not exists {taula}(codi text primary key, {columnes})')
        if nova:
            db.execute('insert into bloc values(?)', (BLOC_INICIAL,))
    return db


def _net(valor):
    return str(valor if valor is not None else '').strip()


def blocs(db):
    return [nom for nom, in db.execute('select nom from bloc order by rowid')]


def afegeix_bloc(db, nom):
    nom = _net(nom)
    if not nom:
        raise Error('Escriu el nom del bloc.')
    if nom.casefold() in (b.casefold() for b in blocs(db)):
        raise Error(f'El bloc «{nom}» ja existeix.')
    with db:
        db.execute('insert into bloc values(?)', (nom,))


def esborra_bloc(db, nom):
    for taula in AMB_BLOC:
        if db.execute(f'select 1 from {taula} where bloc=?', (nom,)).fetchone():
            raise Error(f'El bloc «{nom}» té grups o matèries. Esborra\'ls abans.')
    with db:
        db.execute('delete from bloc where nom=?', (nom,))


def desa(db, taula, fila, mode='fusiona'):
    """Crea o actualitza una fila. Retorna 'nova' o 'actualitzada'.

    Modes: 'fusiona' (importació: un camp buit no esborra el que hi havia),
    'nova' (el codi no pot existir) i 'edita' (es desa tal com arriba).
    Qui la crida confirma els canvis (`with db`).
    """
    camps = CAMPS[taula]
    valors = {c: _net(fila.get(c)) for c in camps}
    if not valors['codi']:
        raise Error('Falta el codi.')
    actual = db.execute(f'select {",".join(camps)} from {taula} where codi=?', (valors['codi'],)).fetchone()
    if actual and mode == 'nova':
        on = f' al bloc «{actual[camps.index("bloc")]}»' if 'bloc' in camps else ''
        raise Error(f'El codi «{valors["codi"]}» ja existeix{on}.')
    if not actual and mode == 'edita':
        raise Error(f'El codi «{valors["codi"]}» ja no existeix.')
    if actual and mode == 'fusiona':
        valors = {c: valors[c] or actual[i] or '' for i, c in enumerate(camps)}
    if 'bloc' in camps and valors['bloc'] not in blocs(db):
        raise Error('Tria un bloc que existeixi.')
    marques = ','.join('?' * len(camps))
    db.execute(f'insert or replace into {taula}({",".join(camps)}) values({marques})', [valors[c] for c in camps])
    return 'actualitzada' if actual else 'nova'


def esborra(db, taula, codi):
    with db:
        db.execute(f'delete from {taula} where codi=?', (codi,))


def tot(db):
    llistes = {
        taula: [dict(zip(camps, f)) for f in db.execute(f'select {",".join(camps)} from {taula} order by codi')]
        for taula, camps in CAMPS.items()
    }
    return {'blocs': blocs(db), **llistes}
