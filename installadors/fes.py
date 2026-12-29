"""Crea els instal·ladors d'Horaria per a Linux (.deb) i Windows (.exe) a la carpeta `dist`.

    python3 installadors/fes.py
    python3 installadors/fes.py motor     # només posa el motor a la carpeta `fet`, per passar-hi les proves

S'executa en un Debian o Ubuntu. Baixa el motor FET i el Python per a Windows de les webs oficials i comprova que siguin
exactament els que es van revisar (SHA-256). Si `makensis` no hi és, el baixa dels paquets del sistema, sense instal·lar-lo.
Per posar una versió nova d'una peça, cal canviar-ne l'adreça i la suma.
"""
import hashlib
import http.client
import os
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ARREL = AQUI.parent
sys.path.insert(0, str(ARREL))
from app.versio import VERSIO  # noqa: E402  (la versió s'escriu només a l'app)

DIST = ARREL / 'dist'
PECES = DIST / 'peces'
FEINA = DIST / 'feina'
FET = '7.14.2'
FET_WEB = 'https://www.lalescu.ro/liviu/fet/download'
PYPI = 'https://files.pythonhosted.org/packages'
BAIXA = {
    'fet-linux.tar.xz': (f'{FET_WEB}/bin/fet-{FET}-bin.tar.xz',
                         'ed74c253c365e14bb9b57b12e8b4c648f27c0c1986ad159a2f61d9b68b664d60'),
    'fet-windows.exe': (f'{FET_WEB}/fet-{FET}.exe',
                        '25ba7d93e77bee3b57f56eb88b9c8d524f4b1dd5db06a354f20ed67b88e6ba34'),
    'python-windows.zip': ('https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip',
                           '9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38'),
    'openpyxl.whl': (f'{PYPI}/c0/da/977ded879c29cbd04de313843e76868e6e13408a94ed6b987245dc7c8506/'
                     'openpyxl-3.1.5-py2.py3-none-any.whl',
                     '5282c12b107bffeef825f4617dc029afaf41d0ea60823bbb665ef3079dc79de2'),
    'et_xmlfile.whl': (f'{PYPI}/c1/8b/5fe2cc11fee489817272089c4203e679c63b570a5aaeb18d852ae3cbba6a/'
                       'et_xmlfile-2.0.0-py3-none-any.whl',
                       '7a91720bc756843502c3b7504c77b8fe44217c85c537d85037f0f536151b2caa'),
}
# Del FET només cal el motor, no el programa amb finestres.
FET_LINUX = ('bin/fet-cl', 'bin/qt.conf', 'lib/libQt6Core.so', 'lib/libicu')
FET_WINDOWS = ('fet-cl.exe', 'Qt6Core.dll', 'libgcc_s_seh-1.dll', 'libstdc++-6.dll', 'libwinpthread-1.dll')
CONTROL = f"""Package: horaria
Version: {VERSIO}
Architecture: amd64
Maintainer: Horaria <horaria@localhost>
Depends: python3 (>= 3.11), python3-openpyxl, libc6 (>= 2.34), libstdc++6, libglib2.0-0t64 | libglib2.0-0, libzstd1, zlib1g, xdg-utils
Section: education
Priority: optional
Description: Creador d'horaris per a l'institut
 Funciona a l'ordinador, sense enviar dades enlloc. Inclou el motor FET {FET}.
"""
LLICENCIES = f"""Horaria, © 2026 xavigaya, Claude i Codex. Llicència AGPL-3.0 (fitxer LICENSE), sense cap garantia.
Codi font: https://github.com/xavigaya/horaria

Horaria inclou aquests programes lliures, sense modificar-los:

- FET {FET}, de Liviu Lalescu i Volker Dirr. Llicència AGPL-3.0 (fitxer COPYING).
  Codi font: {FET_WEB}/fet-{FET}.tar.xz
  Inclou Qt 6 (LGPL-3.0, https://download.qt.io) i, a Linux, ICU.
- Només a Windows: Python 3.13.17 (llicència PSF, python/LICENSE.txt), openpyxl 3.1.5 i et_xmlfile 2.0.0 (MIT).
"""


def bona(fitxer, suma):
    return fitxer.exists() and hashlib.sha256(fitxer.read_bytes()).hexdigest() == suma


def baixa(noms=tuple(BAIXA)):
    """Baixa el que falta. Una baixada que no és exactament la verificada no es fa servir mai: es torna a provar."""
    PECES.mkdir(parents=True, exist_ok=True)
    for nom in noms:
        adreca, suma = BAIXA[nom]
        desti = PECES / nom
        for espera in (0, 5, 20):
            if bona(desti, suma):
                break
            time.sleep(espera)
            print('Baixo', adreca, flush=True)
            peticio = urllib.request.Request(adreca, headers={'User-Agent': 'Mozilla/5.0'})
            try:
                with urllib.request.urlopen(peticio, timeout=60) as r, open(desti, 'wb') as f:
                    shutil.copyfileobj(r, f)
                    print(f'  {r.status}, {r.headers.get_content_type()}, {f.tell()} bytes', flush=True)
            except (OSError, http.client.HTTPException) as e:
                print(f'  {type(e).__name__}: {e}', flush=True)
        if not bona(desti, suma):
            desti.unlink(missing_ok=True)
            sys.exit(f'{nom} no és el fitxer que s\'esperava. No es fa cap instal·lador.')


def copia_app(desti):
    shutil.copytree(ARREL / 'app', desti / 'app', ignore=shutil.ignore_patterns('__pycache__'))


def permisos(carpeta):
    """Els d'un programa instal·lat: tothom el pot llegir i ningú, tret de l'administrador, el pot canviar."""
    for cami in [carpeta, *carpeta.rglob('*')]:
        if not cami.is_symlink():
            cami.chmod(0o755 if cami.is_dir() or cami.name in ('fet-cl', 'horaria') else 0o644)


def motor_linux(desti):
    """Treu el motor del paquet oficial i en retorna la llicència."""
    llicencia = b''
    with tarfile.open(PECES / 'fet-linux.tar.xz') as t:
        for m in t.getmembers():
            nom = m.name.removeprefix(f'fet-{FET}/')
            if nom.startswith(FET_LINUX):
                m.name = nom
                t.extract(m, desti, filter='data')
            elif nom.endswith('/COPYING'):
                llicencia = t.extractfile(m).read()
    return llicencia


def motor_windows(desti):
    fitxers = [f'fet-{FET}/{x}' for x in (*FET_WINDOWS, 'COPYING')]
    subprocess.run(['7z', 'e', '-y', f'-o{desti}', PECES / 'fet-windows.exe', *fitxers],
                   check=True, stdout=subprocess.DEVNULL)
    falten = [x for x in FET_WINDOWS if not (desti / x).exists()]
    if falten:
        sys.exit(f'Al FET de Windows hi falta: {", ".join(falten)}')


def motor_per_a_les_proves():
    desti = ARREL / 'fet'
    if os.name == 'nt':
        baixa(['fet-windows.exe'])
        (desti / 'bin').mkdir(parents=True, exist_ok=True)
        motor_windows(desti / 'bin')
    else:
        baixa(['fet-linux.tar.xz'])
        desti.mkdir(exist_ok=True)
        motor_linux(desti)


def linux():
    deb = FEINA / 'deb'
    lib, doc = deb / 'usr/lib/horaria', deb / 'usr/share/doc/horaria'
    for carpeta in (lib / 'fet', doc, deb / 'usr/bin', deb / 'DEBIAN', deb / 'usr/share/applications',
                    deb / 'usr/share/icons/hicolor/scalable/apps'):
        carpeta.mkdir(parents=True)
    copia_app(lib)
    (doc / 'COPYING').write_bytes(motor_linux(lib / 'fet'))
    (doc / 'copyright').write_text(LLICENCIES)
    shutil.copy(AQUI.parent / 'LICENSE', doc)
    shutil.copy(AQUI / 'horaria.sh', deb / 'usr/bin/horaria')
    shutil.copy(AQUI / 'horaria.desktop', deb / 'usr/share/applications')
    shutil.copy(AQUI / 'horaria.svg', deb / 'usr/share/icons/hicolor/scalable/apps')
    (deb / 'DEBIAN/control').write_text(CONTROL)
    permisos(deb)
    subprocess.run(['dpkg-deb', '--root-owner-group', '-Zxz', '--build', deb, DIST / f'horaria_{VERSIO}_amd64.deb'],
                   check=True, stdout=subprocess.DEVNULL)


def makensis():
    """(ordre, entorn) del creador d'instal·ladors per a Windows."""
    if shutil.which('makensis'):
        return 'makensis', None
    nsis = PECES / 'nsis'
    if not nsis.exists():
        nsis.mkdir()
        subprocess.run(['apt-get', 'download', 'nsis', 'nsis-common'], cwd=nsis, check=True)
        for deb in nsis.glob('*.deb'):
            subprocess.run(['dpkg-deb', '-x', deb, nsis], check=True)
    return nsis / 'usr/bin/makensis', {**os.environ, 'NSISDIR': str(nsis / 'usr/share/nsis')}


def windows():
    win = FEINA / 'windows'
    motor = win / 'fet/bin'
    motor.mkdir(parents=True)
    copia_app(win)
    shutil.copy(AQUI / 'horaria.pyw', win)
    shutil.copy(AQUI / 'horaria.ico', win)
    with zipfile.ZipFile(PECES / 'python-windows.zip') as z:
        z.extractall(win / 'python')
    for nom in ('openpyxl.whl', 'et_xmlfile.whl'):
        with zipfile.ZipFile(PECES / nom) as z:
            z.extractall(win / 'biblioteques')
    motor_windows(motor)
    shutil.copy(AQUI.parent / 'LICENSE', win)
    (win / 'LLICENCIES.txt').write_text(LLICENCIES, encoding='utf-8-sig', newline='\r\n')
    ordre, entorn = makensis()
    subprocess.run([ordre, '-V2', f'-DVERSIO={VERSIO}', f'-DORIGEN={win}',
                    f'-DSORTIDA={DIST / f"Horaria-{VERSIO}-Windows.exe"}', AQUI / 'horaria.nsi'], check=True, env=entorn)


if __name__ == '__main__':
    if sys.argv[1:] == ['motor']:
        motor_per_a_les_proves()
        sys.exit()
    baixa()
    shutil.rmtree(FEINA, ignore_errors=True)
    linux()
    windows()
    shutil.rmtree(FEINA)
    for fitxer in sorted(DIST.glob('*.*')):
        print(f'{fitxer}  ({fitxer.stat().st_size / 1e6:.0f} MB)')
