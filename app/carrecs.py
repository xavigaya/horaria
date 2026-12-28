"""Les hores de càrrec: tutoria, coordinacions, biblioteca, guàrdia TIC…

Cada fila és un càrrec d'un docent, amb les hores setmanals i d'on surten. El programa les posa en hores lliures de
l'horari generat (vegeu `sense_grup.collocacio`); després es poden moure a «Retoca», i queden a `carrec_fix`.
"""
from collections import Counter

from . import carrega, importa
from .dades import Error
from .idiomes import marca, t

PERMANENCIA = 6  # hores de permanència al centre d'una jornada completa
# D'on surten les hores d'un càrrec.
TIPUS = marca({'lectiva': 'Lectiva', 'permanencia': 'Permanència', 'apart': 'A part'})
PLANTILLA = [
    (marca('Docent'), 'P001', marca('El codi del docent.')),
    (marca('Càrrec'), marca('Tutoria'), marca('Tutoria, cap de departament, biblioteca, guàrdia TIC…')),
    (marca('Hores'), '1', marca('Hores setmanals.')),
    (marca('Compta com'), marca('Lectiva'), marca('Lectiva (resta de les 18 hores de classe), Permanència (dins les 6 hores de '
                              'permanència) o A part (no resta d\'enlloc, com les de direcció).')),
]
_TIPUS_ESCRIT = importa.accepta({etiqueta: clau for clau, etiqueta in TIPUS.items()})
TITOLS = [titol for titol, _, _ in PLANTILLA]
INSTRUCCIONS = marca([
    'Una fila per cada docent i càrrec.',
    'En importar, si un docent ja té aquell càrrec, se substitueix.',
])


def maxim_permanencia(previstes):
    """Les hores de permanència, proporcionals a la jornada (les hores lectives previstes)."""
    return round(PERMANENCIA * min(previstes, carrega.HORES_DOCENT) / carrega.HORES_DOCENT)


def tots(db):
    return [dict(zip(('id', 'codi', 'nom', 'hores', 'tipus'), f))
            for f in db.execute('select id, codi, nom, hores, tipus from carrec order by codi, nom')]


def hores(db, tipus):
    """Hores setmanals de càrrec de cada docent, d'un tipus."""
    total = Counter()
    for c in tots(db):
        if c['tipus'] == tipus:
            total[c['codi']] += c['hores']
    return total


def _revisa(x, codis):
    """La fila neta: (codi, nom, hores, tipus). `codis` és {codi en minúscules: codi}."""
    codi = carrega._text(x.get('codi'))
    if codi.casefold() not in codis:
        raise Error(t('El docent «{0}» no existeix.', codi) if codi else t('Tria el docent.'))
    nom = ' '.join(carrega._text(x.get('nom')).split())
    if not nom:
        raise Error(t('Posa el nom del càrrec.'))
    escrit = importa._capcalera(x.get('tipus'))
    tipus = escrit if escrit in TIPUS else _TIPUS_ESCRIT.get(escrit)
    if not tipus:
        raise Error(t('A «Compta com» hi ha d\'anar Lectiva, Permanència o A part.'))
    return codis[codi.casefold()], nom, carrega._enter(x.get('hores'), t('Hores'), 1, 30), tipus


def _codis(db):
    return {c.casefold(): c for c, in db.execute('select codi from professorat')}


def _del_mateix_nom(db, codi, nom):
    return [ident for ident, altre in db.execute('select id, nom from carrec where codi=?', (codi,))
            if altre.casefold() == nom.casefold()]


def _neteja_fixats(db):
    db.execute('delete from carrec_fix where not exists '
               '(select 1 from carrec c where c.codi=carrec_fix.codi and c.nom=carrec_fix.nom)')


def desa(db, x):
    """Crea un càrrec o, si porta `id`, el canvia."""
    fila = _revisa(x, _codis(db))
    ident = x.get('id')
    if any(altre != ident for altre in _del_mateix_nom(db, fila[0], fila[1])):
        raise Error(t('Aquest docent ja té el càrrec «{0}».', fila[1]))
    with db:
        if not ident:
            db.execute('insert into carrec(codi, nom, hores, tipus) values(?,?,?,?)', fila)
            return
        abans = db.execute('select codi, nom from carrec where id=?', (ident,)).fetchone()
        if not db.execute('update carrec set codi=?, nom=?, hores=?, tipus=? where id=?', (*fila, ident)).rowcount:
            raise Error(t('Aquest càrrec ja no existeix.'))
        if abans[0] == fila[0]:  # amb un altre nom, les hores mogudes a mà es queden on eren
            db.execute('update carrec_fix set nom=? where codi=? and nom=?', (fila[1], *abans))
        _neteja_fixats(db)


def esborra(db, ident):
    with db:
        db.execute('delete from carrec where id=?', (ident,))
        _neteja_fixats(db)


def importa_excel(db, contingut):
    return importa_files(db, importa.llegeix(contingut))


def importa_files(db, files):
    """Importa càrrecs d'una taula. O hi entra tot, o no es canvia res."""
    columnes = {'codi': ('docent', 'professor', 'codi docent', 'codi professor', 'codi'),
                'nom': ('carrec',), 'hores': ('hores',), 'tipus': ('compta com', 'tipus')}
    for inici, fila in enumerate(files[:10]):
        capcalera = importa.capcalera_de(fila)
        posicions = {camp: capcalera.index(nom) for camp, noms in columnes.items()
                     for nom in reversed(noms) if nom in capcalera}
        if len(posicions) == len(columnes):
            break
    else:
        raise Error(t('No trobo les columnes «Docent», «Càrrec», «Hores» i «Compta com».'))

    codis = _codis(db)
    bones, errors, vistes = [], [], {}
    for numero, fila in enumerate(files[inici + 1:], inici + 2):
        x = {camp: importa._cella(fila[i]) if i < len(fila) else '' for camp, i in posicions.items()}
        if not x['codi'] and not x['nom']:
            continue
        try:
            bona = _revisa(x, codis)
        except Error as e:
            errors.append(t('Fila {0}: {1}', numero, e))
            continue
        clau = (bona[0], bona[1].casefold())
        if clau in vistes:
            errors.append(t('Fila {0}: repeteix la fila {1}.', numero, vistes[clau]))
        vistes[clau] = numero
        bones.append(bona)
    if errors:
        mes = t('\n… i {0} errors més.', len(errors) - 8) if len(errors) > 8 else ''
        raise Error(t('No s\'ha importat res. Corregeix el fitxer:\n') + '\n'.join(errors[:8]) + mes)

    substituits = 0
    with db:
        for bona in bones:
            for ident in _del_mateix_nom(db, bona[0], bona[1]):
                substituits += db.execute('delete from carrec where id=?', (ident,)).rowcount
            db.execute('insert into carrec(codi, nom, hores, tipus) values(?,?,?,?)', bona)
        _neteja_fixats(db)
    return {'importades': len(bones), 'substituides': substituits}


def plantilla():
    return importa.plantilla_amb_exemple(marca('Càrrecs'), PLANTILLA, INSTRUCCIONS)
