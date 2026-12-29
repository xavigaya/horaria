"""Prova l'instal·lador de Windows de debò: l'instal·la, genera un horari inventat, l'actualitza i el desinstal·la.

    python installadors/prova_windows.py INSTAL·LADOR [INSTAL·LADOR ANTERIOR]

Només s'executa a les màquines d'un sol ús de GitHub: en un ordinador de debò hi trauria l'Horaria instal·lada.
"""
import io
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import winreg
import zipfile
from pathlib import Path

LOCAL = Path(os.environ['LOCALAPPDATA'])
PROGRAMA, DADES = LOCAL / 'Programs' / 'Horaria', LOCAL / 'Horaria'
DRECERA = Path(os.environ['APPDATA']) / 'Microsoft/Windows/Start Menu/Programs/Horaria.lnk'
CLAU = r'Software\Microsoft\Windows\CurrentVersion\Uninstall\Horaria'
ADRECA = 'http://127.0.0.1:8767'


def pas(text):
    print('·', text, flush=True)


def comprova(que, text):
    if not que:
        sys.exit(f'MALAMENT: {text}')


def espera(que, text, segons=60):
    termini = time.monotonic() + segons
    while time.monotonic() < termini:
        if que():
            return
        time.sleep(0.5)
    error = DADES / 'error.txt'
    sys.exit(f'MALAMENT: {text}\n' + (error.read_text(encoding='utf-8') if error.exists() else ''))


def demana(ruta, cos=None):
    dades = None if cos is None else json.dumps(cos).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(ADRECA + ruta, dades, {'X-Horaria': '1'}), timeout=300) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        sys.exit(f'MALAMENT: {ruta}: {e.read().decode()}')


def funciona():
    try:
        return json.loads(urllib.request.urlopen(ADRECA + '/api/qui', timeout=2).read())['programa'] == 'Horaria'
    except OSError:
        return False


def versio_apuntada():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CLAU) as clau:
            return winreg.QueryValueEx(clau, 'DisplayVersion')[0]
    except FileNotFoundError:
        return None


def installa(fitxer):
    """El codi de sortida de l'instal·lador, sense finestres."""
    return subprocess.run([fitxer, '/S'], timeout=300).returncode


def obre():
    # El mateix que fan les dreceres.
    subprocess.Popen([PROGRAMA / 'python/pythonw.exe', PROGRAMA / 'horaria.pyw'], cwd=PROGRAMA)
    espera(funciona, 'el programa no s\'obre')


def tanca():
    demana('/api/tanca', {})
    espera(lambda: not funciona(), 'el programa no es tanca')
    time.sleep(2)  # perquè Windows deixi anar els fitxers


def omple():
    """Un horari inventat ben petit. Retorna'n l'identificador."""
    h = json.loads(demana('/api/horari/nou', {'institut': 'Institut Inventat', 'curs': '2026-2027', 'origen': ''}))['id']
    demana(f'/api/bloc?h={h}', {'nom': 'ESO'})
    demana(f'/api/desa?h={h}&taula=professorat&mode=nova', {'codi': 'P1', 'nom': 'Ada Prova', 'departament': ''})
    demana(f'/api/desa?h={h}&taula=grups&mode=nova', {'codi': '1A', 'nom': '1A', 'bloc': 'ESO'})
    demana(f'/api/desa?h={h}&taula=materies&mode=nova',
           {'codi': 'MAT', 'nom': 'Matemàtiques', 'departament': '', 'hores_dia': '', 'bloc': 'ESO'})
    demana(f'/api/carrega/desa?h={h}', {'grup': '1A', 'materia': 'MAT', 'profs': 'P1', 'hores': '3', 'repartiment': '',
                                        'alhora': '', 'aula': '', 'trimestre': ''})
    return h


def genera(h):
    resultat = json.loads(demana(f'/api/genera?h={h}', {'bloc': 'ESO', 'sense_forats': True}))
    comprova(resultat['hores'] == 3, f'l\'horari generat no té 3 hores: {resultat}')


def main():
    comprova(os.environ.get('GITHUB_ACTIONS') == 'true', 'aquesta prova només es pot fer a les màquines de GitHub')
    comprova(not PROGRAMA.exists() and not DADES.exists(), 'aquí ja hi ha una Horaria instal·lada')
    nou, anterior = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else None
    versio = nou.name.split('-')[1]

    if anterior:
        pas(f'S\'instal·la la versió publicada ({anterior.name}) i s\'hi fa un horari')
        comprova(installa(anterior) == 0, 'la versió publicada no s\'instal·la')
        obre()
        h = omple()
        genera(h)
        pas('Amb el programa obert, l\'instal·lador nou no toca res')
        comprova(installa(nou) != 0 and funciona(), 'hauria de dir que el programa està obert')
        tanca()

    pas(f'S\'instal·la {nou.name}')
    comprova(installa(nou) == 0, 'no s\'instal·la')
    comprova(DRECERA.exists(), 'falta la drecera del menú d\'inici')
    comprova(versio_apuntada() == versio, f'Windows té apuntada la versió {versio_apuntada()}, i no la {versio}')
    obre()
    que = json.loads(demana('/api/quant-a'))
    comprova(que['versio'] == versio and que['motor'], f'versió o motor inesperats: {que}')
    pas('Mira a GitHub quina és l\'última versió')
    comprova(json.loads(demana('/api/novetats'))['avisa'] is False, 'l\'avís de versió nova ha d\'estar desactivat de sèrie')
    comprova(json.loads(demana('/api/novetats', {'avisa': True}))['comprovat'], 'no s\'ha pogut saber l\'última versió')
    if anterior:
        pas('L\'horari fet amb la versió anterior hi continua sent')
        horaris = json.loads(demana('/api/horaris'))
        comprova(h in json.dumps(horaris), f'l\'horari s\'ha perdut: {horaris}')
    else:
        h = omple()
    pas('Genera un horari i el descarrega en Excel')
    genera(h)
    excel = demana(f'/exporta?h={h}&llista=tot')
    comprova(zipfile.is_zipfile(io.BytesIO(excel)), 'l\'Excel no és bo')
    tanca()

    pas('Es desinstal·la, i els horaris es conserven')
    fitxers = sorted(DADES.rglob('*.db'))
    comprova(fitxers, 'no hi ha cap horari desat')
    subprocess.run([PROGRAMA / 'Desinstalla.exe', '/S'], timeout=120, check=True)
    # El desinstal·lador continua des d'una còpia seva i torna de seguida.
    espera(lambda: not PROGRAMA.exists() and versio_apuntada() is None, 'no s\'ha desinstal·lat del tot')
    comprova(not DRECERA.exists(), 'la drecera no s\'ha esborrat')
    comprova(all(f.exists() for f in fitxers), 'en desinstal·lar s\'han perdut horaris')
    pas('Tot bé')


if __name__ == '__main__':
    main()
