"""Servidor local: ensenya la pantalla i respon les seves peticions. Només s'hi accedeix des d'aquest ordinador.

Les peticions sobre un horari porten el paràmetre `h`, que diu de quin institut i curs són.
"""
import argparse
import json
import sqlite3
import traceback
import webbrowser
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import carrecs, carrega, copies, dades, desiderates, exporta, genera, horaris, importa, retocs, sense_grup

ARREL = Path(__file__).parent
FITXERS = {
    '/': ('index.html', 'text/html'),
    '/app.js': ('app.js', 'text/javascript'),
    '/taules.js': ('taules.js', 'text/javascript'),
    '/carrega.js': ('carrega.js', 'text/javascript'),
    '/horaris.js': ('horaris.js', 'text/javascript'),
    '/genera.js': ('genera.js', 'text/javascript'),
    '/desiderates.js': ('desiderates.js', 'text/javascript'),
    '/retoca.js': ('retoca.js', 'text/javascript'),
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

    def _respon(self, fes):
        """Executa una petició i converteix els errors en un missatge per a la persona."""
        try:
            fes()
        except dades.Error as e:
            self._json({'error': str(e)}, 400)
        except (OSError, sqlite3.Error, ValueError):
            traceback.print_exc()
            self._json({'error': 'Ha fallat una cosa inesperada i no s\'ha desat res.'}, 500)

    def _parametres(self):
        url = urlsplit(self.path)
        return url.path, {k: v[0] for k, v in parse_qs(url.query).items()}

    def do_GET(self):
        if not self._local():
            return self._json({'error': 'Accés no permès.'}, 403)
        self._respon(lambda: self._get(*self._parametres()))

    def _get(self, ruta, parametres):
        if ruta in self.server.pantalla:
            return self._envia(200, *self.server.pantalla[ruta])
        if ruta == '/api/horaris':
            return self._json(horaris.llista(self.server.carpeta))
        if ruta == '/plantilla':
            taula = parametres.get('taula')
            if taula == 'carrega':
                return self._descarrega(carrega.plantilla(), 'plantilla-carrega.xlsx', EXCEL)
            if taula == 'hores-grups':
                return self._descarrega(carrega.plantilla_grups(), 'plantilla-hores-grups.xlsx', EXCEL)
            if taula == 'carrecs':
                return self._descarrega(carrecs.plantilla(), 'plantilla-carrecs.xlsx', EXCEL)
            if taula in dades.CAMPS:
                return self._descarrega(importa.plantilla(taula), f'plantilla-{taula}.xlsx', EXCEL)
        if ruta not in ('/api/dades', '/api/carrega', '/api/copies', '/api/genera', '/api/graella',
                        '/api/desiderates', '/api/retoca',
                        '/copia', '/exporta', '/exporta-horari'):
            return self._json({'error': 'No existeix.'}, 404)

        cami = horaris.cami(self.server.carpeta, parametres.get('h'))
        if ruta == '/api/copies':
            return self._json(copies.llista(cami))
        with closing(dades.obre(cami)) as db:
            if ruta == '/api/dades':
                return self._json(dades.tot(db))
            if ruta == '/api/carrega':
                return self._json(carrega.tot(db))
            if ruta == '/api/desiderates':
                return self._json(desiderates.estat(db))
            bloc, vista, codi = (parametres.get(k, '') for k in ('bloc', 'vista', 'codi'))
            if ruta == '/api/retoca':
                return self._json(retocs.graella(db, bloc, vista, codi))
            if ruta == '/api/genera':
                return self._json(genera.estat(db, bloc))
            if ruta == '/api/graella':
                return self._json(genera.graella(db, bloc, vista, codi))
            if ruta == '/exporta-horari':
                nom = f'{horaris.nom_descarrega(cami)}_horari_{vista if vista in genera.VISTES else ""}.xlsx'
                return self._descarrega(exporta.horari(db, bloc, vista, codi), nom, EXCEL)
            if ruta == '/copia':
                return self._descarrega(db.serialize(), f'{horaris.nom_descarrega(cami)}.db',
                                        'application/octet-stream')
            llista = parametres.get('llista', '')
            cos = exporta.excel(db, llista)
            return self._descarrega(cos, f'{horaris.nom_descarrega(cami)}_{llista}.xlsx', EXCEL)

    def do_POST(self):
        # La capçalera X-Horaria impedeix que una altra pàgina oberta al navegador canviï les dades.
        if not self._local() or self.headers.get('X-Horaria') != '1':
            return self._json({'error': 'Accés no permès.'}, 403)
        self._respon(self._post)

    def _post(self):
        ruta, parametres = self._parametres()
        mida = int(self.headers.get('Content-Length') or 0)
        if mida > MIDA_MAXIMA:
            raise dades.Error('El fitxer és massa gran.')
        cos = self.rfile.read(mida)
        carpeta = self.server.carpeta

        if ruta == '/api/horari/importa':
            return self._json({'id': horaris.crea(
                carpeta, parametres.get('institut'), parametres.get('curs'),
                contingut=cos, amb_carrega=parametres.get('amb_carrega') != 'no')})
        if ruta in ('/api/horari/nou', '/api/horari/anomena'):
            x = json.loads(cos or b'{}')
            if ruta == '/api/horari/anomena':
                horaris.anomena(carpeta, x.get('id'), x.get('institut'), x.get('curs'))
                return self._json({'id': x.get('id')})
            return self._json({'id': horaris.crea(
                carpeta, x.get('institut'), x.get('curs'), origen=x.get('origen', ''),
                amb_carrega=x.get('amb_carrega') != 'no')})

        cami = horaris.cami(carpeta, parametres.get('h'))
        with closing(dades.obre(cami)) as db:
            if ruta == '/api/exporta':  # només les files que es veuen a la pantalla
                llista = parametres.get('llista', '')
                excel = exporta.excel(db, llista, json.loads(cos or b'{}').get('claus'))
                return self._descarrega(excel, f'{horaris.nom_descarrega(cami)}_{llista}.xlsx', EXCEL)
            self._json(self._fes(db, cami, ruta, parametres, cos))

    def _fes(self, db, cami, ruta, parametres, cos):
        """Una acció sobre l'horari triat."""
        taula = parametres.get('taula')
        if ruta == '/api/importa' and taula in dades.CAMPS:
            copies.fes(cami, 'importar')
            return importa.importa(db, taula, cos, parametres.get('bloc', ''))
        if ruta == '/api/carrega/importa':
            copies.fes(cami, 'importar')
            return carrega.importa(db, cos)
        if ruta == '/api/grups-hores/importa':
            copies.fes(cami, 'importar')
            return carrega.importa_grups(db, cos)
        if ruta == '/api/carrecs/importa':
            copies.fes(cami, 'importar')
            return carrecs.importa_excel(db, cos)
        if ruta == '/api/desiderates/importa':
            copies.fes(cami, 'importar')
            return desiderates.importa_excel(db, cos)
        x = json.loads(cos or b'{}')
        if ruta == '/api/retoca/opcions':  # només es mira: no canvia res
            return retocs.opcions(db, x.get('bloc'), x.get('ids') or [])
        if ruta == '/api/genera':
            copies.fes(cami, 'generar')
            bloc = None if x.get('tots') else x.get('bloc') or ''
            return genera.genera(db, bloc, bool(x.get('sense_forats', True)))
        feina = {
            '/api/carrega/desa': lambda: carrega.desa(db, x),
            '/api/carrega/esborra': lambda: carrega.esborra(db, x.get('id')),
            '/api/carrecs/desa': lambda: carrecs.desa(db, x),
            '/api/carrecs/esborra': lambda: carrecs.esborra(db, x.get('id')),
            '/api/franja/desa': lambda: carrega.desa_franja(db, x, parametres.get('mode')),
            '/api/franja/esborra': lambda: carrega.esborra_franja(db, x.get('num')),
            '/api/previsio': lambda: carrega.desa_previsio(db, x),
            '/api/regles': lambda: genera.desa_regles(db, x),
            '/api/guardies': lambda: sense_grup.desa_guardies(db, x),
            '/api/retoca/mou': lambda: retocs.mou(db, x.get('bloc'), x.get('ids') or [], x.get('dia'), x.get('franja')),
            '/api/retoca/desfes': lambda: retocs.desfes(db, x.get('bloc')),
            '/api/reunio': lambda: sense_grup.desa_reunio(db, x),
            '/api/reunio-fixa/desa': lambda: sense_grup.desa_fixa(db, x),
            '/api/reunio-fixa/esborra': lambda: sense_grup.esborra_fixa(db, x.get('id')),
            '/api/materia-hores': lambda: genera.desa_vetades(db, x),
            '/api/esbarjo': lambda: genera.desa_esbarjo(db, x),
            '/api/desiderates/desa': lambda: desiderates.desa(db, x),
            '/api/desiderates/esborra': lambda: desiderates.esborra(db, x.get('codi')),
            '/api/desiderates/limit': lambda: desiderates.desa_limit(db, x),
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


def crea(carpeta, port=8767):
    servidor = ThreadingHTTPServer(('127.0.0.1', port), Peticio)
    servidor.carpeta = Path(carpeta)
    # La pantalla es llegeix sencera en engegar: mentre el programa està obert no es barregen versions.
    servidor.pantalla = {ruta: ((ARREL / 'web' / nom).read_bytes(), f'{tipus}; charset=utf-8')
                         for ruta, (nom, tipus) in FITXERS.items()}
    return servidor


def main():
    ap = argparse.ArgumentParser(description='Horaria: creador d\'horaris')
    ap.add_argument('--dades', default=ARREL.parent / 'dades', help='carpeta on es desen els horaris')
    ap.add_argument('--port', type=int, default=8767)
    ap.add_argument('--sense-navegador', action='store_true')
    a = ap.parse_args()
    adreca = f'http://127.0.0.1:{a.port}'
    try:
        servidor = crea(a.dades, a.port)
    except OSError:
        raise SystemExit(f'No es pot obrir {adreca}. Potser Horaria ja està obert.')
    for horari in horaris.llista(servidor.carpeta):
        copies.fes(horaris.cami(servidor.carpeta, horari['id']), 'inici')
    print(f'Horaria funciona a {adreca}  (Ctrl+C per aturar)')
    if not a.sense_navegador:
        webbrowser.open(adreca)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
