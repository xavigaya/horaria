"""El registre: una línia per cada cosa que passa al programa, desada a `dades/registre.log`.

És un fitxer d'aquest ordinador (la carpeta de dades no va mai a GitHub). Pot portar codis i noms del professorat.
"""
import datetime
import json
import threading
import traceback

import openpyxl

from . import importa
from .idiomes import marca, t

FITXER = 'registre.log'
TITOLS = marca(('Quan', 'Horari', 'Acció', 'Detall', 'Resultat'))
RESULTATS = marca(('Fet', 'Error', 'Error intern'))
MAXIM = 5000  # les línies que ensenya la pantalla
MIDA_DETALL = 30_000  # el motiu d'un horari que no surt pot ocupar unes quantes línies
_pany = threading.Lock()


def anota(carpeta, accio, detall='', horari='', resultat='Fet'):
    """Afegeix una línia. Si no es pot escriure, el programa continua igualment."""
    quan = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    linia = json.dumps([quan, horari, accio, str(detall)[:MIDA_DETALL], resultat], ensure_ascii=False)
    try:
        carpeta.mkdir(parents=True, exist_ok=True)
        with _pany, open(carpeta / FITXER, 'a', encoding='utf-8') as fitxer:
            fitxer.write(linia + '\n')
    except OSError:
        traceback.print_exc()


def llegeix(carpeta, maxim=MAXIM):
    """Les últimes línies, la més nova primer: [número de línia, quan, horari, acció, detall, resultat]."""
    try:
        linies = (carpeta / FITXER).read_text(encoding='utf-8', errors='replace').splitlines()
    except FileNotFoundError:
        return []
    files = []
    for numero in range(len(linies), 0, -1):
        try:
            fila = json.loads(linies[numero - 1])
        except ValueError:
            continue  # una línia a mig escriure (l'ordinador es va apagar) no espatlla les altres
        if isinstance(fila, list) and len(fila) == len(TITOLS):
            # L'acció i el resultat es desen en català; el detall, en l'idioma del moment.
            quan, horari, accio, detall, resultat = fila
            files.append([numero, quan, horari, t(accio), detall, t(resultat)])
            if len(files) == maxim:
                break
    return files


def excel(carpeta, claus=None):
    """El registre en Excel. Amb `claus` (números de línia), només aquestes i en aquest ordre."""
    per_clau = {str(numero): fila for numero, *fila in llegeix(carpeta)}
    files = list(per_clau.values()) if claus is None else [per_clau[str(c)] for c in claus if str(c) in per_clau]
    llibre = openpyxl.Workbook()
    llibre.remove(llibre.active)
    importa.escriu_full(llibre.create_sheet(t('Registre')), [t(x) for x in TITOLS], files)
    return importa.desa_llibre(llibre)
