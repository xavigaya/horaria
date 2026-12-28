"""Proves dels horaris per institut i curs, de les descàrregues i de les plantilles, amb dades inventades."""
import io
import json
import re
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

import openpyxl

from test_dades import Base

from app import carrecs, carrega, copies, dades, exporta, horaris, importa, servidor

BLOC = 'ESO i Batxillerat'


class AmbHorari(Base):
    def setUp(self):
        super().setUp()
        self.arrel = self.cami.parent
        horaris.anomena(self.arrel, 'prova', 'Institut Inventat', '2026-2027')
        with self.db:
            for taula, fila in (('grups', {'codi': '1A', 'bloc': BLOC}), ('materies', {'codi': 'MAT', 'bloc': BLOC}),
                                ('professorat', {'codi': 'P001', 'departament': 'Mates'})):
                dades.desa(self.db, taula, fila, 'nova')
            dades.desa(self.db, 'aules', {'codi': 'A1', 'nom': '=1+1'}, 'nova')
        dades.afegeix_bloc(self.db, 'CF Inventats')
        carrega.desa(self.db, {'grup': '1A', 'materia': 'MAT', 'profs': 'P001', 'hores': '3', 'repartiment': '2+1'})
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': '1A', 'hores': '30', 'torn': 'tot',
                                        'desde': '2', 'fins': '9', 'primera': '0'})
        with self.db:
            dades.desa(self.db, 'grups', {'codi': '1AA', 'bloc': BLOC}, 'nova')
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': '1AA', 'torn': 'mati', 'origens': '1A'})
        carrega.desa_previsio(self.db, {'tipus': 'docent', 'codi': 'P001', 'hores': '12'})
        carrega.esborra_franja(self.db, 12)
        carrecs.desa(self.db, {'codi': 'P001', 'nom': 'Tutoria', 'hores': '1', 'tipus': 'lectiva'})

    def resum(self, ident):
        db = dades.obre(horaris.cami(self.arrel, ident))
        try:
            return dades.tot(db), carrega.tot(db)
        finally:
            db.close()


class ProvesHoraris(AmbHorari):
    def test_copiar_el_curs_anterior_no_toca_l_original(self):
        nou = horaris.crea(self.arrel, 'Institut Inventat', '2027-2028', origen='prova')
        self.assertEqual(nou, 'institut-inventat_2027-2028')
        self.assertEqual(self.resum(nou), self.resum('prova'))
        self.assertEqual([h['curs'] for h in horaris.llista(self.arrel)], ['2027-2028', '2026-2027'])

    def test_copiar_nomes_les_dades(self):
        nou = horaris.crea(self.arrel, 'Institut Inventat', '2027-2028', origen='prova', amb_carrega=False)
        llistes, feina = self.resum(nou)
        self.assertEqual((len(llistes['materies']), feina['assignacions'], feina['carrecs']), (1, [], []))

    def test_un_horari_de_zero_es_buit(self):
        llistes, feina = self.resum(horaris.crea(self.arrel, 'Altre', '2027-2028'))
        self.assertEqual((llistes['blocs'], llistes['grups'], len(feina['franges'])), ([], [], 16))

    def test_la_descarrega_completa_reconstrueix_l_horari(self):
        # Amb noms diferents dels codis: les columnes de noms no han de confondre la importació.
        with self.db:
            self.db.execute("update grups set nom='Primer A'")
            self.db.execute("update materies set nom='Matemàtiques'")
        fitxer = exporta.excel(self.db, 'tot')
        nou = horaris.crea(self.arrel, 'Institut Inventat', '2027-2028', contingut=fitxer)
        self.assertEqual(self.resum(nou), self.resum('prova'))

    def test_tambe_es_pot_partir_del_fitxer_de_dades(self):
        nou = horaris.crea(self.arrel, 'Institut Inventat', '2027-2028', contingut=self.cami.read_bytes())
        self.assertEqual(self.resum(nou), self.resum('prova'))

    def test_importar_un_horari_sencer_conserva_el_que_s_ha_generat(self):
        with self.db:
            self.db.execute("insert into sessio(bloc, dia, franja, grup, materia, profs, aula) "
                            "values(?, 0, 1, '1A', 'MAT', 'P001', 'A1')", (BLOC,))
            self.db.execute('insert into generat(bloc, quan, sense_forats, empremta, retocat) values(?,?,1,?,1)',
                            (BLOC, 'ara', ''))
            self.db.execute("insert into carrec_fix(codi, nom, dia, franja, bloc) values('P001', 'Tutoria', 1, 2, ?)", (BLOC,))
        fitxer = self.cami.read_bytes()
        r = horaris.importa(self.arrel, fitxer)  # ja n'hi ha un amb aquest nom
        self.assertIn('Ja hi ha un horari', r['cal_nom'])
        self.assertEqual((r['institut'], len(horaris.llista(self.arrel))), ('Institut Inventat', 1))
        with tempfile.TemporaryDirectory() as altre:  # un altre ordinador
            r = horaris.importa(Path(altre), fitxer)
            self.assertTrue(r['generat'])
            db = dades.obre(horaris.cami(Path(altre), r['id']))
            try:
                self.assertEqual([list(db.iterdump())], [list(self.db.iterdump())])
            finally:
                db.close()
            r = horaris.importa(Path(altre), exporta.excel(self.db, 'tot'))
            self.assertEqual(r['institut'], '')  # l'Excel no porta el nom
            r = horaris.importa(Path(altre), exporta.excel(self.db, 'tot'), 'Altre', '2030-2031')
            self.assertFalse(r['generat'])
            with self.assertRaises(dades.Error):
                horaris.importa(Path(altre), b'res')
            self.assertEqual(len(list(Path(altre).iterdir())), 2)

    def test_un_fitxer_copiat_a_la_carpeta_surt_a_la_llista(self):
        (self.arrel / 'horari (1).db').write_bytes(self.cami.read_bytes())
        self.assertIn('horari (1)', [h['id'] for h in horaris.llista(self.arrel)])
        for dolent in ('../prova', '..', '.prova', 'a/b', 'a\\b', 'prova\n'):
            with self.assertRaises(dades.Error):
                horaris.cami(self.arrel, dolent)

    def test_un_fitxer_dolent_no_deixa_res_a_mig_fer(self):
        for contingut in (b'res', importa.plantilla('aules')):
            with self.assertRaises(dades.Error):
                horaris.crea(self.arrel, 'Altre', '2027-2028', contingut=contingut)
        self.assertEqual([h['id'] for h in horaris.llista(self.arrel)], ['prova'])

    def test_institut_i_curs_obligatoris_i_sense_repetir(self):
        for institut, curs in (('', '2027-2028'), ('X', '2027'), ('X', '2027-2029'),
                               ('institut  inventat', '2026-2027')):
            with self.assertRaises(dades.Error):
                horaris.crea(self.arrel, institut, curs)

    def test_no_es_surt_de_la_carpeta(self):
        with self.assertRaises(dades.Error):
            horaris.cami(self.arrel, '../prova')

    def test_recuperar_una_copia_antiga_no_perd_el_nom(self):
        nom = copies.fes(self.cami, 'manual')
        horaris.anomena(self.arrel, 'prova', 'Nom Nou', '2026-2027')
        copies.recupera(self.cami, nom)
        self.assertEqual(horaris.llista(self.arrel)[0]['institut'], 'Nom Nou')


class ProvesDescarregues(AmbHorari):
    def llibre(self, llista):
        return openpyxl.load_workbook(io.BytesIO(exporta.excel(self.db, llista)))

    def test_cada_llista_porta_les_dades_actuals(self):
        for llista, nom in exporta.FULLS.items():
            llibre = self.llibre(llista)
            self.assertEqual(llibre.sheetnames, [nom])
            self.assertGreater(llibre.active.max_row, 1, llista)

    def test_amb_claus_nomes_baixa_aquestes_files_i_en_aquest_ordre(self):
        for codi in ('A2', 'A3'):
            with self.db:
                dades.desa(self.db, 'aules', {'codi': codi}, 'nova')
        ident = carrega.assignacions(self.db)[0]['id']
        for llista, claus, esperat in (('aules', ['A3', 'A1', 'no-hi-es'], ['A3', 'A1']),
                                       ('assignacions', [ident], ['1A']), ('franges', [2, 1], [2, 1]),
                                       ('aules', [], [])):
            full = openpyxl.load_workbook(io.BytesIO(exporta.excel(self.db, llista, claus))).active
            self.assertEqual([f[0].value for f in full.iter_rows(min_row=2)], esperat, llista)
        with self.assertRaises(dades.Error):
            exporta.excel(self.db, 'aules', 'A1')

    def test_un_text_que_comenca_per_igual_no_es_una_formula(self):
        self.assertEqual(self.llibre('aules').active['B2'].data_type, 's')

    def test_la_fila_d_exemple_hi_es_pero_no_s_importa(self):
        propies = {'carrega': (carrega.plantilla, carrega.importa), 'carrecs': (carrecs.plantilla, carrecs.importa_excel)}
        for taula in (*dades.CAMPS, *propies):
            contingut = propies[taula][0]() if taula in propies else importa.plantilla(taula)
            full = openpyxl.load_workbook(io.BytesIO(contingut)).worksheets[0]
            self.assertTrue(full['A2'].value.startswith('Exemple: '))
            self.assertTrue(full['A1'].comment.text)
            r = (propies[taula][1](self.db, contingut) if taula in propies
                 else importa.importa(self.db, taula, contingut, BLOC))
            self.assertEqual((r.get('nova', r.get('importades')), r.get('saltada', 0)), (0, 0))


class ProvesServidorHoraris(AmbHorari):
    def setUp(self):
        super().setUp()
        self.servidor = servidor.crea(self.arrel, port=0)
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()
        self.adreca = f'http://127.0.0.1:{self.servidor.server_address[1]}'

    def tearDown(self):
        self.servidor.shutdown()
        self.servidor.server_close()
        super().tearDown()

    def demana(self, cami, cos=None):
        peticio = urllib.request.Request(self.adreca + cami, data=cos, headers={'X-Horaria': '1'})
        with urllib.request.urlopen(peticio) as resposta:
            return resposta.read()

    def test_tot_el_que_demana_la_pantalla_se_serveix(self):
        demanats = re.findall(r'(?:src|<link[^>]*href)="(/[^"]+)"', self.demana('/').decode())
        self.assertIn('/genera.js', demanats)
        for ruta in demanats:
            self.assertTrue(self.demana(ruta), ruta)

    def test_crear_llistar_i_descarregar(self):
        cos = json.dumps({'institut': 'Institut Inventat', 'curs': '2027-2028', 'origen': 'prova'}).encode()
        nou = json.loads(self.demana('/api/horari/nou', cos))['id']
        self.assertEqual(len(json.loads(self.demana('/api/horaris'))), 2)
        self.assertTrue(self.demana(f'/exporta?h={nou}&llista=tot').startswith(b'PK'))
        triades = self.demana(f'/api/exporta?h={nou}&llista=aules', b'{"claus": ["A1"]}')
        self.assertTrue(triades.startswith(b'PK'))


if __name__ == '__main__':
    unittest.main()
