"""Proves de les franges i la càrrega lectiva, amb dades inventades."""
import json
import sqlite3
import threading
import unittest
import urllib.request

from test_dades import Base, excel

from app import carrega, dades, desiderates, exporta, genera, sense_grup, servidor

BLOC = 'ESO i Batxillerat'


class AmbLlistes(Base):
    def setUp(self):
        super().setUp()
        with self.db:
            for taula, fila in (('grups', {'codi': '1A', 'bloc': BLOC}), ('materies', {'codi': 'MAT', 'bloc': BLOC}),
                                ('materies', {'codi': 'ANG', 'bloc': BLOC}), ('professorat', {'codi': 'P001'}),
                                ('professorat', {'codi': 'P002'})):
                dades.desa(self.db, taula, fila, 'nova')

    def posa(self, **x):
        carrega.desa(self.db, {'grup': '1A', 'materia': 'MAT', 'profs': 'P001', 'hores': '3', **x})


class ProvesFranges(Base):
    def test_hi_ha_franges_de_partida_i_les_esborrades_no_tornen(self):
        self.assertEqual(len(carrega.franges(self.db)), 16)
        carrega.esborra_franja(self.db, 12)
        self.db.close()
        self.db = dades.obre(self.cami)
        self.assertEqual(len(carrega.franges(self.db)), 15)

    def test_es_diu_que_quedara_amagat_en_esborrar_una_franja(self):
        dades.afegeix_bloc(self.db, 'ESO')
        with self.db:
            for codi in ('P1', 'P2'):
                dades.desa(self.db, 'professorat', {'codi': codi, 'departament': 'Mates'}, 'nova')
            dades.desa(self.db, 'materies', {'codi': 'MAT', 'bloc': 'ESO'}, 'nova')
            dades.desa(self.db, 'grups', {'codi': '1A', 'bloc': 'ESO'}, 'nova')
        self.assertEqual(carrega.tot(self.db)['usos_franja'], {})
        for codi in ('P1', 'P2'):
            desiderates.desa(self.db, {'codi': codi, 'hores': [[0, 2], [1, 2]]})
        sense_grup.desa_reunio(self.db, {'departament': 'Mates', 'dia': '0', 'franja': '2'})
        sense_grup.desa_fixa(self.db, {'nom': 'Llarga', 'dia': '1', 'franja': '1', 'durada': '2', 'docents': ['P1']})
        genera.desa_vetades(self.db, {'materia': 'MAT', 'vetades': [[0, 2], [1, 2]]})
        with self.db:
            self.db.execute("insert into carrec_fix(codi, nom, dia, franja, bloc) values('P1', 'Tutoria', 0, 2, 'ESO')")
            self.db.execute("insert into sessio(bloc, dia, franja, grup, materia, profs, aula) values('ESO', 0, 2, '1A', 'MAT', 'P1', '')")
            self.db.execute("insert into grup_config(codi, desde, fins) values('1A', 2, 4)")
        usos = carrega.tot(self.db)['usos_franja']
        self.assertEqual(usos[2], ['Horari generat: 1', 'Desiderates: 2', 'Reunions: 2', 'Matèries a certes hores: 1',
                                   'Hores de càrrec posades a mà: 1', 'Grups que hi comencen o acaben: 1'])
        self.assertEqual((usos[1], usos[4]), (['Reunions: 1'], ['Grups que hi comencen o acaben: 1']))

        abans = [x for x in self.db.iterdump() if 'INTO "franja"' not in x]  # i és veritat que tot torna
        franja = next(f for f in carrega.franges(self.db) if f['num'] == 2)
        carrega.esborra_franja(self.db, 2)
        self.assertEqual([x for x in self.db.iterdump() if 'INTO "franja"' not in x], abans)
        carrega.desa_franja(self.db, franja, 'nova')
        self.assertEqual(carrega.tot(self.db)['usos_franja'], usos)

    def test_dues_franges_no_es_poden_trepitjar(self):
        with self.assertRaisesRegex(dades.Error, 'trepitja'):
            carrega.desa_franja(self.db, {'num': '30', 'inici': '9:00', 'final': '9:30'}, 'nova')

    def test_una_base_de_dades_de_la_fase_1_conserva_les_dades(self):
        self.db.close()
        self.cami.unlink()
        antiga = sqlite3.connect(self.cami)
        antiga.executescript("create table bloc(nom text primary key); insert into bloc values('ESO i Batxillerat');"
                             "create table aules(codi text primary key, nom text); insert into aules values('A1','Aula');")
        antiga.close()
        self.db = dades.obre(self.cami)
        self.assertEqual(dades.tot(self.db)['aules'], [{'codi': 'A1', 'nom': 'Aula'}])
        self.assertEqual(len(carrega.franges(self.db)), 16)


class ProvesAssignacions(AmbLlistes):
    def test_els_codis_han_d_existir_i_s_escriuen_com_estan_desats(self):
        self.posa(grup='1a', profs='p001, P002')
        [a] = carrega.assignacions(self.db)
        self.assertEqual((a['grup'], a['profs'], a['hores']), ('1A', 'P001, P002', 3))
        with self.assertRaisesRegex(dades.Error, 'P999'):
            self.posa(materia='ANG', profs='P999')

    def test_el_repartiment_ha_de_sumar_les_hores(self):
        self.posa(repartiment='2 + 1')
        with self.assertRaisesRegex(dades.Error, 'no suma'):
            self.posa(materia='ANG', repartiment='2+2')

    def test_no_es_pot_repetir_ni_esborrar_un_codi_en_us(self):
        self.posa()
        with self.assertRaisesRegex(dades.Error, 'ja té'):
            self.posa()
        for taula, codi in (('grups', '1A'), ('materies', 'MAT'), ('professorat', 'P001')):
            with self.assertRaisesRegex(dades.Error, 'càrrega'):
                dades.esborra(self.db, taula, codi)


class ProvesQuadre(AmbLlistes):
    def test_les_files_que_van_alhora_compten_una_vegada_al_grup(self):
        self.posa(profs='P001', alhora='OPT')
        self.posa(materia='ANG', profs='P002', alhora='opt')
        q = carrega.quadre(self.db)
        self.assertEqual(q['grups'][0]['assignades'], 3)
        self.assertEqual([d['assignades'] for d in q['docents']], [3, 3])
        self.assertEqual(q['avisos'], [])

    def test_hores_previstes_i_torn(self):
        grup = carrega.quadre(self.db)['grups'][0]
        self.assertEqual((grup['torn'], grup['disponibles']), ('mati', 30))
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': '1A', 'hores': '30', 'torn': 'tot'})
        carrega.desa_previsio(self.db, {'tipus': 'docent', 'codi': 'P001', 'hores': '12'})
        q = carrega.quadre(self.db)
        self.assertEqual((q['grups'][0]['previstes'], q['grups'][0]['disponibles']), (30, 60))
        self.assertEqual([d['previstes'] for d in q['docents']], [12, 18])


class ProvesImportarCarrega(AmbLlistes):
    CAPCALERA = ('Grup', 'Matèria', 'Professor', 'Hores', 'Repartiment', 'Alhora')

    def test_substitueix_nomes_les_parelles_del_fitxer(self):
        self.posa()
        self.posa(materia='ANG', hores='2')
        r = carrega.importa(self.db, excel(self.CAPCALERA, ('1A', 'MAT', 'P002', 4, '2+2', None)))
        self.assertEqual((r['importades'], r['substituides']), (1, 1))
        self.assertEqual([(a['materia'], a['profs']) for a in carrega.assignacions(self.db)],
                         [('ANG', 'P001'), ('MAT', 'P002')])

    def test_el_grup_es_pot_dir_pel_codi_o_pel_nom(self):
        with self.db:
            for codi, nom in (('1A', 'Primer  d\'ESO A'), ('X1', 'Repetit'), ('X2', 'Repetit'), ('X3', '1A')):
                self.db.execute('insert or replace into grups(codi, nom, bloc) values(?,?,?)', (codi, nom, BLOC))
        carrega.importa(self.db, excel(self.CAPCALERA, ('primer d\'eso a', 'MAT', 'P001', 3, None, None),
                                       ('1a', 'ANG', 'P002', 2, None, None)))  # «1A» és el codi, abans que el nom d'X3
        self.assertEqual([(a['grup'], a['materia']) for a in carrega.assignacions(self.db)],
                         [('1A', 'ANG'), ('1A', 'MAT')])
        with self.assertRaisesRegex(dades.Error, r'més d\'un grup \(X1, X2\)'):
            carrega.importa(self.db, excel(self.CAPCALERA, ('Repetit', 'MAT', 'P001', 1, None, None)))

    def test_amb_un_error_no_s_importa_res(self):
        self.posa()
        fitxer = excel(self.CAPCALERA, ('1A', 'MAT', 'P002', 4, None, None), ('9Z', 'MAT', 'P001', 1, None, None))
        with self.assertRaisesRegex(dades.Error, 'Fila 3'):
            carrega.importa(self.db, fitxer)
        self.assertEqual([a['profs'] for a in carrega.assignacions(self.db)], ['P001'])

    def test_la_plantilla_es_pot_importar(self):
        self.assertEqual(carrega.importa(self.db, carrega.plantilla())['importades'], 0)


class ProvesImportarGrups(AmbLlistes):
    CAPCALERA = ('Grup', 'Torn', 'Horari', 'Comença a primera', 'Aula', 'Previstes')

    def grup(self, codi='1A'):
        return next(g for g in carrega.quadre(self.db)['grups'] if g['codi'] == codi)

    def test_les_cel_les_buides_no_canvien_res(self):
        carrega.importa_grups(self.db, excel(self.CAPCALERA, ('1a', None, '9:35 - 13:50', 'No', None, 30)))
        g = self.grup()
        self.assertEqual((g['torn'], g['inici'], g['final'], g['primera'], g['previstes']),
                         ('mati', '09:35', '13:50', False, 30))
        r = carrega.importa_grups(self.db, excel(('Grup', 'Previstes'), ('1A', 29)))
        self.assertEqual(r['importades'], 1)
        self.assertEqual({**self.grup(), 'previstes': 30}, g)

    def test_en_canviar_de_torn_l_horari_d_abans_no_compta(self):
        abans = self.grup()
        horari = f'{abans["inici"]}–{abans["final"]}'
        carrega.importa_grups(self.db, excel(self.CAPCALERA, ('1A', 'Tarda', horari, None, None, None)))
        g = self.grup()
        self.assertEqual((g['torn'], g['inici']), ('tarda', '15:05'))

    def test_la_descarrega_es_pot_tornar_a_importar_sense_canvis(self):
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': '1A', 'hores': '30', 'torn': 'tot', 'desde': '2'})
        abans = carrega.quadre(self.db)['grups']
        carrega.importa_grups(self.db, exporta.excel(self.db, 'hores-grups'))
        self.assertEqual(carrega.quadre(self.db)['grups'], abans)

    def test_amb_un_error_no_s_importa_res(self):
        fitxer = excel(self.CAPCALERA, ('1A', None, None, None, None, 30), ('9Z', None, None, None, None, 1))
        with self.assertRaisesRegex(dades.Error, 'Fila 3: No existeix el grup'):
            carrega.importa_grups(self.db, fitxer)
        self.assertIsNone(self.grup()['previstes'])
        with self.assertRaisesRegex(dades.Error, 'Assignacions'):
            carrega.importa_grups(self.db, excel(('Grup', 'Matèria', 'Hores'), ('1A', 'MAT', 3)))
        self.assertEqual(carrega.importa_grups(self.db, carrega.plantilla_grups())['importades'], 0)


class ProvesServidorCarrega(AmbLlistes):
    def setUp(self):
        super().setUp()
        self.servidor = servidor.crea(self.cami.parent, port=0)
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()
        self.adreca = f'http://127.0.0.1:{self.servidor.server_address[1]}'

    def tearDown(self):
        self.servidor.shutdown()
        self.servidor.server_close()
        super().tearDown()

    def test_desar_i_llegir_la_carrega(self):
        cos = json.dumps({'grup': '1A', 'materia': 'MAT', 'profs': '', 'hores': '2'}).encode()
        peticio = urllib.request.Request(self.adreca + '/api/carrega/desa?h=prova', data=cos,
                                         headers={'X-Horaria': '1'})
        urllib.request.urlopen(peticio).close()
        with urllib.request.urlopen(self.adreca + '/api/carrega?h=prova') as resposta:
            self.assertEqual(json.load(resposta)['assignacions'][0]['hores'], 2)


if __name__ == '__main__':
    unittest.main()

    def test_desdoblament_de_un_o_mes_grups(self):
        with self.db:
            for codi in ('1AA', '1AB', '1Z'):
                dades.desa(self.db, 'grups', {'codi': codi, 'nom': f'Grup {codi}', 'bloc': 'ESO i Batxillerat'}, 'nova')
        columnes = ('Grup', 'Desdoblament de')
        carrega.importa_grups(self.db, excel(columnes, ('1AA', '1a'), ('1AB', 'Grup 1Z; 1A')))
        self.assertEqual((self.grup('1AA')['origens'], self.grup('1AB')['origens']), (['1A'], ['1A', '1Z']))
        # Una cel·la buida, o desar una altra cosa, no ho treu; «Cap», sí.
        carrega.importa_grups(self.db, excel(columnes + ('Previstes',), ('1AA', None, 5), ('1AB', 'Cap', None)))
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': '1AA', 'torn': 'mati'})
        self.assertEqual((self.grup('1AA')['origens'], self.grup('1AB')['origens']), (['1A'], []))
        abans = carrega.quadre(self.db)['grups']
        carrega.importa_grups(self.db, exporta.excel(self.db, 'hores-grups'))
        self.assertEqual(carrega.quadre(self.db)['grups'], abans)

    def test_desdoblaments_que_no_poden_ser(self):
        dades.afegeix_bloc(self.db, 'CF Inventats')
        with self.db:
            for codi, bloc in (('1AA', 'ESO i Batxillerat'), ('1AAA', 'ESO i Batxillerat'), ('CF1', 'CF Inventats')):
                dades.desa(self.db, 'grups', {'codi': codi, 'bloc': bloc}, 'nova')
        posa = lambda codi, origens: carrega.desa_previsio(
            self.db, {'tipus': 'grup', 'codi': codi, 'torn': 'mati', 'origens': origens})
        posa('1AA', '1A')
        for codi, origens, motiu in (('1AA', '1AA', 'ell mateix'), ('1AA', '9Z', 'no existeix'),
                                     ('1AA', 'CF1', 'altre bloc'), ('1AAA', '1AA', 'ja és un desdoblament'),
                                     ('1A', '1AAA', 'ja és un desdoblament')):
            with self.assertRaisesRegex(dades.Error, motiu):
                posa(codi, origens)
        self.assertEqual([g['codi'] for g in carrega.quadre(self.db)['grups'] if g['origens']], ['1AA'])
        with self.assertRaisesRegex(dades.Error, 'canviar de bloc'), self.db:
            dades.desa(self.db, 'grups', {'codi': '1A', 'bloc': 'CF Inventats'}, 'edita')

    def test_esborrar_el_grup_sencer_treu_el_desdoblament(self):
        with self.db:
            for codi in ('1Y', '1Z', '1YZ'):
                dades.desa(self.db, 'grups', {'codi': codi, 'bloc': 'ESO i Batxillerat'}, 'nova')
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': '1YZ', 'torn': 'mati', 'origens': '1Y, 1Z'})
        dades.esborra(self.db, 'grups', '1Y')
        self.assertEqual(self.grup('1YZ')['origens'], ['1Z'])
