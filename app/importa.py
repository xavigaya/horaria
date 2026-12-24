"""Importa una llista des d'un Excel (.xlsx) o des d'un llistat d'iEduca (una pàgina HTML)."""
import io
import unicodedata
from html.parser import HTMLParser

import openpyxl

from .dades import AMB_BLOC, CAMPS, Error, afegeix_bloc, blocs, desa

# Noms de columna que s'accepten per al codi, per ordre de preferència.
COLUMNES_CODI = {
    'professorat': ('codi prof', 'codi professor', 'codi'),
    'grups': ('codi grup', 'codi'),
    'materies': ('codi materia', 'codi mat', 'codi'),
    'aules': ('codi aula', 'codi'),
}


def _text(valor):
    if valor is None:
        return ''
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return str(valor).strip()


def _capcalera(valor):
    """Minúscules, sense accents i sense espais repetits."""
    text = unicodedata.normalize('NFKD', _text(valor))
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return ' '.join(text.lower().split())


class _TaulaHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files = [[]]
        self.dins = False

    def handle_starttag(self, etiqueta, atributs):
        if etiqueta == 'tr':
            self.files.append([])
        elif etiqueta in ('td', 'th'):
            self.files[-1].append('')
            self.dins = True

    def handle_endtag(self, etiqueta):
        if etiqueta in ('td', 'th'):
            self.dins = False

    def handle_data(self, text):
        if self.dins:
            self.files[-1][-1] += text


def llegeix(contingut):
    """Retorna les files del primer full del fitxer."""
    if contingut[:2] == b'PK':
        try:
            llibre = openpyxl.load_workbook(io.BytesIO(contingut), read_only=True, data_only=True)
        except Exception as e:
            raise Error('No s\'ha pogut obrir el fitxer com a Excel.') from e
        return [list(f) for f in llibre.worksheets[0].iter_rows(values_only=True)]
    if b'<table' in contingut.lower():
        try:
            text = contingut.decode('utf-8')
        except UnicodeDecodeError:  # llistats antics, amb els accents en format de Windows
            text = contingut.decode('cp1252', 'replace')
        taula = _TaulaHTML()
        taula.feed(text)
        return [f for f in taula.files if f]
    raise Error('El fitxer ha de ser un Excel .xlsx o un llistat d\'iEduca. Si és un .xls antic, desa\'l com a .xlsx.')


def importa(db, taula, contingut, bloc=''):
    """Afegeix o actualitza les files del fitxer. No esborra mai res."""
    files = llegeix(contingut)
    for inici, fila in enumerate(files[:10]):
        capcalera = [_capcalera(x) for x in fila]
        columna_codi = next((c for c in COLUMNES_CODI[taula] if c in capcalera), None)
        if columna_codi:
            break
    else:
        raise Error(f'No trobo la columna del codi. S\'ha de dir «{COLUMNES_CODI[taula][-1].capitalize()}».')

    # Només es llegeixen els camps que desem: la resta (DNI, noms del professorat…) es descarta aquí.
    posicions = {'codi': capcalera.index(columna_codi)}
    for camp in CAMPS[taula][1:]:
        for i, titol in enumerate(capcalera):
            if titol == camp or (camp == 'nom' and titol.startswith('nom')):
                posicions[camp] = i
                break

    resultat = {'nova': 0, 'actualitzada': 0, 'saltada': 0}
    with db:  # o s'importa tot, o no es canvia res
        for fila in files[inici + 1:]:
            valors = {c: _text(fila[i]) if i < len(fila) else '' for c, i in posicions.items()}
            if not valors['codi']:
                resultat['saltada'] += any(_text(x) != '' for x in fila)
                continue
            existeix = db.execute(f'select 1 from {taula} where codi=?', (valors['codi'],)).fetchone()
            if taula in AMB_BLOC:
                if valors.get('bloc'):
                    mateix = next((b for b in blocs(db) if b.casefold() == valors['bloc'].casefold()), None)
                    if not mateix:
                        db.execute('insert into bloc values(?)', (valors['bloc'],))
                    valors['bloc'] = mateix or valors['bloc']
                elif not existeix:
                    valors['bloc'] = bloc
            resultat[desa(db, taula, valors)] += 1
    return resultat


def plantilla(taula):
    """Un Excel buit amb les capçaleres correctes, per omplir-lo."""
    llibre = openpyxl.Workbook()
    llibre.active.title = taula
    llibre.active.append([c.capitalize() for c in CAMPS[taula]])
    sortida = io.BytesIO()
    llibre.save(sortida)
    return sortida.getvalue()
