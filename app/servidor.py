"""Servidor local: ensenya la pantalla i respon les seves peticions. Només s'hi accedeix des d'aquest ordinador."""
import argparse
import datetime
import json
import sqlite3
import traceback
import webbrowser
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import carrega, copies, dades, importa

ARREL = Path(__file__).parent
FITXERS = {
    '/': ('index.html', 'text/html'),
    '/app.js': ('app.js', 'text/javascript'),
    '/carrega.js': ('carrega.js', 'text/javascript'),
    '/app.css': ('app.css', 'text/css'),
}
EXCEL = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
MIDA_MAXIMA = 10_000_000


class Peticio(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _envia(self, codi, cos, tipus, capceleres=()):
        self.send_response(codi)
        self.send_header('Content-Type', tipus)
        self.send_header('Content-Length', str(len(cos)))
        self.send_header('Cache-Control', 'no-store')
        for nom, valor in capceleres:
            self.send_header(nom, valor)
        self.end_headers()
        self.wfile.write(cos)

    def _json(self, valor, codi=200):
        self._envia(codi, json.dumps(valor).encode(), 'application/json; charset=utf-8')

    def _descarrega(self, cos, nom, tipus):
        self._envia(200, cos, tipus, [('Content-Disposition', f'attachment; filename="{nom}"')])

    def _local(self):
        # Evita que una web externa arribi al programa amb un altre nom de domini.
        port = self.server.server_address[1]
        return self.headers.get('Host') in (f'127.0.0.1:{port}', f'localhost:{port}')

    def do_GET(self):
        if not self._local():
            return self._json({'error': 'Accés no permès.'}, 403)
        url = urlsplit(self.path)
        if url.path in FITXERS:
            nom, tipus = FITXERS[url.path]
            return self._envia(200, (ARREL / 'web' / nom).read_bytes(), f'{tipus}; charset=utf-8')
        if url.path == '/api/dades':
            with closing(dades.obre(self.server.cami)) as db:
                return self._json(dades.tot(db))
        if url.path == '/api/carrega':
            with closing(dades.obre(self.server.cami)) as db:
                return self._json(carrega.tot(db))
        if url.path == '/api/copies':
            return self._json(copies.llista(self.server.cami))
        if url.path == '/copia':
            with closing(dades.obre(self.server.cami)) as db:
                nom = f'horaria-{datetime.date.today():%Y-%m-%d}.db'
                return self._descarrega(db.serialize(), nom, 'application/octet-stream')
        taula = parse_qs(url.query).get('taula', [''])[0]
        if url.path == '/plantilla' and taula == 'carrega':
            return self._descarrega(carrega.plantilla(), 'plantilla-carrega.xlsx', EXCEL)
        if url.path == '/plantilla' and taula in dades.CAMPS:
            return self._descarrega(importa.plantilla(taula), f'plantilla-{taula}.xlsx', EXCEL)
        self._json({'error': 'No existeix.'}, 404)

    def do_POST(self):
        # La capçalera X-Horaria impedeix que una altra pàgina oberta al navegador canviï les dades.
        if not self._local() or self.headers.get('X-Horaria') != '1':
            return self._json({'error': 'Accés no permès.'}, 403)
        url = urlsplit(self.path)
        parametres = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            mida = int(self.headers.get('Content-Length') or 0)
            if mida > MIDA_MAXIMA:
                raise dades.Error('El fitxer és massa gran.')
            cos = self.rfile.read(mida)
            with closing(dades.obre(self.server.cami)) as db:
                self._json(self._fes(db, url.path, parametres, cos))
        except dades.Error as e:
            self._json({'error': str(e)}, 400)
        except (OSError, sqlite3.Error, ValueError):
            traceback.print_exc()
            self._json({'error': 'Ha fallat una cosa inesperada i no s\'ha desat res.'}, 500)

    def _fes(self, db, ruta, parametres, cos):
        cami = self.server.cami
        taula = parametres.get('taula')
        if ruta == '/api/importa' and taula in dades.CAMPS:
            copies.fes(cami, 'importar')
            return importa.importa(db, taula, cos, parametres.get('bloc', ''))
        if ruta == '/api/carrega/importa':
            copies.fes(cami, 'importar')
            return carrega.importa(db, cos)
        x = json.loads(cos or b'{}')
        feina = {
            '/api/carrega/desa': lambda: carrega.desa(db, x),
            '/api/carrega/esborra': lambda: carrega.esborra(db, x.get('id')),
            '/api/franja/desa': lambda: carrega.desa_franja(db, x, parametres.get('mode')),
            '/api/franja/esborra': lambda: carrega.esborra_franja(db, x.get('num')),
            '/api/previsio': lambda: carrega.desa_previsio(db, x),
        }
        if ruta in feina:
            copies.fes(cami, 'canviar')
            feina[ruta]()
            return {}
        if ruta == '/api/desa' and taula in dades.CAMPS:
            mode = 'edita' if parametres.get('mode') == 'edita' else 'nova'
            if mode == 'edita':
                copies.fes(cami, 'canviar')
            with db:
                return {'resultat': dades.desa(db, taula, x, mode)}
        if ruta == '/api/esborra' and taula in dades.CAMPS:
            copies.fes(cami, 'canviar')
            dades.esborra(db, taula, x.get('codi'))
        elif ruta == '/api/bloc':
            dades.afegeix_bloc(db, x.get('nom'))
        elif ruta == '/api/esborra-bloc':
            copies.fes(cami, 'canviar')
            dades.esborra_bloc(db, x.get('nom'))
        elif ruta == '/api/copia':
            copies.fes(cami, 'manual')
        elif ruta == '/api/recupera':
            copies.recupera(cami, x.get('nom'))
        else:
            raise dades.Error('Acció desconeguda.')
        return {}


def crea(cami, port=8766):
    servidor = ThreadingHTTPServer(('127.0.0.1', port), Peticio)
    servidor.cami = Path(cami)
    return servidor


def main():
    ap = argparse.ArgumentParser(description='Horaria: creador d\'horaris')
    ap.add_argument('--dades', default=ARREL.parent / 'dades' / 'horari.db', help='fitxer on es desen les dades')
    ap.add_argument('--port', type=int, default=8766)
    ap.add_argument('--sense-navegador', action='store_true')
    a = ap.parse_args()
    adreca = f'http://127.0.0.1:{a.port}'
    try:
        servidor = crea(a.dades, a.port)
    except OSError:
        raise SystemExit(f'No es pot obrir {adreca}. Potser Horaria ja està obert.')
    copies.fes(servidor.cami, 'inici')
    print(f'Horaria funciona a {adreca}  (Ctrl+C per aturar)')
    if not a.sense_navegador:
        webbrowser.open(adreca)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
