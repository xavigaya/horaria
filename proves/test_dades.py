"""Proves amb dades inventades. S'executen amb: python3 -m unittest discover proves"""
import io
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import openpyxl

from app import dades, importa, servidor


def excel(*files):
    llibre = openpyxl.Workbook()
    for fila in files:
        llibre.active.append(list(fila))
    sortida = io.BytesIO()
    llibre.save(sortida)
    return sortida.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.cami = Path(self.carpeta.name) / 'prova.db'
        self.db = dades.obre(self.cami)
        dades.afegeix_bloc(self.db, 'ESO i Batxillerat')

    def tearDown(self):
        self.db.close()
        self.carpeta.cleanup()


class ProvesDades(Base):
    def test_un_horari_nou_no_te_cap_bloc(self):
        db = dades.obre(self.cami.parent / 'nou.db')
        try:
            self.assertEqual(dades.blocs(db), [])
            with self.assertRaisesRegex(dades.Error, 'Encara no hi ha cap bloc'):
                importa.importa(db, 'grups', excel(('Codi', 'Nom'), ('1A', 'Primer A')))
            importa.importa(db, 'grups', excel(('Codi', 'Bloc'), ('1A', 'Batxillerat')))
            self.assertEqual(dades.blocs(db), ['Batxillerat'])
        finally:
            db.close()

    def test_els_blocs_d_eso_i_batxillerat_es_coneixen_pel_nom(self):
        self.assertEqual([b for b in ('ESO i Batxillerat', 'ESO', 'batxillerat', 'Batx.', 'Informàtica', 'Mesos', '')
                          if dades.es_eso(b)], ['ESO i Batxillerat', 'ESO', 'batxillerat', 'Batx.'])

    def test_bloc_inicial_i_blocs_de_cicles(self):
        dades.afegeix_bloc(self.db, 'CF Informàtica')
        self.assertEqual(dades.blocs(self.db), ['ESO i Batxillerat', 'CF Informàtica'])
        with self.assertRaises(dades.Error):
            dades.afegeix_bloc(self.db, 'cf informàtica')

    def test_no_esborra_un_bloc_amb_grups(self):
        dades.desa(self.db, 'grups', {'codi': '1A', 'bloc': 'ESO i Batxillerat'})
        with self.assertRaises(dades.Error):
            dades.esborra_bloc(self.db, 'ESO i Batxillerat')

    def test_un_camp_buit_no_esborra_el_que_hi_havia(self):
        dades.desa(self.db, 'aules', {'codi': 'A01', 'nom': 'Aula 1'})
        self.assertEqual(dades.desa(self.db, 'aules', {'codi': 'A01'}), 'actualitzada')
        self.assertEqual(dades.tot(self.db)['aules'], [{'codi': 'A01', 'nom': 'Aula 1'}])


class ProvesImportacio(Base):
    def test_del_professorat_es_desa_el_nom_pero_no_el_dni(self):
        r = importa.importa(self.db, 'professorat', excel(
            ('DNI', 'Nom i cognoms', 'Codi Prof', 'Departament'),
            ('00000000X', 'Persona Inventada', 'P001', 'Mates'),
            ('11111111H', 'Sense Codi', None, 'Mates'),
        ))
        self.assertEqual(r, {'nova': 1, 'actualitzada': 0, 'saltada': 1})
        self.assertEqual(dades.tot(self.db)['professorat'],
                         [{'codi': 'P001', 'nom': 'Persona Inventada', 'departament': 'Mates'}])
        self.db.close()
        self.assertNotIn(b'00000000X', self.cami.read_bytes())

    def test_importar_actualitza_el_professorat_que_ja_hi_es(self):
        importa.importa(self.db, 'professorat', excel(('Codi', 'Departament'), ('P001', 'Mates'), ('P002', 'Música')))
        # El nom pot venir repartit en columnes; un camp buit no esborra el que ja hi havia.
        r = importa.importa(self.db, 'professorat', excel(
            ('Codi', 'Nom', 'Primer cognom', 'Segon cognom', 'Departament'),
            ('P001', 'Anna', 'Exemple', 'Prova', 'Ciències'), ('P002', 'Biel', 'Mostra', '', '')))
        self.assertEqual(r, {'nova': 0, 'actualitzada': 2, 'saltada': 0})
        self.assertEqual(dades.tot(self.db)['professorat'], [
            {'codi': 'P001', 'nom': 'Anna Exemple Prova', 'departament': 'Ciències'},
            {'codi': 'P002', 'nom': 'Biel Mostra', 'departament': 'Música'}])
        self.db = dades.obre(self.cami)

    def test_llistat_html_va_al_bloc_triat(self):
        html = b'<table><tr><th>Codi Grup</th><th>Nom</th></tr><tr><td>DAM1</td><td>DAM primer</td></tr></table>'
        dades.afegeix_bloc(self.db, 'CF Informatica')
        importa.importa(self.db, 'grups', html, 'CF Informatica')
        self.assertEqual(dades.tot(self.db)['grups'], [{'codi': 'DAM1', 'nom': 'DAM primer', 'bloc': 'CF Informatica'}])

    def test_reimportar_no_canvia_el_bloc(self):
        importa.importa(self.db, 'grups', excel(('Codi', 'Nom'), ('1A', 'Primer A')), 'ESO i Batxillerat')
        dades.afegeix_bloc(self.db, 'CF Sanitat')
        importa.importa(self.db, 'grups', excel(('Codi',), ('1A',)), 'CF Sanitat')
        self.assertEqual(dades.tot(self.db)['grups'][0]['bloc'], 'ESO i Batxillerat')

    def test_fitxer_sense_columna_de_codi(self):
        with self.assertRaises(dades.Error):
            importa.importa(self.db, 'aules', excel(('Nom',), ('Aula 1',)))

    def test_la_plantilla_es_pot_importar(self):
        for taula in dades.CAMPS:
            r = importa.importa(self.db, taula, importa.plantilla(taula))
            self.assertEqual(r['nova'], 0)


class ProvesServidor(Base):
    def setUp(self):
        super().setUp()
        self.servidor = servidor.crea(self.cami.parent, port=0)
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()
        self.adreca = f'http://127.0.0.1:{self.servidor.server_address[1]}'

    def tearDown(self):
        self.servidor.shutdown()
        self.servidor.server_close()
        super().tearDown()

    def demana(self, cami, cos=None, capceleres=None):
        peticio = urllib.request.Request(self.adreca + cami, data=cos, headers=capceleres or {})
        with urllib.request.urlopen(peticio) as resposta:
            return resposta.read()

    def test_desa_i_llegeix(self):
        fila = json.dumps({'codi': 'A01', 'nom': 'Aula 1'}).encode()
        self.demana('/api/desa?h=prova&taula=aules', fila, {'X-Horaria': '1'})
        self.assertEqual(json.loads(self.demana('/api/dades?h=prova'))['aules'][0]['codi'], 'A01')
        self.assertIn(b'Horaria', self.demana('/'))

    def test_rebutja_escriure_sense_la_capcalera(self):
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.demana('/api/bloc', b'{"nom":"x"}')
        self.assertEqual(e.exception.code, 403)
        e.exception.close()


if __name__ == '__main__':
    unittest.main()
