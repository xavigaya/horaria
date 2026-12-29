"""El fitxer d'horaris per a iEduca: una fila per cada classe, guàrdia, reunió o càrrec d'un docent i hora.

L'«Hora» d'iEduca és el número de la franja. Les guàrdies, les reunions i els càrrecs van sense grup, amb el
codi que la direcció diu a la pantalla «Exporta»; sense codi, no hi surten.
"""
import datetime

import openpyxl

from . import carrega, sense_grup, vistes
from .dades import Error
from .idiomes import marca, t
from .importa import desa_llibre, escriu_full

TITOLS = ['Dia', 'Hora', 'Codi Mat', 'Codi aula', 'Grup', 'Codi Prof', 'Data Inici', 'Data Fi']
TRIMESTRES = (1, 2, 3)
GUARDIA, DEPARTAMENT = marca(('Guàrdia', 'Reunió de departament'))
# Els codis de partida: els que fa servir iEduca. Els càrrecs comparteixen «CAR».
CODIS = {GUARDIA: 'GUA', DEPARTAMENT: 'RD'}


def _ajustos(db):
    return {c[len('ieduca:'):]: v for c, v in db.execute("select clau, valor from info where clau like 'ieduca:%'")}


def _sense_grup(db):
    """Les hores sense grup de l'horari generat: (dia, franja, docent, què és, classe de cosa)."""
    guardies = sense_grup.reparteix(db)[0]
    files = [(dia, franja, p, GUARDIA, 'guàrdia') for _, dia, franja, p in guardies]
    for p, hores in sense_grup.dels_docents(db).items():
        for (dia, franja), reunions in hores.items():
            files += [(dia, franja, p, titol, 'reunió') for titol, _ in reunions]
    files += [(dia, franja, p, nom, 'càrrec') for dia, franja, p, nom in sense_grup.collocacio(db, guardies)[0]]
    return files


def _codi(que, classe, ajustos):
    return ajustos.get(f'codi:{que}', CODIS.get(que, 'CAR' if classe == 'càrrec' else ''))


def _data(text):
    return datetime.date.fromisoformat(text).strftime('%d/%m/%y')


def _files(db, sense_grup_):
    """Les files del fitxer, ordenades: (dia, hora, matèria, aula, grup, docent, trimestre)."""
    ajustos = _ajustos(db)
    files = set()
    for dia, franja, materia, aula, grup, profs, trimestre in db.execute(
            'select dia, franja, materia, aula, grup, profs, trimestre from sessio'):
        for p in carrega._separa(profs) or ['']:
            files.add((dia + 1, franja, materia, aula, grup, p, trimestre))
    for dia, franja, p, que, classe in sense_grup_:
        codi = _codi(que, classe, ajustos)
        if codi:
            files.add((dia + 1, franja, codi, '', '', p, 0))
    return sorted(files, key=lambda f: (f[0], f[1], f[5], f[4], f[2], f[3], f[6]))


def excel(db):
    if not db.execute('select 1 from sessio').fetchone():
        raise Error(t('Encara no hi ha cap horari generat.'))
    ajustos = _ajustos(db)
    files = []
    for dia, franja, materia, aula, grup, prof, trimestre in _files(db, _sense_grup(db)):
        dates = [None, None]
        if trimestre:
            text = [ajustos.get(f'{quina}:{trimestre}') for quina in ('inici', 'fi')]
            if not all(text):
                raise Error(t('Hi ha matèries trimestrals: posa les dates del trimestre {0}.', trimestre))
            dates = [_data(t) for t in text]
        files.append([dia, franja, materia, aula or None, grup or None, prof or None, *dates])
    llibre = openpyxl.Workbook()
    llibre.active.title = 'Worksheet'  # com la plantilla d'iEduca
    escriu_full(llibre.active, TITOLS, files)
    return desa_llibre(llibre)


def estat(db):
    """El que ensenya la pantalla: què hi haurà al fitxer i què falta."""
    ajustos = _ajustos(db)
    generats = [b for b, in db.execute('select bloc from generat order by rowid')]
    altres = _sense_grup(db) if generats else []
    hores = {}
    for _, _, _, que, classe in altres:
        hores[classe, que] = hores.get((classe, que), 0) + 1
    ordre = {classe: i for i, classe in enumerate(marca(('guàrdia', 'reunió', 'càrrec')))}
    # `que` és la clau amb què es desa el codi; `nom`, com es diu a la pantalla.
    codis = [{'que': que, 'nom': t(que) if que in CODIS else que, 'classe': t(classe), 'codi': _codi(que, classe, ajustos), 'hores': n}
             for (classe, que), n in sorted(hores.items(), key=lambda x: (ordre[x[0][0]], x[0][1]))]
    blocs = db.execute('select distinct g.bloc from carrega c join grups g on g.codi=c.grup').fetchall()
    avisos = [t('El bloc «{0}» encara no té horari: no sortirà al fitxer.', b) for b, in blocs if b not in generats]
    for bloc in generats:
        if vistes.estat(db, bloc)['generat']['canviat']:
            avisos.append(t('Les dades del bloc «{0}» han canviat després de generar l\'horari.', bloc))
    avisos += [t('«{0}» no té codi: les seves {1} hores no sortiran al fitxer.', c["nom"], c["hores"])
               for c in codis if not c['codi']]
    trimestres = [t for t, in db.execute('select distinct trimestre from sessio where trimestre>0 order by 1')]
    files = _files(db, altres)
    return {
        'blocs': generats, 'codis': codis, 'avisos': avisos,
        'files': len(files), 'classes': sum(1 for f in files if f[4]),
        'trimestres': [{'num': t, 'inici': ajustos.get(f'inici:{t}', ''), 'fi': ajustos.get(f'fi:{t}', '')}
                       for t in trimestres],
    }


def desa(db, x):
    """Desa el codi d'una guàrdia, reunió o càrrec, o una data de trimestre."""
    valor = str(x.get('valor') or '').strip()
    if x.get('que'):
        clau = f'codi:{x["que"]}'
    else:
        if x.get('data') not in ('inici', 'fi') or x.get('trimestre') not in TRIMESTRES:
            raise Error(t('Acció desconeguda.'))
        clau = f'{x["data"]}:{x["trimestre"]}'
        if valor:
            try:
                _data(valor)
            except ValueError:
                raise Error(t('La data no és vàlida.')) from None
    with db:
        db.execute('insert or replace into info values(?,?)', (f'ieduca:{clau}', valor))
