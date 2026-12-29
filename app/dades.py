"""La base de dades: un sol fitxer SQLite amb les dades bàsiques de l'horari."""
import json
import re
import sqlite3
from contextlib import closing

from .idiomes import marca, t

# Els camps de cada llista. El primer és sempre el codi, que no es pot repetir.
CAMPS = {
    'professorat': ('codi', 'nom', 'departament'),
    'grups': ('codi', 'nom', 'bloc'),
    'materies': ('codi', 'nom', 'departament', 'hores_dia', 'bloc'),
    'aules': ('codi', 'nom'),
}
# Com es diuen els camps a la pantalla i a l'Excel.
TITOLS = marca({'codi': 'Codi', 'nom': 'Nom', 'departament': 'Departament', 'bloc': 'Bloc',
                'hores_dia': 'Hores al dia'})
HORES_DIA = ('', '1', '2', '3')  # quantes hores seguides d'una matèria; buit: el que toqui al bloc
AMB_BLOC = tuple(t for t, camps in CAMPS.items() if 'bloc' in camps)

# Taules de la càrrega lectiva. `profs` pot tenir més d'un codi, separats per comes.
TAULES_CARREGA = (
    'carrega(id integer primary key, grup text, materia text, profs text, hores integer, '
    'repartiment text, alhora text)',
    'prof_hores(codi text primary key, hores integer)',
    'grup_config(codi text primary key, hores integer, torn text)',
    # L'horari generat: una fila per cada hora de classe de cada assignació.
    'sessio(bloc text, dia integer, franja integer, grup text, materia text, profs text, aula text)',
    'generat(bloc text primary key, quan text, sense_forats integer, empremta text)',
    'retoc(id integer primary key, bloc text, canvis text)',  # els moviments fets a mà, per desfer-los
    'anterior(id integer primary key, contingut text)',  # l'horari d'abans de l'última generació (vegeu `anterior`)
    'proposta(id text primary key, bloc text, contingut text, abans integer, empremta text)',  # per triar (vegeu `propostes`)
    'regla(clau text primary key, valor integer)',  # les regles del centre
    'reunio(departament text primary key, dia integer, franja integer)',  # les de departament
    # Les altres reunions fixes (claustre, equip directiu…): per a tothom, o per als codis de `docents`.
    'reunio_fixa(id integer primary key, nom text, dia integer, franja integer, durada integer, tots integer, '
    'docents text)',
    'materia_vetada(materia text, dia integer, franja integer)',  # hores on una matèria no es pot fer
    'carrec(id integer primary key, codi text, nom text, hores integer, tipus text)',  # tutoria, coordinacions…
    # Les hores de càrrec posades a mà a «Retoca». `bloc`: des de quin es van moure (tornar-lo a generar les esborra).
    'carrec_fix(id integer primary key, codi text, nom text, dia integer, franja integer, bloc text)',
    'desiderata(codi text primary key, hores text, lliure_dia integer, lliure_part text, sense_primera text, '
    'sense_ultima text, obliga_hores integer, obliga_lliure integer, obliga_vores integer)',
)
# Columnes afegides després de la primera versió: s'afegeixen als fitxers que ja existien.
COLUMNES_NOVES = (
    ('carrega', 'aula', "text not null default ''"), ('grup_config', 'aula', "text not null default ''"),
    # Les hores de cada grup: franja on pot començar i acabar, i si comença cada dia a la primera.
    ('grup_config', 'desde', 'integer'), ('grup_config', 'fins', 'integer'), ('grup_config', 'a_primera', 'integer'),
    ('professorat', 'nom', "text not null default ''"),
    ('carrega', 'trimestre', 'integer not null default 0'),  # 0: tot el curs
    ('sessio', 'trimestre', 'integer not null default 0'),
    ('sessio', 'fixada', 'integer not null default 0'),  # en tornar a generar, es queda on és
    ('generat', 'retocat', 'integer not null default 0'),
    ('materies', 'hores_dia', "text not null default ''"),
    # Els grups d'on surten els alumnes d'un desdoblament (codis separats per comes).
    ('grup_config', 'origens', "text not null default ''"),
)

# Les franges de partida: número (el d'iEduca), inici, final i tipus. Es poden canviar des del programa.
FRANGES_INICIALS = (
    (1, '08:40', '09:35', 'classe'), (2, '09:35', '10:30', 'classe'), (17, '10:30', '10:50', 'esbarjo'),
    (3, '10:50', '11:45', 'classe'), (4, '11:45', '12:40', 'classe'), (18, '12:40', '12:50', 'esbarjo'),
    (5, '12:50', '13:50', 'classe'), (6, '13:50', '14:50', 'classe'), (19, '14:50', '15:05', 'esbarjo'),
    (7, '15:05', '16:00', 'classe'), (8, '16:00', '16:55', 'classe'), (9, '16:55', '17:50', 'classe'),
    (20, '17:50', '18:15', 'esbarjo'), (10, '18:15', '19:10', 'classe'), (11, '19:10', '20:05', 'classe'),
    (12, '20:05', '21:00', 'classe'),
)


class Error(Exception):
    """Error que s'ensenya tal qual a la persona. El `detall`, si n'hi ha, només va al registre."""

    def __init__(self, missatge, detall=''):
        super().__init__(missatge)
        self.detall = detall


def obre(cami):
    cami.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(cami)
    with db:
        db.execute('create table if not exists bloc(nom text primary key)')
        for taula, camps in CAMPS.items():
            columnes = ', '.join(f'{c} text' for c in camps[1:])
            db.execute(f'create table if not exists {taula}(codi text primary key, {columnes})')
        db.execute('create table if not exists info(clau text primary key, valor text)')  # institut i curs
        for definicio in TAULES_CARREGA:
            db.execute(f'create table if not exists {definicio}')
        for taula, columna, definicio in COLUMNES_NOVES:
            if columna not in [c[1] for c in db.execute(f'pragma table_info({taula})')]:
                db.execute(f'alter table {taula} add column {columna} {definicio}')
        # Les franges s'omplen només en crear la taula: si després se n'esborren, no tornen.
        if not db.execute("select 1 from sqlite_master where name='franja'").fetchone():
            db.execute('create table franja(num integer primary key, inici text, final text, tipus text)')
            db.executemany('insert into franja values(?,?,?,?)', FRANGES_INICIALS)
        _protegeix_codis(db)
    return db


def obre_lectura(cami, espera=5, acaba=True):
    """Obre un fitxer de dades només per mirar-lo: no el canvia ni hi crea taules.

    Si l'ordinador es va apagar mentre es desava, al costat hi ha un diari (`-journal`) amb el que cal per desfer el
    canvi a mitges. SQLite ho fa sol en obrir el fitxer, però no si només es pot llegir. Sense `acaba`, no es fa.
    """
    if acaba and cami.with_name(cami.name + '-journal').exists():
        try:
            with closing(sqlite3.connect(cami, timeout=espera)) as db:
                db.execute('select 1 from sqlite_master').fetchone()
        except sqlite3.Error:
            pass  # si de debò no es pot llegir, ja ho dirà qui el vulgui mirar
    return sqlite3.connect(cami.resolve().as_uri() + '?mode=ro', uri=True, timeout=espera)


def _net(valor):
    return str(valor if valor is not None else '').strip()


def blocs(db):
    return [nom for nom, in db.execute('select nom from bloc order by rowid')]


def es_eso(bloc):
    """Si el bloc és d'ESO o Batxillerat, segons el nom. La resta són cicles.

    D'això depenen els valors de partida (torn, hores al dia, guàrdies, esbarjo) i si hi ha matèries trimestrals.
    """
    return bool(re.search(r'\b(eso|batx\w*)\b', bloc or '', re.IGNORECASE))


class Codis:
    """Els codis d'una llista, per trobar el que algú ha escrit. «P1» i «p1» són el mateix codi.

    Les bases de dades antigues poden tenir tots dos. Llavors val el que està escrit exactament igual i, si no n'hi ha
    cap, no s'endevina: és un error.
    """

    def __init__(self, codis):
        self._formes = {}  # en minúscules → els codis que s'escriuen així
        for codi in codis:
            self._formes.setdefault(codi.casefold(), []).append(codi)

    def troba(self, escrit):
        """El codi tal com està desat, o None si no hi és."""
        formes = self._formes.get(escrit.casefold(), [])
        if escrit in formes or not formes:
            return escrit if formes else None
        if len(formes) > 1:
            raise Error(t('«{0}» pot ser {1}: només es diferencien per les majúscules. Escriu-lo exactament igual.',
                          escrit, t(' o ').join(f'«{c}»' for c in formes)))
        return formes[0]

    def ambigus(self):
        return [formes for _, formes in sorted(self._formes.items()) if len(formes) > 1]


def codis(db, taula):
    return Codis(c for c, in db.execute(f'select codi from {taula} order by codi'))


def _protegeix_codis(db):
    """Fa que la base de dades mateixa rebutgi un «p1» si ja hi ha «P1», vingui d'on vingui.

    Una llista que ja té conflictes es deixa com està: es protegeix el primer cop que s'obri sense cap. SQLite només
    entén les majúscules sense accents; de la resta («Ç1» i «ç1») se n'ocupa `Codis`. És un disparador i no un índex
    únic perquè les versions anteriors desen amb `insert or replace`, que amb un índex esborraria l'altre codi.
    """
    fets = {n for n, in db.execute("select name from sqlite_master where type='trigger'")}
    for taula in CAMPS:
        if f'codi_unic_{taula}' not in fets and not codis(db, taula).ambigus():
            db.execute(f'create trigger if not exists codi_unic_{taula} before insert on {taula} '
                       f'when exists(select 1 from {taula} where codi=new.codi collate nocase and codi<>new.codi) '
                       "begin select raise(abort, 'Aquest codi ja hi és amb altres majúscules'); end")


def _oblida(db, taula, codi):
    """Treu les restriccions que parlen d'un codi que ja no hi és.

    Es crida en esborrar-lo i també en crear-lo: les versions antigues del programa en deixaven restes, i un codi
    reutilitzat les heretava. Qui la crida confirma els canvis (`with db`).
    """
    if taula == 'bloc':
        db.execute('delete from regla where clau in (?,?)', (f'esbarjo:{codi}', f'guardia:{codi}'))
    elif taula == 'materies':
        db.execute('delete from materia_vetada where materia=?', (codi,))
    elif taula == 'professorat':
        for ident, docents in db.execute('select id, docents from reunio_fixa').fetchall():
            hi_van = (docents or '').split(', ')
            if codi in hi_van:  # la reunió es conserva, encara que es quedi sense ningú
                db.execute('update reunio_fixa set docents=? where id=?',
                           (', '.join(d for d in hi_van if d != codi), ident))


def afegeix_bloc(db, nom):
    nom = _net(nom)
    if not nom:
        raise Error(t('Escriu el nom del bloc.'))
    if nom.casefold() in (b.casefold() for b in blocs(db)):
        raise Error(t('El bloc «{0}» ja existeix.', nom))
    with db:
        crea_bloc(db, nom)


def crea_bloc(db, nom):
    """L'afegeix sense comprovar res. Qui la crida confirma els canvis (`with db`)."""
    _oblida(db, 'bloc', nom)
    db.execute('insert into bloc values(?)', (nom,))


def esborra_bloc(db, nom):
    for taula in AMB_BLOC:
        if db.execute(f'select 1 from {taula} where bloc=?', (nom,)).fetchone():
            raise Error(t('El bloc «{0}» té grups o matèries. Esborra\'ls abans.', nom))
    with db:
        db.execute('delete from bloc where nom=?', (nom,))
        db.execute('delete from sessio where bloc=?', (nom,))
        db.execute('delete from generat where bloc=?', (nom,))
        db.execute('delete from retoc where bloc=?', (nom,))
        db.execute('delete from carrec_fix where bloc=?', (nom,))
        db.execute('delete from anterior')  # potser era d'aquest bloc: ja no s'hi pot tornar
        for ident, contingut in db.execute('select id, contingut from proposta').fetchall():
            if nom in [g[0] for g in json.loads(contingut)['generat']]:
                db.execute('delete from proposta where id=?', (ident,))
        _oblida(db, 'bloc', nom)


def desa(db, taula, fila, mode='fusiona'):
    """Crea o actualitza una fila. Retorna 'nova' o 'actualitzada'.

    Modes: 'fusiona' (importació: un camp buit no esborra el que hi havia),
    'nova' (el codi no pot existir) i 'edita' (es desa tal com arriba).
    Qui la crida confirma els canvis (`with db`).
    """
    camps = CAMPS[taula]
    valors = {c: _net(fila.get(c)) for c in camps}
    if not valors['codi']:
        raise Error(t('Falta el codi.'))
    if mode != 'edita':  # en editar, el codi és el d'una fila que ja hi és
        valors['codi'] = codis(db, taula).troba(valors['codi']) or valors['codi']
    actual = db.execute(f'select {",".join(camps)} from {taula} where codi=?', (valors['codi'],)).fetchone()
    if actual and mode == 'nova':
        on = t(' al bloc «{0}»', actual[camps.index("bloc")]) if 'bloc' in camps else ''
        raise Error(t('El codi «{0}» ja existeix{1}.', valors["codi"], on))
    if not actual and mode == 'edita':
        raise Error(t('El codi «{0}» ja no existeix.', valors["codi"]))
    if actual and mode == 'fusiona':
        valors = {c: valors[c] or actual[i] or '' for i, c in enumerate(camps)}
    if 'bloc' in camps and valors['bloc'] not in blocs(db):
        raise Error(t('Tria un bloc que existeixi.') if blocs(db) else
                    t('Encara no hi ha cap bloc. Crea\'l amb «Nou bloc», a «Dades».'))
    if taula == 'grups' and actual and actual[camps.index('bloc')] != valors['bloc']:
        for fill, origens in desdoblaments(db).items():
            if valors['codi'] == fill or valors['codi'] in origens:
                raise Error(t('«{0}» no pot canviar de bloc: hi ha un desdoblament (es treu a '
                              '«Càrrega», «Hores per grup»).', valors["codi"]))
    if valors.get('hores_dia', '').casefold() == 'per defecte':
        valors['hores_dia'] = ''
    if valors.get('hores_dia', '') not in HORES_DIA:
        raise Error(t('«{0}»: les hores al dia han de ser 1, 2 o 3 (o buit, per defecte).', valors["codi"]))
    if not actual:
        _oblida(db, taula, valors['codi'])
    marques = ','.join('?' * len(camps))
    db.execute(f'insert or replace into {taula}({",".join(camps)}) values({marques})', [valors[c] for c in camps])
    return 'actualitzada' if actual else 'nova'


def desdoblaments(db):
    """{desdoblament: [grups d'on surten els seus alumnes]}."""
    return {codi: origens.split(', ') for codi, origens in
            db.execute("select codi, origens from grup_config where origens<>'' order by codi")}


def _te_carrega(db, taula, codi):
    if taula == 'grups':
        return db.execute('select 1 from carrega where grup=?', (codi,)).fetchone()
    if taula == 'materies':
        return db.execute('select 1 from carrega where materia=?', (codi,)).fetchone()
    if taula == 'professorat':
        return any(codi in profs.split(', ') for profs, in db.execute('select profs from carrega'))
    if taula == 'aules':
        return db.execute('select 1 from carrega where aula=? union all select 1 from grup_config where aula=?',
                          (codi, codi)).fetchone()
    return False


def esborra(db, taula, codi):
    if _te_carrega(db, taula, codi):
        raise Error(t('«{0}» es fa servir a la càrrega. Treu-ho abans d\'allà.', codi))
    with db:
        db.execute(f'delete from {taula} where codi=?', (codi,))
        _oblida(db, taula, codi)
        if taula == 'professorat':
            db.execute('delete from prof_hores where codi=?', (codi,))
            db.execute('delete from desiderata where codi=?', (codi,))
            db.execute('delete from carrec where codi=?', (codi,))
            db.execute('delete from carrec_fix where codi=?', (codi,))
        elif taula == 'grups':
            db.execute('delete from grup_config where codi=?', (codi,))
            for fill, origens in desdoblaments(db).items():
                if codi in origens:
                    db.execute('update grup_config set origens=? where codi=?',
                               (', '.join(o for o in origens if o != codi), fill))


def _separa(text):
    return [c.strip() for c in (text or '').split(',')]


def falten(db):
    """Els codis que ja no existeixen però encara surten en algun lloc. Només ho diu: no canvia res.

    No mira l'horari generat, que és històric i ja es marca com a canviat, ni les franges esborrades, que tornen
    si es recrea el número.
    """
    llocs = (  # llista, on surt, consulta. `profs`, `docents` i `origens` tenen més d'un codi, separats per comes
        ('bloc', marca('Grups'), 'select bloc from grups'), ('bloc', marca('Matèries'), 'select bloc from materies'),
        ('professorat', marca('Assignacions'), 'select profs from carrega'),
        ('professorat', marca('Hores per docent'), 'select codi from prof_hores'),
        ('professorat', marca('Càrrecs'), 'select codi from carrec union select codi from carrec_fix'),
        ('professorat', marca('Desiderates'), 'select codi from desiderata'),
        ('professorat', marca('Reunions'), 'select docents from reunio_fixa where not tots'),
        ('grups', marca('Assignacions'), 'select grup from carrega'),
        ('grups', marca('Hores per grup'), 'select codi from grup_config'),
        ('grups', marca('Hores per grup'), 'select origens from grup_config'),
        ('materies', marca('Assignacions'), 'select materia from carrega'),
        ('materies', marca('Matèries a certes hores'), 'select materia from materia_vetada'),
        ('aules', marca('Assignacions'), 'select aula from carrega'),
        ('aules', marca('Hores per grup'), 'select aula from grup_config'),
    )
    existeixen = {taula: {c for c, in db.execute(f'select codi from {taula}')} for taula in CAMPS}
    existeixen['bloc'] = set(blocs(db))
    trobats = {}
    for taula, on, consulta in llocs:
        diversos = consulta.split()[1] in ('profs', 'docents', 'origens')
        escrits = {c for f, in db.execute(consulta) for c in (_separa(f) if diversos else [f or ''])}
        for codi in sorted(escrits - existeixen[taula] - {''}):
            surt = trobats.setdefault(taula, {}).setdefault(codi, [])
            if t(on) not in surt:
                surt.append(t(on))
    return [{'taula': taula, 'codi': codi, 'on': on}
            for taula, codis_ in trobats.items() for codi, on in sorted(codis_.items())]


def tot(db):
    llistes = {
        taula: [dict(zip(camps, f)) for f in db.execute(f'select {",".join(camps)} from {taula} order by codi')]
        for taula, camps in CAMPS.items()
    }
    ambigus = [{'taula': taula, 'codis': formes} for taula in CAMPS for formes in codis(db, taula).ambigus()]
    return {'blocs': blocs(db), 'blocs_eso': [b for b in blocs(db) if es_eso(b)], 'ambigus': ambigus,
            'falten': falten(db), **llistes}
