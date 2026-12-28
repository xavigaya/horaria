"""Els idiomes del programa. El català és el del codi; cada un dels altres té un fitxer `idiomes/<codi>.json` amb la
traducció de cada text: {text en català: text traduït}, amb {0}, {1}… on van els valors.

Per afegir-ne un de nou només cal el seu fitxer i una línia a IDIOMES.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

IDIOMES = {'ca': 'Català', 'es': 'Castellano', 'en': 'English', 'fr': 'Français'}
CARPETA = Path(__file__).parent / 'idiomes'
FITXER = 'idioma.txt'  # a la carpeta de dades: cada persona té el seu
_textos = {}  # les traduccions de l'idioma triat; buit, en català


def en_catala(text, *valors):
    return re.sub(r'\{(\d+)\}', lambda n: str(valors[int(n[1])]), text) if valors else text


def t(text, *valors):
    """El text en l'idioma triat, amb els valors al seu lloc."""
    return en_catala(_textos.get(text, text), *valors)


def marca(textos):
    """Assenyala textos que es tradueixen més tard, quan es fan servir (`t(DIES[0])`). No els canvia."""
    return textos


# Dins d'una frase: en català amb minúscula, però no a tots els idiomes.
_DIES = marca(('dilluns', 'dimarts', 'dimecres', 'dijous', 'divendres'))


def nom_dia(dia):
    return t(_DIES[dia])


def triat(carpeta):
    """L'idioma triat; el català si no s'ha triat mai."""
    try:
        codi = (Path(carpeta) / FITXER).read_text(encoding='utf-8').strip()
    except (OSError, ValueError):
        return 'ca'
    return codi if codi in IDIOMES else 'ca'


def posa(codi):
    """A partir d'ara, els textos surten en aquest idioma."""
    global _textos
    _textos = textos(codi)


def tria(carpeta, codi):
    from .dades import Error  # aquí dins: fa servir aquest mòdul

    if codi not in IDIOMES:
        raise Error(t('Aquest idioma no existeix.'))
    Path(carpeta).mkdir(parents=True, exist_ok=True)
    (Path(carpeta) / FITXER).write_text(codi, encoding='utf-8')
    posa(codi)


def textos(codi):
    if codi == 'ca':
        return {}
    return json.loads((CARPETA / f'{codi}.json').read_text(encoding='utf-8'))


@lru_cache
def en_tots(text):
    """Com es diu en cada idioma, el català primer. Per reconèixer els fitxers fets en un altre idioma."""
    return tuple(textos(codi).get(text, text) for codi in IDIOMES)


def per_a_la_pantalla(carpeta):
    """El que la pantalla ha de saber, com a JavaScript."""
    codi = triat(carpeta)
    valors = {'IDIOMA': codi, 'IDIOMES': IDIOMES, 'TEXTOS': textos(codi)}
    return ''.join(f'const {nom} = {json.dumps(valor)};\n' for nom, valor in valors.items())
