"""Proves del registre del programa, amb dades inventades."""
import io
import json
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import closing

import openpyxl

from test_horaris import AmbHorari

from app import carrega, dades, genera, idiomes, registre, servidor


class ProvesRegistre(AmbHorari):
    def setUp(self):
        super().setUp()
        self.servidor = servidor.crea(self.arrel, port=0)
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()
        self.adreca = f'http://127.0.0.1:{self.servidor.server_address[1]}'

    def tearDown(self):
        self.servidor.shutdown()
        self.servidor.server_close()
        super().tearDown()

    def demana(self, cami, cos=None, capceleres=None):
        peticio = urllib.request.Request(self.adreca + cami, data=cos,
                                         headers={'X-Horaria': '1'} if capceleres is None else capceleres)
        with urllib.request.urlopen(peticio) as resposta:
            return resposta.read()

    def envia(self, ruta, **cos):
        return self.demana(f'{ruta}?h=prova', json.dumps(cos).encode())

    def linies(self):
        """[acció, detall, horari, resultat], de la més nova a la més antiga."""
        return [[accio, detall, horari, resultat]
                for _, _, horari, accio, detall, resultat in registre.llegeix(self.arrel)]

    def test_s_apunta_el_que_es_fa_i_no_el_que_nomes_es_mira(self):
        self.demana('/api/dades?h=prova')
        self.demana('/api/carrega?h=prova')
        self.demana('/api/genera?h=prova&bloc=ESO%20i%20Batxillerat')  # la mateixa adreça que generar
        self.assertEqual(self.linies(), [])
        self.envia('/api/bloc', nom='CF Nous')
        self.demana('/exporta?h=prova&llista=tot')
        nom = 'Institut Inventat · 2026-2027'
        self.assertEqual(self.linies(), [['Descarrega en Excel', 'llista: tot', nom, 'Fet'],
                                         ['Crea un bloc', 'nom: CF Nous', nom, 'Fet']])

    def test_surt_en_l_idioma_triat_tambe_el_que_ja_hi_havia(self):
        self.addCleanup(idiomes.posa, 'ca')
        self.envia('/api/bloc', nom='CF Nous')
        self.envia('/api/idioma', idioma='en')
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.envia('/api/bloc', nom='')
        self.assertEqual(json.load(error.exception)['error'], 'Enter the block\'s name.')
        self.assertEqual([(accio, resultat) for accio, _, _, resultat in self.linies()],
                         [('Creates a block', 'Error'), ('Changes the language', 'Done'), ('Creates a block', 'Done')])
        # Al fitxer, sempre en català: així es pot llegir en qualsevol idioma.
        self.assertIn('"Crea un bloc"', (self.arrel / registre.FITXER).read_text(encoding='utf-8'))
        idiomes.posa('ca')
        self.assertEqual(self.linies()[0][0], 'Crea un bloc')

    def test_els_errors_hi_queden_amb_el_motiu(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.envia('/api/bloc', nom='')
        accio, detall, _, resultat = self.linies()[0]
        self.assertEqual((accio, resultat), ('Crea un bloc', 'Error'))
        self.assertTrue(detall)

    def test_un_error_inesperat_diu_on_ha_passat(self):
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.demana('/api/bloc?h=prova', b'aixo no es json')
        self.assertEqual(error.exception.code, 500)
        accio, detall, _, resultat = self.linies()[0]
        self.assertEqual(resultat, 'Error intern')
        self.assertIn('JSONDecodeError', detall)

    @unittest.skipUnless(genera.troba_fet(), 'no hi ha el FET')
    def test_de_cada_generacio_hi_queda_el_temps_i_el_motiu_detallat(self):
        envia = lambda: self.envia('/api/genera', bloc='ESO i Batxillerat', sense_forats=True)
        envia()
        accio, detall, _, resultat = self.linies()[0]
        self.assertEqual((accio, resultat), ('Genera l\'horari', 'Fet'))
        self.assertRegex(detall, r'temps: \d+,\d s')
        self.assertNotIn('segons', detall)
        with closing(dades.obre(self.arrel / 'prova.db')) as db:
            with db:
                dades.desa(db, 'grups', {'codi': '1B', 'bloc': 'ESO i Batxillerat'}, 'nova')
            for grup in ('1A', '1B'):  # 32 hores a la mateixa aula, i al matí n'hi caben 30
                carrega.desa(db, {'grup': grup, 'materia': 'MAT', 'profs': '', 'hores': '16', 'aula': 'A1'})
                carrega.desa_previsio(db, {'tipus': 'grup', 'codi': grup, 'torn': 'mati', 'primera': '0'})
        with self.assertRaises(urllib.error.HTTPError):
            envia()
        accio, detall, _, resultat = self.linies()[0]
        self.assertEqual((accio, resultat), ('Genera l\'horari', 'Error'))
        self.assertRegex(detall, r'temps: \d+,\d s')
        self.assertIn('L\'aula A1 necessita', detall)
        self.assertIn('\nAula A1: ', detall)

    def test_en_esborrar_hi_queda_que_era_i_no_un_numero(self):
        self.envia('/api/carrega/esborra', id=1)
        self.assertEqual(self.linies()[0][:2], ['Esborra una assignació', '1A · MAT · P001 · 3'])

    def test_d_una_desiderata_nomes_s_apunta_de_qui_es(self):
        for obligatories in ({'obliga_hores': True}, {}):  # la pantalla no envia les caselles sense marcar
            self.envia('/api/desiderates/desa', codi='P001', hores=[[0, 1]], lliure_dia='4', **obligatories)
            self.assertEqual(self.linies()[0][:2], ['Desa una desiderata', 'codi: P001'])

    def test_una_peticio_de_fora_queda_apuntada(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.demana('/api/bloc?h=prova', b'{}', capceleres={})
        self.assertEqual(self.linies()[0][0], 'Petició rebutjada')

    def test_es_pot_veure_i_descarregar(self):
        self.envia('/api/bloc', nom='CF Nous')
        files = json.loads(self.demana('/api/registre'))['files']
        self.assertEqual(files[0][3], 'Crea un bloc')
        excel = self.demana('/api/registre/exporta', json.dumps({'claus': [files[0][0]]}).encode())
        full = openpyxl.load_workbook(io.BytesIO(excel))['Registre']
        self.assertEqual([c.value for c in full[1]], list(registre.TITOLS))
        self.assertEqual(full[2][2].value, 'Crea un bloc')
        self.assertEqual(self.linies()[0][0], 'Descarrega el registre')

    def test_una_linia_espatllada_no_fa_perdre_les_altres(self):
        registre.anota(self.arrel, 'Primera')
        with open(self.arrel / registre.FITXER, 'a', encoding='utf-8') as fitxer:
            fitxer.write('["a mig\n')
        registre.anota(self.arrel, 'Segona')
        self.assertEqual([x[0] for x in self.linies()], ['Segona', 'Primera'])


if __name__ == '__main__':
    unittest.main()
