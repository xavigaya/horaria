"""Els idiomes del programa. El català és el del codi; cada un dels altres té un fitxer `idiomes/<codi>.json` amb la
traducció de cada text: {text en català: text traduït}, amb {0}, {1}… on van els valors.

Per afegir-ne un de nou només cal el seu fitxer i una línia a IDIOMES.
"""
import json
from pathlib import Path

from .dades import Error

IDIOMES = {'ca': 'Català', 'es': 'Castellano', 'en': 'English', 'fr': 'Français'}
CARPETA = Path(__file__).parent / 'idiomes'
FITXER = 'idioma.txt'  # a la carpeta de dades: cada persona té el seu


def triat(carpeta):
    """L'idioma triat; el català si no s'ha triat mai."""
    try:
        codi = (Path(carpeta) / FITXER).read_text(encoding='utf-8').strip()
    except (OSError, ValueError):
        return 'ca'
    return codi if codi in IDIOMES else 'ca'


def tria(carpeta, codi):
    if codi not in IDIOMES:
        raise Error('Aquest idioma no existeix.')
    Path(carpeta).mkdir(parents=True, exist_ok=True)
    (Path(carpeta) / FITXER).write_text(codi, encoding='utf-8')


def textos(codi):
    if codi == 'ca':
        return {}
    return json.loads((CARPETA / f'{codi}.json').read_text(encoding='utf-8'))


def per_a_la_pantalla(carpeta):
    """El que la pantalla ha de saber, com a JavaScript."""
    codi = triat(carpeta)
    valors = {'IDIOMA': codi, 'IDIOMES': IDIOMES, 'TEXTOS': textos(codi)}
    return ''.join(f'const {nom} = {json.dumps(valor)};\n' for nom, valor in valors.items())
