"""Proves de les còpies de seguretat i de l'edició, amb dades inventades."""
import json
import threading
import urllib.request
import unittest

from test_dades import Base

from app import copies, dades, importa, servidor


class ProvesEdicio(Base):
    def test_afegir_un_codi_repetit_dona_error(self):
        dades.desa(self.db, 'grups', {'codi': '1A', 'bloc': 'ESO i Batxillerat'}, 'nova')
        with self.assertRaisesRegex(dades.Error, 'ESO i Batxillerat'):
            dades.desa(self.db, 'grups', {'codi': '1A', 'bloc': 'ESO i Batxillerat'}, 'nova')

    def test_editar_permet_buidar_un_camp(self):
        dades.desa(self.db, 'aules', {'codi': 'A01', 'nom': 'Aula 1'}, 'nova')
        dades.desa(self.db, 'aules', {'codi': 'A01', 'nom': ''}, 'edita')
        self.assertEqual(dades.tot(self.db)['aules'], [{'codi': 'A01', 'nom': ''}])

    def test_llistat_amb_accents_de_windows(self):
        html = '<table><tr><th>Codi</th><th>Nom</th></tr><tr><td>A1</td><td>Música</td></tr></table>'
        importa.importa(self.db, 'aules', html.encode('cp1252'))
        self.assertEqual(dades.tot(self.db)['aules'][0]['nom'], 'Música')


class ProvesCopies(Base):
    def aula(self, codi):
        with self.db:
            dades.desa(self.db, 'aules', {'codi': codi}, 'nova')

    def aules(self):
        return [a['codi'] for a in dades.tot(self.db)['aules']]

    def test_recuperar_torna_enrere_i_tambe_desa_l_estat_actual(self):
        self.aula('A1')
        nom = copies.fes(self.cami, 'manual')
        self.aula('A2')
        copies.recupera(self.cami, nom)
        self.assertEqual(self.aules(), ['A1'])
        ultima = copies.llista(self.cami)[0]
        self.assertEqual(ultima['motiu'], 'recuperar')
        copies.recupera(self.cami, ultima['nom'])
        self.assertEqual(self.aules(), ['A1', 'A2'])

    def test_no_repeteix_copies_iguals(self):
        self.assertIsNotNone(copies.fes(self.cami, 'inici'))
        self.assertIsNone(copies.fes(self.cami, 'inici'))

    def test_esborrats_seguits_fan_una_sola_copia(self):
        self.aula('A1')
        self.assertIsNotNone(copies.fes(self.cami, 'canviar'))
        self.aula('A2')
        self.assertIsNone(copies.fes(self.cami, 'canviar'))

    def test_les_fetes_a_ma_no_es_retiren(self):
        manual = copies.fes(self.cami, 'manual')
        for i in range(copies.MAXIM_AUTOMATIQUES + 3):
            self.aula(f'A{i}')
            copies.fes(self.cami, 'importar')
        noms = [c['nom'] for c in copies.llista(self.cami)]
        self.assertIn(manual, noms)
        self.assertEqual(len(noms), copies.MAXIM_AUTOMATIQUES + 1)

    def test_nomes_recupera_copies_de_la_llista(self):
        with self.assertRaises(dades.Error):
            copies.recupera(self.cami, '../prova.db')


class ProvesServidorCopies(Base):
    def setUp(self):
        super().setUp()
        self.servidor = servidor.crea(self.cami.parent, port=0)
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()
        self.adreca = f'http://127.0.0.1:{self.servidor.server_address[1]}'

    def tearDown(self):
        self.servidor.shutdown()
        self.servidor.server_close()
        super().tearDown()

    def envia(self, cami, cos):
        peticio = urllib.request.Request(self.adreca + cami, data=json.dumps(cos).encode(), headers={'X-Horaria': '1'})
        with urllib.request.urlopen(peticio) as resposta:
            return json.load(resposta)

    def llegeix(self, cami):
        with urllib.request.urlopen(self.adreca + cami) as resposta:
            return resposta.read()

    def test_esborrar_fa_copia_i_es_pot_recuperar(self):
        self.envia('/api/desa?h=prova&taula=aules&mode=nova', {'codi': 'A1'})
        self.envia('/api/esborra?h=prova&taula=aules', {'codi': 'A1'})
        [copia] = json.loads(self.llegeix('/api/copies?h=prova'))
        self.envia('/api/recupera?h=prova', {'nom': copia['nom']})
        self.assertEqual(json.loads(self.llegeix('/api/dades?h=prova'))['aules'][0]['codi'], 'A1')

    def test_descarregar_les_dades(self):
        self.assertTrue(self.llegeix('/copia?h=prova').startswith(b'SQLite format 3'))


if __name__ == '__main__':
    unittest.main()
