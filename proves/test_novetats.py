"""Proves de l'avís de versió nova. No es connecten mai a internet."""
import contextlib
import datetime
import json
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from app import novetats


class ProvesNovetats(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.carpeta = Path(temporal.name) / 'dades'
        self.demanat = []
        self.resposta = 'https://github.com/xavigaya/horaria/releases/tag/v99.1.0'

        def urlopen(peticio, timeout):
            self.demanat.append(peticio)
            if isinstance(self.resposta, Exception):
                raise self.resposta
            return contextlib.nullcontext(mock.Mock(url=self.resposta))

        for objecte, nom, valor in ((urllib.request, 'urlopen', urlopen), (novetats, 'VERSIO', '0.13.0')):
            pedac = mock.patch.object(objecte, nom, valor)
            pedac.start()
            self.addCleanup(pedac.stop)

    def nova(self, **k):
        return novetats.estat(self.carpeta, **k)['nova']

    def test_si_no_s_activa_no_es_connecta_mai(self):
        self.assertEqual(novetats.estat(self.carpeta), {'avisa': False, 'comprovat': False, 'nova': ''})
        novetats.activa(self.carpeta, True)
        novetats.activa(self.carpeta, False)
        self.demanat.clear()
        self.assertEqual(self.nova(ara_mateix=True), '')
        self.assertEqual(self.demanat, [])

    def test_ho_mira_una_vegada_al_dia_i_no_envia_res(self):
        self.assertEqual(novetats.activa(self.carpeta, True), {'avisa': True, 'comprovat': True, 'nova': '99.1.0'})
        self.assertEqual((self.nova(), self.nova(), len(self.demanat)), ('99.1.0', '99.1.0', 1))
        [peticio] = self.demanat
        self.assertEqual((peticio.full_url, peticio.data, peticio.headers), (novetats.ADRECA, None, {'User-agent': 'Horaria'}))
        fitxer = self.carpeta / novetats.FITXER
        ahir = (datetime.date.today() - datetime.timedelta(1)).isoformat()
        fitxer.write_text(json.dumps({**json.loads(fitxer.read_text()), 'quan': ahir}))
        self.resposta = 'https://github.com/xavigaya/horaria/releases/tag/v0.13.0'
        self.assertEqual((self.nova(), len(self.demanat)), ('', 2))  # ja és la que hi ha

    def test_si_es_desactiva_mentre_es_mira_queda_desactivat(self):
        novetats.activa(self.carpeta, True)
        with mock.patch.object(novetats, 'ultima', lambda: novetats._desa(self.carpeta, {'avisa': False}) or '99.1.0'):
            novetats.estat(self.carpeta, ara_mateix=True)
        self.assertFalse(novetats.estat(self.carpeta)['avisa'])

    def test_dues_pestanyes_ho_miren_un_sol_cop(self):
        novetats._desa(self.carpeta, {'avisa': True})
        with ThreadPoolExecutor(4) as fils:
            noves = [f.result()['nova'] for f in [fils.submit(novetats.estat, self.carpeta) for _ in range(4)]]
        self.assertEqual((noves, len(self.demanat)), (['99.1.0'] * 4, 1))

    def test_si_es_desactiva_mentre_espera_ja_no_es_connecta(self):
        novetats._desa(self.carpeta, {'avisa': True})
        with ThreadPoolExecutor(1) as fils, novetats._mirant:
            espera = fils.submit(novetats.estat, self.carpeta)
            time.sleep(.2)
            novetats._desa(self.carpeta, {'avisa': False})
            novetats._mirant.release()
            self.assertFalse(espera.result(5)['avisa'])
            novetats._mirant.acquire()
        self.assertEqual(self.demanat, [])

    def test_compara_els_numeros_i_no_les_lletres(self):
        for publicada, esperada in (('0.9.2', ''), ('0.13.0', ''), ('0.13.10', '0.13.10'), ('1.0.0', '1.0.0')):
            self.resposta = f'https://github.com/xavigaya/horaria/releases/tag/v{publicada}'
            self.assertEqual(novetats.activa(self.carpeta, True)['nova'], esperada)

    def test_sense_connexio_no_falla(self):
        for dolenta in (urllib.error.URLError('sense xarxa'), TimeoutError(), 'https://exemple.cat/una-altra-pagina'):
            self.resposta = dolenta
            self.assertEqual(novetats.activa(self.carpeta, True), {'avisa': True, 'comprovat': False, 'nova': ''})
        self.resposta = 'https://github.com/xavigaya/horaria/releases/tag/v99.1.0'
        self.assertEqual(self.nova(), '99.1.0')  # es torna a provar la propera vegada

    def test_un_fitxer_espatllat_es_com_no_tenir_lo(self):
        self.carpeta.mkdir()
        for contingut in ('res', '[]', '{"avisa": "si"}'):
            (self.carpeta / novetats.FITXER).write_text(contingut)
            self.assertEqual(self.nova(), '')
        self.assertEqual(self.demanat, [])


if __name__ == '__main__':
    unittest.main()
