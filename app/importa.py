"""Llegeix fitxers (Excel .xlsx o llistats HTML d'iEduca) i escriu les plantilles Excel."""
import io
import unicodedata
from functools import lru_cache
from html.parser import HTMLParser

import openpyxl
from openpyxl.comments import Comment
from openpyxl.styles import Font, PatternFill

from .dades import AMB_BLOC, CAMPS, TITOLS, Error, afegeix_bloc, blocs, codis, desa
from .idiomes import en_tots, marca, t

# Noms de columna que s'accepten per al codi, per ordre de preferència.
COLUMNES_CODI = {
    'professorat': ('codi prof', 'codi professor', 'codi'),
    'grups': ('codi grup', 'codi'),
    'materies': ('codi materia', 'codi mat', 'codi'),
    'aules': ('codi aula', 'codi'),
}

# El nom de cada llista, que és el del full.
LLISTES = marca({'professorat': 'Professorat', 'grups': 'Grups', 'materies': 'Matèries', 'aules': 'Aules'})
# Tots els títols de columna que el programa escriu i els que reconeix, en qualsevol idioma. «Docent», abans que
# «Professor»: en algun idioma es diuen igual.
TITOLS_EXCEL = marca((
    'Codi', 'Nom', 'Departament', 'Bloc', 'Hores al dia', 'Grup', 'Matèria', 'Docent', 'Professor', 'Hores',
    'Repartiment', 'Alhora', 'Aula', 'Trimestre', 'Càrrec', 'Compta com', 'Nom del grup', 'Nom de la matèria',
    'Nom del professorat', 'Torn', 'Horari', 'Comença a primera', 'Assignades', 'Previstes', 'Caben', 'Estat',
    'Desdoblament de', 'Classe', 'Càrrecs lectius', 'Reunions', 'Altres de permanència', 'Guàrdies', 'Permanència',
    'Màxim', 'Número', 'Inici', 'Final', 'Tipus', 'Regla', 'Matèria o departament', 'Dia', 'Valor',
    'Dilluns', 'Dimarts', 'Dimecres', 'Dijous', 'Divendres', 'Dia lliure', 'Part lliure', 'Sense primera hora',
    'Sense última hora', 'Hores obligatòries', 'Lliure obligatori', 'Primera i última obligatòries', 'Compliment',
    'Nom i cognoms', 'Cognoms'))

# Fila d'exemple i explicació de cada columna de les plantilles.
EXEMPLE = marca('Exemple:')
AJUDA_BLOC = marca('Un departament (Informàtica) o un grup d\'estudis que comparteixen horaris i professorat (ESO i '
                   'Batxillerat). Si no existeix, es crea. Buit: el bloc triat.')
AJUDES = {
    'professorat': {'codi': ('P001', marca('El codi del docent. Si ja hi és, se n\'actualitzen el nom i el departament.')),
                    'nom': ('Maria Puig Soler', marca('Nom i cognoms del docent. Sense DNI.')),
                    'departament': (marca('Matemàtiques'), marca('El departament. Es pot deixar buit.'))},
    'grups': {'codi': ('1ESOA', marca('El codi del grup.')), 'nom': (marca('1r d\'ESO A'), marca('El nom del grup.')),
              'bloc': ('ESO i Batxillerat', AJUDA_BLOC)},
    'materies': {'codi': ('MAT', marca('El codi de la matèria o mòdul.')), 'nom': (marca('Matemàtiques'), marca('El nom.')),
                 'departament': (marca('Matemàtiques'), marca('El departament.')),
                 'hores_dia': ('2', marca('Hores seguides que se\'n fan el mateix dia: 1, 2 o 3. Buit: 1 a ESO i Batxillerat '
                                    'i 2 als cicles.')),
                 'bloc': ('ESO i Batxillerat', AJUDA_BLOC)},
    'aules': {'codi': ('A01', marca('El codi de l\'aula.')), 'nom': (marca('Aula de 1r A'), marca('El nom o una descripció.'))},
}


_EXEMPLES = tuple(e.replace('\u00a0', ' ') for e in en_tots(EXEMPLE))


def _text(valor):
    if valor is None:
        return ''
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return str(valor).strip()


def _cella(valor):
    """El text d'una cel·la importada. El que és només un exemple de la plantilla es considera buit."""
    text = _text(valor)
    return '' if text.replace('\u00a0', ' ').startswith(_EXEMPLES) else text


def _capcalera(valor):
    """Minúscules, sense accents i sense espais repetits."""
    text = unicodedata.normalize('NFKD', _text(valor))
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return ' '.join(text.lower().split())


def accepta(valors):
    """{com s'escriu, en qualsevol idioma: valor}, a partir de {com es diu en català: valor}. Si xoquen, mana el català."""
    resultat = {}
    for idioma in reversed(range(len(en_tots('')))):
        for nom in reversed(valors):
            resultat[_capcalera(en_tots(nom)[idioma])] = valors[nom]
    return resultat


@lru_cache
def _titols_coneguts():
    return accepta({titol: _capcalera(titol) for titol in TITOLS_EXCEL})


def capcalera_de(fila):
    """Els títols d'una fila, com `_capcalera`. Els que el programa escriu en un altre idioma, passats al català."""
    return [_titols_coneguts().get(x, x) for x in map(_capcalera, fila)]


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


def obre_excel(contingut):
    try:
        return openpyxl.load_workbook(io.BytesIO(contingut), read_only=True, data_only=True)
    except Exception as e:
        raise Error(t('No s\'ha pogut obrir el fitxer com a Excel.')) from e


def llegeix(contingut):
    """Retorna les files del primer full del fitxer."""
    if contingut[:2] == b'PK':
        return [list(f) for f in obre_excel(contingut).worksheets[0].iter_rows(values_only=True)]
    if b'<table' in contingut.lower():
        try:
            text = contingut.decode('utf-8')
        except UnicodeDecodeError:  # llistats antics, amb els accents en format de Windows
            text = contingut.decode('cp1252', 'replace')
        taula = _TaulaHTML()
        taula.feed(text)
        return [f for f in taula.files if f]
    raise Error(t('El fitxer ha de ser un Excel .xlsx o un llistat d\'iEduca. Si és un .xls antic, '
                  'desa\'l com a .xlsx.'))


def _columnes_nom_docent(capcalera):
    """Les columnes que formen el nom d'un docent: una de sola, o «Nom» i les dels cognoms."""
    for titol in ('nom i cognoms', 'cognoms i nom', 'nom complet', 'professor', 'docent'):
        if titol in capcalera:
            return [capcalera.index(titol)]
    return ([capcalera.index('nom')] if 'nom' in capcalera else []) + [
        i for i, titol in enumerate(capcalera) if 'cognom' in titol]


def importa(db, taula, contingut, bloc=''):
    """Afegeix o actualitza les files del fitxer. No esborra mai res."""
    return importa_files(db, taula, llegeix(contingut), bloc)


def importa_files(db, taula, files, bloc=''):
    for inici, fila in enumerate(files[:10]):
        capcalera = capcalera_de(fila)
        columna_codi = next((c for c in COLUMNES_CODI[taula] if c in capcalera), None)
        if columna_codi:
            break
    else:
        raise Error(t('No trobo la columna del codi. S\'ha de dir «{0}».', t('Codi')))

    # Només es llegeixen els camps que desem: la resta (DNI…) es descarta aquí.
    posicions = {'codi': capcalera.index(columna_codi)}
    for camp in CAMPS[taula][1:]:
        if taula == 'professorat' and camp == 'nom':
            continue
        for i, titol in enumerate(capcalera):
            if titol in (camp, _capcalera(TITOLS[camp])) or (camp == 'nom' and titol.startswith('nom')):
                posicions[camp] = i
                break
    nom_docent = _columnes_nom_docent(capcalera) if taula == 'professorat' else []

    resultat = {'nova': 0, 'actualitzada': 0, 'saltada': 0}
    escrits = {}  # codi desat → com s'escriu en aquest fitxer
    with db:  # o s'importa tot, o no es canvia res
        for fila in files[inici + 1:]:
            valors = {c: _cella(fila[i]) if i < len(fila) else '' for c, i in posicions.items()}
            if nom_docent:
                valors['nom'] = ' '.join(filter(None, (_cella(fila[i]) for i in nom_docent if i < len(fila))))
            if not valors['codi']:
                resultat['saltada'] += any(_cella(x) for x in fila)
                continue
            if _capcalera(valors.get('hores_dia', '')) in PER_DEFECTE:
                valors['hores_dia'] = ''
            escrit = valors['codi']
            valors['codi'] = codis(db, taula).troba(escrit) or escrit
            if escrits.setdefault(valors['codi'], escrit) != escrit:
                raise Error(t('No s\'ha importat res: el fitxer porta «{0}» i «{1}», que només es diferencien per les '
                              'majúscules. Si són el mateix, deixa\'n un; si no, canvia un dels codis.',
                              escrits[valors['codi']], escrit))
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


PER_DEFECTE = accepta({marca('per defecte'): ''})


def escriu_full(full, titols, files):
    """Omple un full d'Excel amb una capçalera destacada."""
    full.append(titols)
    for fila in files:
        full.append(fila)
        for cella in full[full.max_row]:
            if isinstance(cella.value, str):
                cella.data_type = 's'  # un text que comenci per = no és cap fórmula
    for cella in full[1]:
        cella.font = Font(bold=True)
        cella.fill = PatternFill('solid', fgColor='DDE3FA')
        full.column_dimensions[cella.column_letter].width = 22
    full.freeze_panes = 'A2'


def desa_llibre(llibre):
    sortida = io.BytesIO()
    llibre.save(sortida)
    return sortida.getvalue()


def plantilla_amb_exemple(titol, columnes, instruccions=()):
    """Plantilla amb les capçaleres, una fila d'exemple i l'explicació de cada columna.

    `columnes` és una llista de (títol, exemple, explicació), en català: aquí es tradueixen.
    """
    columnes = [[t(x) for x in columna] for columna in columnes]
    llibre = openpyxl.Workbook()
    full = llibre.active
    full.title = t(titol)
    escriu_full(full, [nom for nom, _, _ in columnes], [[f'{t(EXEMPLE)} {e}' for _, e, _ in columnes]])
    for cella, (_, _, explicacio) in zip(full[1], columnes):
        cella.comment = Comment(explicacio, 'Horaria')
    for cella in full[2]:
        cella.font = Font(italic=True, color='808080')
    ajuda = llibre.create_sheet(t('Instruccions'))
    ajuda.column_dimensions['A'].width = 110
    for text in (t('La fila 2 és només un exemple: el programa no la importa. Escriu-hi a sobre o a sota.'),
                 *(t('{0}: {1}', nom, explicacio) for nom, _, explicacio in columnes), *map(t, instruccions)):
        ajuda.append([text])
    return desa_llibre(llibre)


def plantilla(taula):
    return plantilla_amb_exemple(LLISTES[taula], [(TITOLS[c], *AJUDES[taula][c]) for c in CAMPS[taula]])
