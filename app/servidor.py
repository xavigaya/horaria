"""Servidor local: ensenya la pantalla i respon les seves peticions. Només s'hi accedeix des d'aquest ordinador."""
import argparse
import json
import webbrowser
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import dades, importa

ARREL = Path(__file__).parent
FITXERS = {
    '/': ('index.html', 'text/html'),
    '/app.js': ('app.js', 'text/javascript'),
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
        taula = parse_qs(url.query).get('taula', [''])[0]
        if url.path == '/plantilla' and taula in dades.CAMPS:
            nom = f'attachment; filename="plantilla-{taula}.xlsx"'
            return self._envia(200, importa.plantilla(taula), EXCEL, [('Content-Disposition', nom)])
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

    def _fes(self, db, cami, parametres, cos):
        taula = parametres.get('taula')
        if cami == '/api/importa' and taula in dades.CAMPS:
            return importa.importa(db, taula, cos, parametres.get('bloc', ''))
        x = json.loads(cos or b'{}')
        if cami == '/api/desa' and taula in dades.CAMPS:
            with db:
                return {'resultat': dades.desa(db, taula, x)}
        if cami == '/api/esborra' and taula in dades.CAMPS:
            dades.esborra(db, taula, x.get('codi'))
        elif cami == '/api/bloc':
            dades.afegeix_bloc(db, x.get('nom'))
        elif cami == '/api/esborra-bloc':
            dades.esborra_bloc(db, x.get('nom'))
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
    servidor = crea(a.dades, a.port)
    adreca = f'http://127.0.0.1:{a.port}'
    print(f'Horaria funciona a {adreca}  (Ctrl+C per aturar)')
    if not a.sense_navegador:
        webbrowser.open(adreca)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
