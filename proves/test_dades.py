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

from app import carrecs, carrega, dades, desiderates, importa, servidor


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


class ProvesMajuscules(Base):
    """P1 i p1 són el mateix codi. Si una base de dades antiga té tots dos, no s'endevina mai quin es volia dir."""
    BLOC = 'ESO i Batxillerat'

    def codis(self, taula):
        return [f['codi'] for f in dades.tot(self.db)[taula]]

    def antiga(self):
        """Una base de dades d'abans, amb codis que només es diferencien per les majúscules."""
        with self.db:
            for codi in ('P1', 'p1', 'P2'):
                self.db.execute("insert into professorat values(?,?,'Mates')", (codi, f'Nom de {codi}'))
            self.db.executemany('insert into grups values(?,?,?)', [('1A', 'Primer A', self.BLOC), ('1a', 'Primer a', self.BLOC)])
            self.db.execute("insert into materies(codi, nom, departament, bloc) values('MAT', '', '', ?)", (self.BLOC,))

    def test_a_ma_no_es_pot_crear_un_codi_ambigu(self):
        for taula in dades.CAMPS:
            with self.subTest(taula=taula):
                dades.desa(self.db, taula, {'codi': 'Ç1', 'bloc': self.BLOC}, 'nova')
                with self.assertRaisesRegex(dades.Error, '«Ç1»'):  # diu quin és el que ja hi ha
                    dades.desa(self.db, taula, {'codi': 'ç1', 'bloc': self.BLOC}, 'nova')
                self.assertEqual(self.codis(taula), ['Ç1'])

    def test_importar_actualitza_el_que_hi_ha_amb_altres_majuscules(self):
        importa.importa(self.db, 'aules', excel(('Codi', 'Nom'), ('A1', 'Vella')))
        self.assertEqual(importa.importa(self.db, 'aules', excel(('Codi', 'Nom'), ('a1', 'Nova')))['actualitzada'], 1)
        self.assertEqual(dades.tot(self.db)['aules'], [{'codi': 'A1', 'nom': 'Nova'}])

    def test_un_fitxer_amb_les_dues_formes_no_s_importa(self):
        with self.assertRaisesRegex(dades.Error, '«A1».*«a1»'):
            importa.importa(self.db, 'aules', excel(('Codi', 'Nom'), ('B1', ''), ('A1', 'Una'), ('a1', 'Una altra')))
        self.assertEqual(self.codis('aules'), [])

    def test_amb_dades_antigues_cadascu_actualitza_el_seu(self):
        self.antiga()
        importa.importa(self.db, 'professorat', excel(('Codi', 'Nom'), ('p1', 'Canviat')))
        noms = {f['codi']: f['nom'] for f in dades.tot(self.db)['professorat']}
        self.assertEqual(noms, {'P1': 'Nom de P1', 'p1': 'Canviat', 'P2': 'Nom de P2'})

    def test_si_no_se_sap_quin_es_no_s_assigna_a_cap(self):
        self.antiga()
        with self.db:
            self.db.execute("insert into professorat values('ß', '', ''), ('ss', '', '')")
        for prof in ('SS', 'ẞ'):
            with self.assertRaisesRegex(dades.Error, 'només es diferencien per les majúscules'):
                carrega.desa(self.db, {'grup': '1A', 'materia': 'MAT', 'profs': prof, 'hores': '1'})
        self.assertEqual(carrega.assignacions(self.db), [])

    def test_les_assignacions_van_al_codi_escrit(self):
        self.antiga()
        for grup, prof in (('1A', 'P1'), ('1a', 'p1'), ('1A', 'p1')):
            carrega.desa(self.db, {'grup': grup, 'materia': 'mat', 'profs': prof, 'hores': '1'})
        carrega.importa(self.db, excel(('Grup', 'Matèria', 'Professor', 'Hores'), ('1a', 'MAT', 'P1, p1', 2)))
        self.assertEqual([(a['grup'], a['materia'], a['profs']) for a in carrega.assignacions(self.db)],
                         [('1A', 'MAT', 'P1'), ('1A', 'MAT', 'p1'), ('1a', 'MAT', 'P1, p1')])

    def test_els_carrecs_i_les_desiderates_tambe(self):
        self.antiga()
        carrecs.desa(self.db, {'codi': 'P1', 'nom': 'Tutoria', 'hores': '1', 'tipus': 'lectiva'})
        carrecs.importa_excel(self.db, excel(('Docent', 'Càrrec', 'Hores', 'Compta com'),
                                             ('P1', 'Biblioteca', 1, 'Lectiva'), ('p2', 'Biblioteca', 1, 'Lectiva')))
        self.assertEqual({(c['codi'], c['nom']) for c in carrecs.tots(self.db)},
                         {('P1', 'Tutoria'), ('P1', 'Biblioteca'), ('P2', 'Biblioteca')})
        desiderates.importa_excel(self.db, excel(('Codi', 'Dilluns'), ('P1', '8:40'), ('p2', '8:40')))
        self.assertEqual(list(desiderates.totes(self.db)), ['P1', 'P2'])

    def test_l_aula_i_l_origen_d_un_grup(self):
        self.antiga()
        with self.db:
            self.db.execute("insert into aules values('A1', ''), ('a1', '')")
            self.db.execute("insert into grups values('1D', '', ?)", (self.BLOC,))
        carrega.importa_grups(self.db, excel(('Grup', 'Aula', 'Desdoblament de'), ('1d', 'A1', '1A')))
        grup = next(g for g in carrega.quadre(self.db)['grups'] if g['codi'] == '1D')
        self.assertEqual((grup['aula'], grup['origens']), ('A1', ['1A']))

    def test_es_diu_quins_xoquen_i_no_es_toca_res(self):
        self.assertEqual(dades.tot(self.db)['ambigus'], [])
        self.antiga()
        abans = '\n'.join(self.db.iterdump())
        self.db.close()
        self.db = dades.obre(self.cami)  # en obrir-la tampoc no es fusiona ni es reanomena res
        self.assertEqual(dades.tot(self.db)['ambigus'],
                         [{'taula': 'professorat', 'codis': ['P1', 'p1']}, {'taula': 'grups', 'codis': ['1A', '1a']}])
        self.assertEqual('\n'.join(self.db.iterdump()), abans)

    def test_un_nom_de_grup_repetit_continua_demanant_el_codi(self):
        with self.db:
            self.db.executemany('insert into grups values(?,?,?)', [('G1', 'Primer', self.BLOC), ('G2', 'Primer', self.BLOC)])
            self.db.execute("insert into materies(codi, nom, departament, bloc) values('MAT', '', '', ?)", (self.BLOC,))
        with self.assertRaisesRegex(dades.Error, 'G1, G2'):
            carrega.desa(self.db, {'grup': 'primer', 'materia': 'MAT', 'profs': '', 'hores': '1'})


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
