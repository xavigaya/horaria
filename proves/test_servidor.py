"""Proves d'obrir i tancar el programa."""
import json
import os
import socket
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from app import genera, servidor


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

    def test_fa_servir_el_motor_inclos(self):
        nom = 'fet-cl.exe' if os.name == 'nt' else 'fet-cl'
        motor = self.carpeta / 'fet' / 'bin' / nom
        motor.parent.mkdir(parents=True)
        motor.write_text('')
        motor.chmod(0o755)
        entorn = {k: v for k, v in os.environ.items() if k != 'FET_CL'}
        with mock.patch.object(genera, '__file__', str(self.carpeta / 'app' / 'genera.py')), \
                mock.patch.dict(os.environ, entorn, clear=True):
            self.assertEqual(Path(genera.troba_fet()), motor)


if __name__ == '__main__':
    unittest.main()
