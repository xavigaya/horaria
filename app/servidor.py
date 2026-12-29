"""Servidor local: ensenya la pantalla i respon les seves peticions. Només s'hi accedeix des d'aquest ordinador.

Les peticions sobre un horari porten el paràmetre `h`, que diu de quin institut i curs són.
"""
import argparse
import http.client
import json
import os
import platform
import signal
import sqlite3
import threading
import time
import traceback
import urllib.request
import webbrowser
from contextlib import closing, contextmanager, nullcontext
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import (anterior, carrecs, carrega, copies, dades, desiderates, exporta, genera, horaris, idiomes, ieduca, importa,
               motor, novetats, propostes, registre, regles, retocs, sense_grup, vistes)
from .idiomes import marca, t
from .versio import VERSIO

ARREL = Path(__file__).parent
FITXERS = {
    '/': ('index.html', 'text/html'),
    '/idioma.js': ('idioma.js', 'text/javascript'),
    '/app.js': ('app.js', 'text/javascript'),
    '/taules.js': ('taules.js', 'text/javascript'),
    '/carrega.js': ('carrega.js', 'text/javascript'),
    '/horaris.js': ('horaris.js', 'text/javascript'),
    '/genera.js': ('genera.js', 'text/javascript'),
    '/exporta.js': ('exporta.js', 'text/javascript'),
    '/desiderates.js': ('desiderates.js', 'text/javascript'),
    '/retoca.js': ('retoca.js', 'text/javascript'),
    '/peu.js': ('peu.js', 'text/javascript'),
    '/app.css': ('app.css', 'text/css'),
}
EXCEL = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
MIDA_MAXIMA = 10_000_000
PORT = 8767
PORTS = 10  # si el primer està ocupat per un altre programa, quants se'n proven

# Com s'anomena al registre cada cosa que es pot demanar. Mirar pantalles no s'hi apunta.
ACCIONS = marca({
    '/api/horari/nou': 'Crea un horari', '/api/horari/importa': 'Importa un horari',
    '/api/horari/anomena': 'Canvia l\'institut o el curs', '/api/importa': 'Importa una llista',
    '/api/carrega/importa': 'Importa les assignacions', '/api/grups-hores/importa': 'Importa les hores per grup',
    '/api/carrecs/importa': 'Importa els càrrecs', '/api/desiderates/importa': 'Importa les desiderates',
    '/api/genera': 'Genera l\'horari', '/api/retoca/mou': 'Retoca: mou una classe',
    '/api/retoca/fixa': 'Retoca: fixa una classe', '/api/retoca/solta': 'Retoca: deixa anar una classe fixada',
    '/api/retoca/solta-tot': 'Retoca: deixa anar totes les classes fixades', '/api/anterior': 'Torna a l\'horari anterior',
    '/api/retoca/desfes': 'Retoca: desfà el moviment', '/api/carrega/desa': 'Desa una assignació',
    '/api/carrega/esborra': 'Esborra una assignació', '/api/carrecs/desa': 'Desa un càrrec',
    '/api/carrecs/esborra': 'Esborra un càrrec', '/api/franja/desa': 'Desa una franja',
    '/api/franja/esborra': 'Esborra una franja', '/api/previsio': 'Canvia les hores previstes',
    '/api/regles': 'Canvia les regles del professorat', '/api/guardies': 'Canvia les guàrdies',
    '/api/reunio': 'Canvia una reunió de departament', '/api/reunio-fixa/desa': 'Desa una reunió',
    '/api/reunio-fixa/esborra': 'Esborra una reunió', '/api/materia-hores': 'Canvia les hores d\'una matèria',
    '/api/esbarjo': 'Canvia la regla de l\'esbarjo', '/api/desiderates/desa': 'Desa una desiderata',
    '/api/desiderates/esborra': 'Esborra una desiderata', '/api/desiderates/limit': 'Canvia el límit d\'hores demanades',
    '/api/desa': 'Desa una fitxa', '/api/esborra': 'Esborra una fitxa', '/api/bloc': 'Crea un bloc',
    '/api/esborra-bloc': 'Esborra un bloc', '/api/copia': 'Fa una còpia de seguretat',
    '/api/genera/atura': 'Atura la generació', '/api/proposta': 'Tria una proposta d\'horari',
    '/api/novetats': 'Canvia l\'avís de versió nova',
    '/api/recupera': 'Recupera una còpia', '/api/exporta': 'Descarrega una llista', '/copia': 'Descarrega les dades',
    '/exporta': 'Descarrega en Excel', '/exporta-horari': 'Descarrega l\'horari', '/plantilla': 'Descarrega una plantilla',
    '/exporta-problemes': 'Descarrega els problemes pendents', '/exporta-ieduca': 'Descarrega l\'horari per a iEduca',
    '/api/idioma': 'Canvia l\'idioma', '/api/ieduca': 'Canvia l\'exportació a iEduca', '/api/registre/exporta': 'Descarrega el registre',
})
# El que es mira abans d'esborrar, perquè al registre no hi quedi només un número.
ABANS_D_ESBORRAR = {
    '/api/carrega/esborra': "select coalesce(nullif(g.nom, ''), c.grup), coalesce(nullif(m.nom, ''), c.materia), "
                            'c.profs, c.hores from carrega c left join grups g on g.codi=c.grup '
                            'left join materies m on m.codi=c.materia where c.id=?',
    '/api/carrecs/esborra': 'select codi, nom, hores from carrec where id=?',
    '/api/reunio-fixa/esborra': 'select nom from reunio_fixa where id=?',
}
NOMS_DE_CAMP = marca({
    'materia': 'matèria', 'profs': 'professorat', 'num': 'número', 'sense_forats': 'sense forats',
    'amb_carrega': 'amb càrrega', 'maxim': 'màxim', 'minim': 'mínim', 'limit': 'límit', 'grup': 'grup', 'hores': 'hores',
    'nom': 'nom', 'codi': 'codi', 'dia': 'dia', 'bloc': 'bloc', 'departament': 'departament', 'aula': 'aula',
    'torn': 'torn', 'durada': 'durada', 'docents': 'docents', 'franja': 'franja', 'tots': 'tots', 'curs': 'curs',
    'trimestre': 'trimestre', 'tipus': 'tipus', 'resultat': 'resultat', 'idioma': 'idioma', 'segons': 'segons',
    'taula': 'taula', 'llista': 'llista', 'fitxer': 'fitxer', 'repartiment': 'repartiment', 'alhora': 'alhora',
    'inici': 'inici', 'final': 'final', 'valor': 'valor', 'blocs': 'blocs', 'soltes': 'ja no hi són',
    'quantes': 'propostes demanades', 'propostes': 'propostes fetes', 'avisa': 'avisa',
    'repetides': 'sessions repetides', 'incompleixen': 'desiderates sense complir', 'institut': 'institut', 'origen': 'origen',
})


def _amb_noms(db, camps):
    """Els grups i les matèries d'una petició, pel nom."""
    camps = dict(camps)
    if camps.get('tipus') == 'grup':
        camps['grup'] = camps.pop('codi', None)
    for clau, taula in (('grup', 'grups'), ('materia', 'materies')):
        if camps.get(clau):
            camps[clau] = carrega.noms(db, taula).get(camps[clau], camps[clau])
    return camps


def _detall(camps):
    """Les dades d'una petició, en una línia."""
    if 'lliure_dia' in camps:  # d'una desiderata només s'apunta de qui és
        camps = {'codi': camps.get('codi')}
    parts = []
    for clau, valor in camps.items():
        # «segons» és el del generador, arrodonit: el temps ja s'apunta a part.
        if clau in ('h', 'id', 'ids', 'claus', 'confirmats', 'segons') or valor in (None, '', [], {}):
            continue
        if isinstance(valor, bool):
            valor = t('sí') if valor else t('no')
        elif isinstance(valor, list) and all(isinstance(v, str) for v in valor):
            valor = ', '.join(valor)
        elif isinstance(valor, (list, dict)):
            valor = t('{0} elements', len(valor))
        if clau == 'dia' and str(valor) in [str(i) for i in range(len(regles.DIES))]:
            valor = t(regles.DIES[int(valor)])
        parts.append(f'{t(NOMS_DE_CAMP[clau]) if clau in NOMS_DE_CAMP else clau}: {valor}')
    return ', '.join(parts)


# Com es diu cada vista al nom del fitxer.
VISTES = marca({'grup': 'Grups', 'docent': 'Docents', 'aula': 'Aules', 'guardia': 'Guàrdies'})


def _nom(*parts):
    """El nom d'un Excel per descarregar, en l'idioma triat."""
    return '-'.join(filter(None, map(horaris.pla, parts))) + '.xlsx'


def _temps(segons):
    if segons < 60:
        return f'{segons:.1f} s'.replace('.', ',')
    return f'{int(segons) // 60} min {int(segons) % 60} s'


class Servidor(ThreadingHTTPServer):
    allow_reuse_address = os.name != 'nt'  # a Windows deixaria obrir dos programes al mateix port
    generant = 0  # quants horaris s'estan generant ara

    def __init__(self, *arguments):
        super().__init__(*arguments)
        self._pany = threading.Lock()
        self._generant_ara = {}  # el fitxer de cada un d'aquests horaris, i el control per saber com va i aturar-lo

    @contextmanager
    def genera_un_sol_cop(self, cami):
        """Mentre es genera un horari no se'n pot engegar una altra generació. La resta del programa no s'atura."""
        with self._pany:
            if cami in self._generant_ara:
                raise dades.Error(t('Ja s\'està generant aquest horari. Espera que acabi.'))
            control = self._generant_ara[cami] = motor.Control()
            self.generant += 1
        try:
            yield control
        finally:
            with self._pany:
                del self._generant_ara[cami]
                self.generant -= 1

    def generacio(self, cami):
        """El control de la generació en marxa d'un horari, o None si ara no se'n fa cap."""
        with self._pany:
            return self._generant_ara.get(cami)


class Peticio(BaseHTTPRequestHandler):
    nota = None  # [acció, detall, horari] del que s'apuntarà al registre quan se sàpiga com ha anat

    def log_message(self, *a):
        pass

    def _anota(self, resultat='Fet', missatge=''):
        if self.nota:
            accio, detall, horari = self.nota
            self.nota = None
            registre.anota(self.server.carpeta, accio, ' — '.join(x for x in (detall, missatge) if x), horari,
                           resultat)

    def _apunta(self, ruta, camps=None, cami=None):
        """Prepara la línia del registre d'aquesta petició."""
        if ruta in ACCIONS:
            self.nota = [ACCIONS[ruta], _detall(camps or {}), horaris.etiqueta(cami) if cami else '']

    def _envia(self, codi, cos, tipus, capceleres=()):
        if codi == 200:
            self._anota()  # abans de respondre: qui rep la resposta ja la troba al registre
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
            self._error('Error', '\n'.join(x for x in (str(e), e.detall) if x))
            self._json({'error': str(e)}, 400)
        except Exception as e:  # el que no s'esperava: queda al registre amb el lloc on ha passat
            traceback.print_exc()
            lloc = traceback.extract_tb(e.__traceback__)[-1]
            self._error('Error intern', f'{type(e).__name__}: {e} ({Path(lloc.filename).name}:{lloc.lineno})')
            self._json({'error': t('Ha fallat una cosa inesperada i no s\'ha desat res.')}, 500)

    def _error(self, resultat, missatge):
        self.nota = self.nota or [t('Petició a {0}', urlsplit(self.path).path), '', '']
        self._anota(resultat, missatge)

    def _rebutja(self):
        registre.anota(self.server.carpeta, marca('Petició rebutjada'), self.path, resultat='Error')
        self.nota = None
        self._json({'error': t('Accés no permès.')}, 403)

    def _parametres(self):
        url = urlsplit(self.path)
        return url.path, {k: v[0] for k, v in parse_qs(url.query).items()}

    def do_GET(self):
        if not self._local():
            return self._rebutja()
        self._respon(lambda: self._get(*self._parametres()))

    def _get(self, ruta, parametres):
        if ruta in self.server.pantalla:
            cos, tipus = self.server.pantalla[ruta]
            if ruta == '/idioma.js':
                cos = idiomes.per_a_la_pantalla(self.server.carpeta).encode() + cos
            return self._envia(200, cos, tipus)
        if ruta == '/api/qui':  # per saber si Horaria ja està obert, i amb quines dades
            return self._json({'programa': 'Horaria', 'carpeta': str(self.server.carpeta.resolve())})
        if ruta == '/api/quant-a':
            return self._json({'versio': VERSIO, 'motor': motor.versio(),
                               'sistema': f'{platform.system()} {platform.release()} · Python {platform.python_version()}'})
        if ruta == '/api/novetats':
            return self._json(novetats.estat(self.server.carpeta))
        if ruta == '/api/horaris':
            bons, malmesos = horaris.tots(self.server.carpeta)
            return self._json(bons + malmesos)
        if ruta == '/api/registre':
            return self._json({'files': registre.llegeix(self.server.carpeta)})
        if ruta == '/plantilla':
            self._apunta(ruta, parametres)
            taula = parametres.get('taula')
            if taula == 'carrega':
                return self._descarrega(carrega.plantilla(), _nom(t('Plantilla'), t('Càrrega')), EXCEL)
            if taula == 'hores-grups':
                return self._descarrega(carrega.plantilla_grups(), _nom(t('Plantilla'), t('Hores per grup')), EXCEL)
            if taula == 'carrecs':
                return self._descarrega(carrecs.plantilla(), _nom(t('Plantilla'), t('Càrrecs')), EXCEL)
            if taula in dades.CAMPS:
                return self._descarrega(importa.plantilla(taula), _nom(t('Plantilla'), t(importa.LLISTES[taula])), EXCEL)
        if ruta not in ('/api/dades', '/api/carrega', '/api/copies', '/api/genera', '/api/graella',
                        '/api/desiderates', '/api/retoca', '/api/ieduca', '/api/copia-fora', '/api/generant', '/api/propostes', '/api/propostes/retocats',
                        '/exporta-ieduca',
                        '/copia', '/exporta', '/exporta-horari', '/exporta-problemes'):
            return self._json({'error': t('No existeix.')}, 404)

        cami = horaris.cami(self.server.carpeta, parametres.get('h'))
        if not ruta.startswith('/api/'):  # de les consultes, només s'apunten les descàrregues
            self._apunta(ruta, parametres, cami)
        if ruta == '/api/copies':
            return self._json(copies.estat(cami))
        if ruta == '/api/generant':
            control = self.server.generacio(cami)
            fase = t(control.fase) if control and control.fase else ''
            if fase and control.proposta:
                fase = t('Proposta {0} de {1}: {2}', *control.proposta, fase)
            return self._json({'generant': bool(control), 'fase': fase,
                               'segons': int(time.monotonic() - control.inici) if control else 0})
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
                return self._json(vistes.estat(db, bloc))
            if ruta == '/api/graella':
                return self._json(vistes.graella(db, bloc, vista, codi))
            if ruta == '/exporta-horari':
                nom = f'{horaris.nom_descarrega(cami)}_{_nom(t("Horari"), t(VISTES[vista]) if vista in VISTES else "")}'
                return self._descarrega(exporta.horari(db, bloc, vista, codi), nom, EXCEL)
            if ruta == '/api/ieduca':
                return self._json(ieduca.estat(db))
            if ruta == '/exporta-ieduca':
                return self._descarrega(ieduca.excel(db), f'{horaris.nom_descarrega(cami)}_ieduca.xlsx', EXCEL)
            if ruta == '/exporta-problemes':
                nom = f'{horaris.nom_descarrega(cami)}_{_nom(t("Problemes pendents"))}'
                return self._descarrega(exporta.problemes(db, bloc), nom, EXCEL)
            if ruta == '/api/propostes/retocats':  # sense bloc, de tots
                return self._json(propostes.retocats(db, parametres.get('bloc') or None))
            if ruta == '/api/propostes':
                return self._json(propostes.llista(db, parametres.get('bloc', ''), genera.empremta))
            if ruta == '/api/copia-fora':
                return self._json(copies.copia_fora(cami, db))
            contingut = db.serialize()
            if ruta == '/copia':
                self._descarrega(contingut, f'{horaris.nom_copia(cami)}.db', 'application/octet-stream')
                return copies.anota_descarrega(cami, contingut)
            llista = parametres.get('llista', '')
            cos = exporta.excel(db, llista)
            nom = horaris.nom_copia(cami) if llista == 'tot' else horaris.nom_descarrega(cami)
            self._descarrega(cos, f'{nom}_{_nom(t(exporta.FULLS.get(llista, "Tot")))}', EXCEL)
            if llista == 'tot':  # amb aquest Excel també es pot refer tot l'horari
                copies.anota_descarrega(cami, contingut)

    def do_POST(self):
        # La capçalera X-Horaria impedeix que una altra pàgina oberta al navegador canviï les dades.
        if not self._local() or self.headers.get('X-Horaria') != '1':
            return self._rebutja()
        self._respon(self._post)

    def _post(self):
        ruta, parametres = self._parametres()
        self._apunta(ruta, parametres)
        mida = int(self.headers.get('Content-Length') or 0)
        if mida > MIDA_MAXIMA:
            raise dades.Error(t('El fitxer és massa gran.'))
        cos = self.rfile.read(mida)
        carpeta = self.server.carpeta

        if ruta == '/api/tanca':
            if self.server.generant:
                raise dades.Error(t('S\'està generant un horari. Espera que acabi, o atura\'l, per '
                                    'tancar el programa.'))
            self._json({'tancat': True})
            # Des d'un altre fil: el servidor no es pot aturar mentre espera aquesta resposta.
            return threading.Thread(target=self.server.shutdown).start()
        if ruta == '/api/novetats':
            x = json.loads(cos or b'{}')
            self._apunta(ruta, x)
            return self._json(novetats.activa(carpeta, x.get('avisa') is True))
        if ruta == '/api/idioma':
            x = json.loads(cos or b'{}')
            self._apunta(ruta, x)
            idiomes.tria(carpeta, x.get('idioma'))
            return self._json({})
        if ruta == '/api/registre/exporta':
            excel = registre.excel(carpeta, json.loads(cos or b'{}').get('claus'))
            return self._descarrega(excel, _nom(t('Registre'), 'Horaria'), EXCEL)
        if ruta == '/api/horari/importa':
            self._apunta(ruta, {k: v for k, v in parametres.items() if k not in ('h', 'sencer')})
            if parametres.get('sencer'):
                resultat = horaris.importa(carpeta, cos, parametres.get('institut'), parametres.get('curs'))
                if 'cal_nom' in resultat:
                    self.nota = None  # encara no s'ha importat res: abans se'n demana el nom
                return self._json(resultat)
            return self._json({'id': horaris.crea(
                carpeta, parametres.get('institut'), parametres.get('curs'),
                contingut=cos, amb_carrega=parametres.get('amb_carrega') != 'no')})
        if ruta in ('/api/horari/nou', '/api/horari/anomena'):
            x = json.loads(cos or b'{}')
            self._apunta(ruta, x)
            if ruta == '/api/horari/anomena':
                horaris.anomena(carpeta, x.get('id'), x.get('institut'), x.get('curs'))
                return self._json({'id': x.get('id')})
            return self._json({'id': horaris.crea(
                carpeta, x.get('institut'), x.get('curs'), origen=x.get('origen', ''),
                amb_carrega=x.get('amb_carrega') != 'no')})

        cami = horaris.cami(carpeta, parametres.get('h'))
        self._apunta(ruta, parametres, cami)
        if ruta == '/api/recupera':  # sense obrir les dades d'ara: potser són les que estan malament
            x = json.loads(cos or b'{}')
            self.nota[1] = _detall(x)
            copies.recupera(cami, x.get('nom'))
            return self._json({})
        if ruta == '/api/genera/atura':
            control = self.server.generacio(cami)
            aturada = bool(control and control.atura())
            if not aturada:
                self.nota = None  # ja havia acabat
            return self._json({'aturada': aturada})
        with closing(dades.obre(cami)) as db:
            if ruta == '/api/exporta':  # només les files que es veuen a la pantalla
                llista = parametres.get('llista', '')
                excel = exporta.excel(db, llista, json.loads(cos or b'{}').get('claus'))
                return self._descarrega(excel, f'{horaris.nom_descarrega(cami)}_{_nom(t(exporta.FULLS.get(llista, "Tot")))}', EXCEL)
            with self.server.genera_un_sol_cop(cami) if ruta == '/api/genera' else nullcontext() as control:
                resultat = self._fes(db, cami, ruta, parametres, cos, control)
            if self.nota:  # el que s'ha importat o generat
                self.nota[1] = ' — '.join(x for x in (self.nota[1], _detall(resultat)) if x)
            self._json(resultat)

    def _fes(self, db, cami, ruta, parametres, cos, control=None):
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
        if self.nota:
            detall = _detall(_amb_noms(db, {**{k: v for k, v in parametres.items() if k != 'h'}, **x}))
            if ruta in ABANS_D_ESBORRAR:
                fila = db.execute(ABANS_D_ESBORRAR[ruta], (x.get('id'),)).fetchone()
                detall = ' · '.join(str(v) for v in fila or () if v != '')
            self.nota[1] = detall
        bloc, ids = x.get('bloc'), x.get('ids') or []
        retoc = {  # expliquen ells mateixos què s'ha fet
            '/api/retoca/mou': lambda: retocs.mou(db, bloc, ids, x.get('dia'), x.get('franja')),
            '/api/retoca/desfes': lambda: retocs.desfes(db, bloc),
            '/api/retoca/fixa': lambda: retocs.fixa(db, bloc, ids, True),
            '/api/retoca/solta': lambda: retocs.fixa(db, bloc, ids, False),
            '/api/retoca/solta-tot': lambda: retocs.deixa_anar(db, bloc),
        }.get(ruta)
        if retoc:
            copies.fes(cami, 'canviar')
            fet = retoc()
            if self.nota:
                self.nota[1] = fet
            return {}
        if ruta == '/api/anterior':
            copies.fes(cami, 'canviar')
            return anterior.torna(db, x.get('clau'))
        if ruta == '/api/proposta':
            if self.server.generacio(cami):
                raise dades.Error(t('Ara s\'està generant aquest horari. Espera que acabi, o atura-ho, i torna-ho a provar.'))
            copies.fes(cami, 'canviar')
            return propostes.tria(db, x.get('id'), x.get('clau'), genera.empremta)
        if ruta == '/api/genera':
            inici = time.monotonic()
            try:
                copies.fes(cami, 'generar')
                bloc = None if x.get('tots') else x.get('bloc') or ''
                return genera.genera(db, bloc, bool(x.get('sense_forats', True)), genera.SEGONS, control,
                                     x.get('quantes', 1), x.get('confirmats') or ())
            finally:  # tant si surt l'horari com si no
                if self.nota:
                    self.nota[1] += t(', temps: {0}', _temps(time.monotonic() - inici))
        feina = {
            '/api/carrega/desa': lambda: carrega.desa(db, x),
            '/api/carrega/esborra': lambda: carrega.esborra(db, x.get('id')),
            '/api/carrecs/desa': lambda: carrecs.desa(db, x),
            '/api/carrecs/esborra': lambda: carrecs.esborra(db, x.get('id')),
            '/api/franja/desa': lambda: carrega.desa_franja(db, x, parametres.get('mode')),
            '/api/franja/esborra': lambda: carrega.esborra_franja(db, x.get('num')),
            '/api/previsio': lambda: carrega.desa_previsio(db, x),
            '/api/regles': lambda: regles.desa_regles(db, x),
            '/api/guardies': lambda: sense_grup.desa_guardies(db, x),
            '/api/reunio': lambda: sense_grup.desa_reunio(db, x),
            '/api/reunio-fixa/desa': lambda: sense_grup.desa_fixa(db, x),
            '/api/reunio-fixa/esborra': lambda: sense_grup.esborra_fixa(db, x.get('id')),
            '/api/materia-hores': lambda: regles.desa_vetades(db, x),
            '/api/ieduca': lambda: ieduca.desa(db, x),
            '/api/esbarjo': lambda: regles.desa_esbarjo(db, x),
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
        else:
            raise dades.Error(t('Acció desconeguda.'))
        return {}


def crea(carpeta, port=8767):
    servidor = Servidor(('127.0.0.1', port), Peticio)
    servidor.carpeta = Path(carpeta)
    idiomes.posa(idiomes.triat(carpeta))
    # La pantalla es llegeix sencera en engegar: mentre el programa està obert no es barregen versions.
    servidor.pantalla = {ruta: ((ARREL / 'web' / nom).read_bytes(), f'{tipus}; charset=utf-8')
                         for ruta, (nom, tipus) in FITXERS.items()}
    return servidor


def _obert(port):
    """La carpeta de dades de l'Horaria que ja funciona en aquest port, o None si no n'hi ha cap."""
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                f'http://127.0.0.1:{port}/api/qui', timeout=2) as resposta:
            qui = json.load(resposta)
        return qui['carpeta'] if qui['programa'] == 'Horaria' else None
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
        return None


def engega(carpeta, port=None):
    """Retorna (servidor, adreça). El servidor és None si Horaria ja està obert amb aquestes mateixes dades.

    Sense dir el port, se'n busca un de lliure: potser l'habitual el fa servir un altre programa o una altra persona.
    """
    ports = [port] if port is not None else range(PORT, PORT + PORTS)
    for p in ports:
        try:
            servidor = crea(carpeta, p)
        except OSError:  # ocupat: per Horaria o per un altre programa
            if _obert(p) == str(Path(carpeta).resolve()):
                return None, f'http://127.0.0.1:{p}'
            continue
        return servidor, f'http://127.0.0.1:{servidor.server_address[1]}'
    raise SystemExit(t('No es pot obrir Horaria: el port {0} està ocupat per un altre programa.', ports[0]))


def _atura(*_):
    raise KeyboardInterrupt


def _copies_d_inici(carpeta):
    """Una còpia de cada horari en engegar. Cap problema amb les còpies no ha d'impedir obrir el programa."""
    for horari in horaris.llista(carpeta):
        cami = horaris.cami(carpeta, horari['id'])
        try:
            copies.fes(cami, 'inici')
            malmeses = [c['nom'] for c in copies.estat(cami) if c['malmesa']]
        except (sqlite3.Error, OSError) as e:
            registre.anota(carpeta, marca('No s\'ha pogut fer la còpia de seguretat'), f'{type(e).__name__}: {e}',
                           horaris.etiqueta(cami), 'Error')
            continue
        for nom in malmeses:
            registre.anota(carpeta, marca('Còpia de seguretat malmesa'), nom, horaris.etiqueta(cami), 'Error')


def main():
    ap = argparse.ArgumentParser(description='Horaria: creador d\'horaris')
    ap.add_argument('--dades', default=ARREL.parent / 'dades', help='carpeta on es desen els horaris')
    ap.add_argument('--port', type=int, help=f'per defecte, el primer lliure a partir del {PORT}')
    ap.add_argument('--sense-navegador', action='store_true')
    a = ap.parse_args()
    idiomes.posa(idiomes.triat(a.dades))
    servidor, adreca = engega(a.dades, a.port)
    if not servidor:
        print(t('Horaria ja està obert a {0}', adreca))
        if not a.sense_navegador:
            webbrowser.open(adreca)
        return
    _copies_d_inici(servidor.carpeta)
    print(t('Horaria funciona a {0}  (Ctrl+C per aturar)', adreca), flush=True)
    registre.anota(servidor.carpeta, marca('Engega el programa'), adreca)
    signal.signal(signal.SIGTERM, _atura)  # que també quedi apuntat quan s'atura sense Ctrl+C
    if not a.sense_navegador:
        webbrowser.open(adreca)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
    registre.anota(servidor.carpeta, marca('Atura el programa'))
