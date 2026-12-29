"""Obre Horaria a Windows, sense cap finestra de text. Les dades són a la carpeta de l'usuari."""
import ctypes
import os
import sys
import traceback
from pathlib import Path

ARREL = Path(__file__).resolve().parent
sys.path[:0] = [str(ARREL), str(ARREL / 'biblioteques')]
CARPETA = Path(os.environ['LOCALAPPDATA']) / 'Horaria'
ERROR = 'Horaria no s\'ha pogut obrir. El motiu és al fitxer:\n{0}'


def avisa(text):
    ctypes.windll.user32.MessageBoxW(None, text, 'Horaria', 0x10)


try:
    from app import servidor

    sys.argv[1:1] = ['--dades', str(CARPETA / 'dades')]
    servidor.main()
except SystemExit as e:
    if e.code and not isinstance(e.code, int):
        avisa(str(e.code))
    raise
except Exception:
    CARPETA.mkdir(parents=True, exist_ok=True)
    (CARPETA / 'error.txt').write_text(traceback.format_exc(), encoding='utf-8')
    text = ERROR
    try:  # en l'idioma triat, si es pot
        from app import idiomes

        idiomes.posa(idiomes.triat(CARPETA / 'dades'))
        text = idiomes.t(text)
    except Exception:
        pass
    avisa(text.replace('{0}', str(CARPETA / 'error.txt')))
