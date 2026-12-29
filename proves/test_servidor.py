"""Proves d'obrir i tancar el programa."""
import json
import os
import socket
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from app import genera, horaris, motor, servidor


class ProvesServidor(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.carpeta = Path(temporal.name)

    def obre(self, carpeta, port=None):
        s, adreca = servidor.engega(carpeta, port)
        if s:
            self.addCleanup(s.server_close)
            s.fil = threading.Thread(target=s.serve_forever, daemon=True)
            s.fil.start()
        return s, adreca

    def tanca(self, adreca, capceleres):
        with urllib.request.urlopen(urllib.request.Request(adreca + '/api/tanca', b'', capceleres)) as r:
            return json.load(r)

    def test_no_s_obre_dues_vegades_amb_les_mateixes_dades(self):
        s, adreca = self.obre(self.carpeta / 'a', 0)
        self.addCleanup(s.shutdown)
        port = s.server_address[1]
        self.assertEqual(self.obre(self.carpeta / 'a', port), (None, adreca))
        with self.assertRaises(SystemExit):  # les dades d'una altra persona no es poden ensenyar
            self.obre(self.carpeta / 'b', port)

    def test_busca_un_port_lliure_si_un_altre_programa_te_el_primer(self):
        with socket.create_server(('127.0.0.1', 0)) as ocupat:
            port = ocupat.getsockname()[1]
            with mock.patch.object(servidor, 'PORT', port), mock.patch.object(servidor, '_obert', return_value=None):
                s, adreca = self.obre(self.carpeta)
        self.addCleanup(s.shutdown)
        self.assertGreater(s.server_address[1], port)
        self.assertTrue(adreca.endswith(str(s.server_address[1])))

    @unittest.skipUnless(motor.troba_fet(), 'no hi ha el FET')
    def test_diu_la_versio_i_el_motor_de_debo(self):
        s, adreca = self.obre(self.carpeta, 0)
        self.addCleanup(s.shutdown)

        def quant_a():
            with urllib.request.urlopen(adreca + '/api/quant-a') as r:
                return json.load(r)

        self.assertRegex(quant_a()['versio'], r'^\d+\.\d+\.\d+$')
        self.assertRegex(quant_a()['motor'], r'^\d+\.\d+')
        with mock.patch.object(motor, 'troba_fet', return_value=None):
            self.assertEqual(quant_a()['motor'], '')
        with mock.patch.object(motor, 'troba_fet', return_value=str(self.carpeta / 'no-hi-es')):
            self.assertEqual(quant_a()['motor'], '')

    def test_es_pot_aturar_una_generacio(self):
        s, adreca = self.obre(self.carpeta, 0)
        self.addCleanup(s.shutdown)
        ident = horaris.crea(self.carpeta, 'Institut Inventat', '2026-2027')
        comencat = threading.Event()

        def genera_lent(db, bloc, sense_forats, segons, control, quantes, confirmats):
            control.fase = genera.SENSE_PREFERENCIES
            comencat.set()
            for _ in range(100):
                control.comprova()
                time.sleep(.05)

        def demana(ruta, cos=None):
            peticio = urllib.request.Request(f'{adreca}{ruta}?h={ident}', cos, {'X-Horaria': '1'})
            try:
                with urllib.request.urlopen(peticio, timeout=10) as r:
                    return json.load(r)
            except urllib.error.HTTPError as e:
                with e:
                    return json.load(e)

        self.assertFalse(demana('/api/generant')['generant'])
        self.assertEqual(demana('/api/genera/atura', b'{}'), {'aturada': False})  # si no se'n fa cap, no passa res
        with mock.patch.object(genera, 'genera', genera_lent), ThreadPoolExecutor(1) as fils:
            generacio = fils.submit(demana, '/api/genera', b'{"tots": true}')
            self.assertTrue(comencat.wait(5))
            self.assertEqual(demana('/api/generant'), {'generant': True, 'fase': 'Buscant un horari', 'segons': 0})
            self.assertIn('generant', demana('/api/proposta', b'{"id": "x"}')['error'])  # el resultat es perdria
            self.assertEqual(demana('/api/genera/atura', b'{}'), {'aturada': True})
            self.assertIn('Has aturat', generacio.result(timeout=5)['error'])
        self.assertFalse(demana('/api/generant')['generant'])

    def test_es_tanca_des_de_la_pantalla(self):
        s, adreca = self.obre(self.carpeta, 0)
        with self.assertRaises(urllib.error.HTTPError):  # una altra pàgina no el pot tancar
            self.tanca(adreca, {})
        s.generant = 1
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.tanca(adreca, {'X-Horaria': '1'})
        self.assertIn('generant', json.load(e.exception)['error'])
        s.generant = 0
        self.assertEqual(self.tanca(adreca, {'X-Horaria': '1'}), {'tancat': True})
        s.fil.join(5)
        self.assertFalse(s.fil.is_alive())

    def test_no_es_genera_dues_vegades_alhora_el_mateix_horari(self):
        s, adreca = self.obre(self.carpeta, 0)
        self.addCleanup(s.shutdown)
        ids = [horaris.crea(self.carpeta, 'Institut Inventat', curs) for curs in ('2026-2027', '2027-2028')]
        comencat, acaba = threading.Semaphore(0), threading.Event()

        def genera_lent(*_):
            comencat.release()
            acaba.wait(10)
            return {}

        def demana(ident):
            peticio = urllib.request.Request(f'{adreca}/api/genera?h={ident}', b'{"tots": true}', {'X-Horaria': '1'})
            try:
                with urllib.request.urlopen(peticio, timeout=10) as r:
                    return r.status, json.load(r)
            except urllib.error.HTTPError as e:
                with e:
                    return e.code, json.load(e)

        self.addCleanup(acaba.set)
        with mock.patch.object(genera, 'genera', genera_lent), ThreadPoolExecutor(4) as fils:
            primera = fils.submit(demana, ids[0])
            self.assertTrue(comencat.acquire(timeout=5))
            segona = fils.submit(demana, ids[0])
            try:
                codi, resposta = segona.result(timeout=5)
            except TimeoutError:
                acaba.set()
                self.fail('la segona generació també ha començat')
            self.assertEqual(codi, 400)
            self.assertIn('Ja s\'està generant', resposta['error'])
            altre = fils.submit(demana, ids[1])  # el d'un altre curs, sí
            self.assertTrue(comencat.acquire(timeout=5))
            with urllib.request.urlopen(f'{adreca}/api/dades?h={ids[0]}', timeout=5) as r:  # i consultar, també
                self.assertEqual(r.status, 200)
            acaba.set()
            self.assertEqual([primera.result()[0], altre.result()[0]], [200, 200])
            self.assertEqual(demana(ids[0])[0], 200)  # quan acaba, es pot tornar a generar
        self.assertEqual(s.generant, 0)

    def test_fa_servir_el_motor_inclos(self):
        nom = 'fet-cl.exe' if os.name == 'nt' else 'fet-cl'
        inclos = self.carpeta / 'fet' / 'bin' / nom
        inclos.parent.mkdir(parents=True)
        inclos.write_text('')
        inclos.chmod(0o755)
        entorn = {k: v for k, v in os.environ.items() if k != 'FET_CL'}
        with mock.patch.object(motor, '__file__', str(self.carpeta / 'app' / 'motor.py')), \
                mock.patch.dict(os.environ, entorn, clear=True):
            self.assertEqual(Path(motor.troba_fet()), inclos)


if __name__ == '__main__':
    unittest.main()
