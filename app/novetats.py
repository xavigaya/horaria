"""L'avís que hi ha una versió nova. Només si algú l'activa: si no, el programa no es connecta mai a internet.

Una vegada al dia demana a GitHub on porta l'adreça de l'última versió. No hi envia cap dada.
"""
import datetime
import http.client
import json
import re
import threading
import urllib.request
from pathlib import Path

from .versio import VERSIO

ADRECA = 'https://github.com/xavigaya/horaria/releases/latest'
FITXER = 'novetats.json'  # a la carpeta de dades: cada persona té el seu
SEGONS = 5
_VERSIO = re.compile(r'\d+\.\d+\.\d+')


def _llegeix(carpeta):
    try:
        with _desant:
            desat = json.loads((Path(carpeta) / FITXER).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        desat = {}
    return desat if isinstance(desat, dict) else {}


DESACTIVAT = {'avisa': False, 'comprovat': False, 'nova': ''}
_mirant = threading.Lock()  # es mira un sol cop encara que hi hagi dues pestanyes
_desant = threading.RLock()  # perquè ningú no llegeixi el fitxer a mig escriure


def _desa(carpeta, valors):
    Path(carpeta).mkdir(parents=True, exist_ok=True)
    with _desant:
        (Path(carpeta) / FITXER).write_text(json.dumps(valors), encoding='utf-8')


def ultima():
    """El número de l'última versió publicada, o '' si no es pot saber."""
    try:
        peticio = urllib.request.Request(ADRECA, method='HEAD', headers={'User-Agent': 'Horaria'})
        with urllib.request.urlopen(peticio, timeout=SEGONS) as r:
            porta = re.search(r'/releases/tag/v(\d+\.\d+\.\d+)$', r.url)
    except (OSError, http.client.HTTPException, ValueError):
        return ''
    return porta[1] if porta else ''


def _numeros(versio):
    return tuple(map(int, versio.split('.')))


def estat(carpeta, ara_mateix=False):
    """{avisa, comprovat, nova}: si l'avís és actiu, si se sap quina és l'última versió, i quina és si és més nova."""
    desat = _llegeix(carpeta)
    if desat.get('avisa') is not True:
        return DESACTIVAT
    versio, avui = str(desat.get('versio') or ''), datetime.date.today().isoformat()
    if ara_mateix or desat.get('quan') != avui:
        with _mirant:
            desat = _llegeix(carpeta)  # potser una altra pestanya ho acaba de mirar
            if desat.get('avisa') is not True:
                return DESACTIVAT
            if not ara_mateix and desat.get('quan') == avui:
                return _diu(str(desat.get('versio') or ''))
            return _mira(carpeta, avui, versio, ara_mateix)
    return _diu(versio)


def _mira(carpeta, avui, versio, ara_mateix):
    trobada = ultima()
    if trobada:  # sense connexió, val la que ja se sabia i es torna a mirar la propera vegada
        versio = trobada
        # Si mentre es mirava s'ha desactivat, no es torna a activar.
        with _desant:
            if _llegeix(carpeta).get('avisa') is True:
                _desa(carpeta, {'avisa': True, 'quan': avui, 'versio': versio})
    elif ara_mateix:
        versio = ''
    return _diu(versio)


def _diu(versio):
    bona = bool(_VERSIO.fullmatch(versio))
    return {'avisa': True, 'comprovat': bona, 'nova': versio if bona and _numeros(versio) > _numeros(VERSIO) else ''}


def activa(carpeta, avisa):
    """Activa o desactiva l'avís. En activar-lo, es mira de seguida."""
    with _desant:
        _desa(carpeta, {'avisa': bool(avisa)})
    return estat(carpeta, ara_mateix=True)
