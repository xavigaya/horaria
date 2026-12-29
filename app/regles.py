"""Les regles del centre que condicionen l'horari, i com s'anomena el professorat."""
from . import carrega, dades
from .dades import Error
from .idiomes import t

DIES = ('Dilluns', 'Dimarts', 'Dimecres', 'Dijous', 'Divendres')
# Cada regla: (mínim, màxim) del valor. Sense valor, la regla no s'aplica.
REGLES = {
    'forats': (0, 20),  # hores lliures entre classes d'un docent, com a màxim per setmana
    'minim': (2, 6),  # hores de classe d'un docent el dia que en té
}


def regles(db):
    desades = dict(db.execute('select clau, valor from regla'))
    return {clau: desades.get(clau) for clau in REGLES}


def desa_regles(db, x):
    with db:
        for clau, (menys, mes) in REGLES.items():
            valor = str(x.get(clau) if x.get(clau) is not None else '').strip()
            if valor and not (valor.isdigit() and menys <= int(valor) <= mes):
                raise Error(t('La regla ha de ser un número del {0} al {1}.', menys, mes))
            db.execute('insert or replace into regla values(?,?)', (clau, int(valor) if valor else None))


def travessa_esbarjo(db, bloc):
    """Si les sessions de més d'una hora del bloc poden tenir l'esbarjo al mig. De sèrie, només als cicles."""
    fila = db.execute('select valor from regla where clau=?', (f'esbarjo:{bloc}',)).fetchone()
    return not dades.es_eso(bloc) if not fila or fila[0] is None else bool(fila[0])


def desa_esbarjo(db, x):
    bloc = x.get('bloc')
    if bloc not in dades.blocs(db):
        raise Error(t('Aquest bloc no existeix.'))
    with db:
        db.execute('insert or replace into regla values(?,?)', (f'esbarjo:{bloc}', int(bool(x.get('travessa')))))


def tires(franges, durada, travessa):
    """Les tires de franges de classe que pot ocupar una sessió.

    Han de ser seguides; si es permet travessar l'esbarjo, n'hi ha prou que no passin del matí a la tarda.
    """
    classes = [i for i, f in enumerate(franges) if f['tipus'] == 'classe']
    tarda = lambda i: franges[i]['inici'] >= carrega.INICI_TARDA
    segueix = lambda a, b: b == a + 1 or (travessa and tarda(a) == tarda(b))
    tires = [classes[k:k + durada] for k in range(len(classes) - durada + 1)]
    return [t for t in tires if all(segueix(a, b) for a, b in zip(t, t[1:]))]


def vetades(db):
    """Per a cada matèria amb hores limitades, {(dia, número de franja)} on no es pot fer."""
    classes = {f['num'] for f in carrega.franges(db) if f['tipus'] == 'classe'}
    hores = {}
    for materia, dia, franja in db.execute('select materia, dia, franja from materia_vetada'):
        if franja in classes:  # una franja esborrada ja no compta
            hores.setdefault(materia, set()).add((dia, franja))
    return hores


def desa_vetades(db, x):
    """Substitueix les hores on una matèria no es pot fer. `vetades` és una llista de [dia, franja]."""
    materia = str(x.get('materia') or '')
    if not db.execute('select 1 from materies where codi=?', (materia,)).fetchone():
        raise Error(t('No existeix la matèria «{0}».', materia))
    classes = {f['num'] for f in carrega.franges(db) if f['tipus'] == 'classe'}
    noves = x.get('vetades')
    if not isinstance(noves, list) or not all(
            isinstance(h, list) and len(h) == 2 and h[0] in range(len(DIES)) and h[1] in classes for h in noves):
        raise Error(t('Aquestes hores no són vàlides.'))
    with db:
        db.execute('delete from materia_vetada where materia=?', (materia,))
        db.executemany('insert into materia_vetada values(?,?,?)', [(materia, dia, franja) for dia, franja in noves])


def noms_docents(db):
    """{codi: nom} del professorat que en té."""
    return {codi: nom for codi, nom in db.execute('select codi, nom from professorat') if nom}


def qui(codi, noms):
    return f'{codi} ({noms[codi]})' if codi in noms else codi


def noms_de(codis, noms):
    """Els noms d'una llista de codis com «P001, P002»."""
    return ', '.join(noms[c] for c in codis.split(', ') if c in noms)
