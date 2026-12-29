"""Proves d'obrir i tancar el programa."""
import json
import os
import socket
import tempfile
import threading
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
