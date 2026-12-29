"""Proves de la generació d'horaris amb el FET, amb una escola inventada."""
import io
import sqlite3
import subprocess
import sys
import threading
import time
import unittest
from contextlib import closing
from unittest import mock

import openpyxl

from test_dades import Base

from app import (carrecs, carrega, dades, desiderates, exporta, genera, horaris, idiomes, motor, plantejament, regles,
                 retocs, sense_grup, vistes)

BLOC = 'ESO i Batxillerat'
CICLES = 'CF Inventats'


class Escola(Base):
    """Dos grups de matí que comparteixen optatives, i un grup de tarda en un altre bloc."""

    def setUp(self):
        super().setUp()
        dades.afegeix_bloc(self.db, CICLES)
        with self.db:
            for codi, bloc in (('1A', BLOC), ('1B', BLOC), ('CF1', CICLES)):
                dades.desa(self.db, 'grups', {'codi': codi, 'bloc': bloc}, 'nova')
            for codi in ('MAT', 'LLE', 'FRA', 'ALE', 'TAL'):
                dades.desa(self.db, 'materies', {'codi': codi, 'bloc': BLOC}, 'nova')
            for codi in ('P1', 'P2', 'P3'):
                dades.desa(self.db, 'professorat', {'codi': codi}, 'nova')
            for codi in ('A1', 'A2', 'A3'):
                dades.desa(self.db, 'aules', {'codi': codi}, 'nova')
        for codi, torn, aula in (('1A', 'mati', 'A1'), ('1B', 'mati', 'A2'), ('CF1', 'tarda', 'A1')):
            carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': codi, 'torn': torn, 'aula': aula, 'primera': '1'})
        for grup, materia, profs, hores, repartiment, alhora, aula in (
                ('1A', 'MAT', 'P1', 4, '2+1+1', '', ''), ('1B', 'MAT', 'P1', 4, '2+1+1', '', ''),
                ('1A', 'LLE', 'P2', 3, '', '', ''), ('1B', 'LLE', 'P2', 3, '', '', ''),
                ('1A', 'FRA', 'P2', 2, '', 'OPT', 'A1'), ('1B', 'FRA', 'P2', 2, '', 'OPT', 'A1'),
                ('1A', 'ALE', 'P3', 2, '', 'OPT', 'A3'), ('CF1', 'TAL', 'P1', 12, '3+3+3+3', '', '')):
            carrega.desa(self.db, {'grup': grup, 'materia': materia, 'profs': profs, 'hores': str(hores),
                                   'repartiment': repartiment, 'alhora': alhora, 'aula': aula})

    def poques_hores(self, grups, docents):
        """Un bloc de cicles on cada grup fa una hora amb cada docent i ha de començar a primera hora."""
        dades.afegeix_bloc(self.db, 'CF Poques')
        with self.db:
            for p in docents:
                dades.desa(self.db, 'professorat', {'codi': p}, 'nova')
            for n in range(grups):
                dades.desa(self.db, 'grups', {'codi': f'Q{n:02}', 'bloc': 'CF Poques'}, 'nova')
        for n in range(grups):
            for materia, p in zip(('TAL', 'MAT'), docents):
                carrega.desa(self.db, {'grup': f'Q{n:02}', 'materia': materia, 'profs': p, 'hores': '1'})
            carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': f'Q{n:02}', 'torn': 'tot', 'primera': '1'})

    def sessions(self):
        return vistes._sessions(self.db)


@unittest.skipUnless(motor.troba_fet(), 'no hi ha el FET')
class ProvesGenera(Escola):
    def falla(self, bloc):
        with self.assertRaises(dades.Error) as error:
            genera.genera(self.db, bloc, segons=2)
        self.assertIn('Tens tots els detalls al «Registre»', str(error.exception))
        return str(error.exception), error.exception.detall

    def test_si_un_docent_no_hi_cap_es_diu_qui_i_quant(self):
        for dia in range(4):  # a P1 li queden 6 hores de tarda i en necessita 12
            sense_grup.desa_fixa(self.db, {'nom': 'Reunió', 'dia': str(dia), 'franja': '7', 'durada': '6', 'docents': ['P1']})
        missatge, detall = self.falla(CICLES)
        self.assertIn('P1 té 12 hores de classe a la tarda i només 6 de disponibles.', missatge)
        self.assertIn('· P1: 12 de 6 h a la tarda — NO HI CABEN', detall)
        self.assertIn('· Sense les reunions: SURT.', detall)
        self.assertRegex(detall, 'P1 necessita 12 hores i només en té|no ha pogut posar: CF1 · TAL')

    def test_si_es_per_una_aula_es_diu_quina(self):
        # Dos grups amb docents diferents: junts hi caben (30 h), però no amb sessions de 4 hores a la mateixa aula.
        with self.db:
            dades.desa(self.db, 'grups', {'codi': 'CF2', 'bloc': CICLES}, 'nova')
            self.db.execute("delete from carrega where grup='CF1'")
        for grup, prof in (('CF1', 'P1'), ('CF2', 'P2')):
            carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': grup, 'torn': 'tarda', 'aula': 'A1', 'primera': '0'})
            carrega.desa(self.db, {'grup': grup, 'materia': 'TAL', 'profs': prof, 'hores': '12', 'repartiment': '4+4+4'})
        missatge, detall = self.falla(CICLES)
        self.assertIn('si no es mira la A1, sí que n\'hi ha', missatge)
        self.assertIn('· Sense mirar només l\'aula A1: SURT.', detall)
        self.assertRegex(detall, r'ha arribat a posar \d de 6 classes')
        self.assertRegex(detall, r'La que no ha pogut posar: CF[12] · TAL \(4 h\), P[12], Aula A1\.')

    def test_un_bloc_respecta_els_carrecs_moguts_des_d_un_altre(self):
        with self.db:
            for franja in range(7, 13):  # P1, el dilluns: càrrec tota la tarda, que és quan CF1 fa classe
                self.db.execute("insert into carrec_fix(codi, nom, dia, franja, bloc) values('P1', 'Tutoria', 0, ?, ?)",
                                (franja, BLOC))
        genera.genera(self.db, CICLES)
        self.assertNotIn(0, {s['dia'] for s in self.sessions()})
        self.assertEqual(self.db.execute('select count(*) from carrec_fix').fetchone()[0], 6)
        genera.genera(self.db, BLOC)  # els del mateix bloc, en canvi, s'esborren
        self.assertEqual(self.db.execute('select count(*) from carrec_fix').fetchone()[0], 0)

    def genera_tot(self):
        genera.genera(self.db, BLOC)
        genera.genera(self.db, CICLES)
        return self.sessions()

    def test_cap_xoc_i_totes_les_hores(self):
        sessions = self.genera_tot()
        hores = lambda g: len({(s['dia'], s['franja']) for s in sessions if s['grup'] == g})
        self.assertEqual([hores(g) for g in ('1A', '1B', 'CF1')], [9, 9, 12])
        for camp, codis in (('profs', ('P1', 'P2', 'P3')), ('aula', ('A1', 'A2', 'A3'))):
            for codi in codis:
                # A cada hora, un docent o una aula només pot fer una matèria.
                fa = {}
                for s in sessions:
                    if s[camp] == codi:
                        fa.setdefault((s['dia'], s['franja']), set()).add(s['materia'])
                self.assertTrue(all(len(m) == 1 for m in fa.values()), codi)
        for g in ('1A', '1B'):
            llocs = [(s['dia'], s['franja']) for s in sessions if s['grup'] == g and s['materia'] != 'ALE']
            self.assertEqual(len(llocs), len(set(llocs)))

    def test_alhora_torns_i_sense_hores_lliures(self):
        sessions = self.genera_tot()
        quan = lambda grup, materia: {(s['dia'], s['franja']) for s in sessions
                                      if s['grup'] == grup and s['materia'] == materia}
        self.assertEqual(quan('1A', 'FRA'), quan('1A', 'ALE'))
        self.assertEqual(quan('1A', 'FRA'), quan('1B', 'FRA'))
        self.assertLessEqual({f for _, f in quan('CF1', 'TAL')}, {7, 8, 9, 10, 11, 12})
        torns = {'1A': [1, 2, 3, 4, 5, 6], '1B': [1, 2, 3, 4, 5, 6], 'CF1': [7, 8, 9, 10, 11, 12]}
        for grup, torn in torns.items():
            for dia in range(5):
                ocupades = {torn.index(s['franja']) for s in sessions if s['grup'] == grup and s['dia'] == dia}
                self.assertEqual(sorted(ocupades), list(range(len(ocupades))), f'{grup}, dia {dia}')

    def test_les_sessions_seguides_no_salten_l_esbarjo_i_van_en_dies_diferents(self):
        regles.desa_esbarjo(self.db, {'bloc': CICLES, 'travessa': False})
        genera.genera(self.db, CICLES)
        per_dia = {}
        for s in self.sessions():
            per_dia.setdefault(s['dia'], []).append(s['franja'])
        self.assertEqual(len(per_dia), 4)
        # De tarda hi ha tres franges abans de l'últim esbarjo i tres després.
        self.assertTrue(all(sorted(h) in ([7, 8, 9], [10, 11, 12]) for h in per_dia.values()), per_dia)

    def test_les_graelles_i_les_descarregues(self):
        genera.genera(self.db, BLOC)
        self.assertEqual(vistes.codis(self.db, BLOC), {'grup': ['1A', '1B'], 'docent': ['P1', 'P2', 'P3'],
                                                       'aula': ['A1', 'A2', 'A3'], 'guardia': ['Guàrdies']})
        entrades = [e for f in vistes.graella(self.db, BLOC, 'docent', 'P2')['files']
                    for casella in f['caselles'] for e in casella]
        self.assertEqual(len([e for e in entrades if e[0] != 'Guàrdia']), 8)
        self.assertIn(['1A\n1B\nFRA', 'A1'], entrades)
        llibre = openpyxl.load_workbook(io.BytesIO(exporta.horari(self.db, BLOC, 'grup')))
        self.assertEqual(llibre.sheetnames, ['1A', '1B'])
        self.assertEqual(llibre['1A'].max_row, 1 + len(carrega.franges(self.db)))
        tot = openpyxl.load_workbook(io.BytesIO(exporta.excel(self.db, 'tot')))
        guardies = sense_grup.reparteix(self.db)[0]
        self.assertEqual(tot['Horari'].max_row - 1, len(self.sessions()) + len(guardies))
        self.assertEqual(openpyxl.load_workbook(io.BytesIO(exporta.horari(self.db, BLOC, 'guardia'))).sheetnames,
                         ['Guàrdies'])
        self.addCleanup(idiomes.posa, 'ca')
        idiomes.posa('es')
        guardia = openpyxl.load_workbook(io.BytesIO(exporta.horari(self.db, BLOC, 'guardia')))
        self.assertEqual((guardia.sheetnames, guardia.active['B1'].value), (['Guardias'], 'Lunes'))

    def docent_de(self, codi, departament):
        with self.db:
            dades.desa(self.db, 'professorat', {'codi': codi, 'departament': departament}, 'edita')

    def test_la_reunio_de_departament_queda_lliure(self):
        for codi in ('P1', 'P2'):
            self.docent_de(codi, 'CIE')
        genera.genera(self.db)
        sense_grup.desa_reunio(self.db, {'departament': 'CIE', 'dia': '0', 'franja': '3'})
        self.assertTrue(vistes.estat(self.db, BLOC)['generat']['canviat'])
        for tria in ({}, {'minim': '2'}):
            regles.desa_regles(self.db, tria)
            genera.genera(self.db)
            for s in self.sessions():
                if (s['dia'], s['franja']) == (0, 3):
                    self.assertNotIn(s['profs'], ('P1', 'P2'))
        files = vistes.graella(self.db, BLOC, 'docent', 'P1')['files']
        casella = next(f for f in files if f['franja']['num'] == 3)['caselles'][0]
        self.assertEqual(casella, [['Reunió de departament', 'CIE']])
        sense_grup.desa_reunio(self.db, {'departament': 'CIE', 'dia': '', 'franja': ''})
        self.assertEqual(sense_grup.reunions(self.db), [])
        with self.assertRaisesRegex(dades.Error, 'departament'):
            sense_grup.desa_reunio(self.db, {'departament': 'XXX', 'dia': '0', 'franja': '1'})
        with self.assertRaisesRegex(dades.Error, 'hora de classe'):
            sense_grup.desa_reunio(self.db, {'departament': 'CIE', 'dia': '0', 'franja': '17'})

    def test_diu_quan_la_reunio_impedeix_l_horari(self):
        # Cinc hores que només poden ser a primera: el docent necessita els cinc dies.
        dades.afegeix_bloc(self.db, 'CF U')
        with self.db:
            dades.desa(self.db, 'professorat', {'codi': 'P9', 'departament': 'INF'}, 'nova')
            dades.desa(self.db, 'grups', {'codi': 'Q1', 'bloc': 'CF U'}, 'nova')
        carrega.desa(self.db, {'grup': 'Q1', 'materia': 'TAL', 'profs': 'P9', 'hores': '5'})
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': 'Q1', 'torn': 'mati', 'desde': '1', 'fins': '1'})
        sense_grup.desa_reunio(self.db, {'departament': 'INF', 'dia': '2', 'franja': '1'})
        with self.assertRaisesRegex(dades.Error, 'alguna reunió'):
            genera.genera(self.db, 'CF U', segons=3)

    def test_avisa_quan_una_aula_no_hi_cap(self):
        # Dos grups de matí a la mateixa aula: 32 hores i al matí n'hi caben 30, encara que el dia en tingui més.
        dades.afegeix_bloc(self.db, 'CF U')
        with self.db:
            for grup, profs in (('Q1', 'P8'), ('Q2', 'P9')):
                dades.desa(self.db, 'professorat', {'codi': profs}, 'nova')
                dades.desa(self.db, 'grups', {'codi': grup, 'bloc': 'CF U'}, 'nova')
        for grup, profs in (('Q1', 'P8'), ('Q2', 'P9')):
            carrega.desa(self.db, {'grup': grup, 'materia': 'TAL', 'profs': profs, 'hores': '16', 'aula': 'A3',
                                   'repartiment': '4+3+3+3+3'})
            carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': grup, 'torn': 'mati', 'primera': '0'})
        curt = 'L.aula A3 necessita 32 hores al matí i només n.hi caben 30: en sobren 2'
        with self.assertRaisesRegex(dades.Error, curt) as error:
            genera.genera(self.db, 'CF U')
        self.assertIn('· Q1 (16 h): TAL 16 h', error.exception.detall)
        self.assertIn('· Q2 (16 h): TAL 16 h', error.exception.detall)
        self.assertRegex(vistes.estat(self.db, 'CF U')['avisos'][0], curt)  # abans de prémer «Genera»
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': 'Q2', 'torn': 'tarda', 'primera': '0'})
        self.assertEqual(vistes.estat(self.db, 'CF U')['avisos'], [])
        genera.genera(self.db, 'CF U', segons=10)

    def test_l_aula_compta_les_hores_que_hi_tenen_els_altres_blocs(self):
        genera.genera(self.db, BLOC)  # deixa classes a l'aula A1 al matí
        fora = len({(s['dia'], s['franja']) for s in self.sessions() if s['aula'] == 'A1'})
        self.assertTrue(fora)
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': 'CF1', 'torn': 'mati', 'aula': 'A1', 'primera': '0'})
        carrega.desa(self.db, {'grup': 'CF1', 'materia': 'MAT', 'profs': 'P3', 'hores': '18',
                               'repartiment': '4+4+4+3+3'})
        with self.assertRaisesRegex(dades.Error, 'L.aula A1 necessita 30 hores al matí') as error:
            genera.genera(self.db, CICLES)
        self.assertIn(f'altres blocs ja hi ocupen {fora} h', error.exception.detall)

    def test_materia_que_no_es_pot_fer_a_certes_hores(self):
        genera.genera(self.db, BLOC)
        regles.desa_vetades(self.db, {'materia': 'MAT', 'vetades': [[d, f] for d in range(5) for f in (1, 2)]})
        estat = vistes.estat(self.db, BLOC)
        self.assertTrue(estat['generat']['canviat'])
        self.assertEqual((len(estat['vetades']['MAT']), estat['materies']), (10, ['ALE', 'FRA', 'LLE', 'MAT']))
        for grup in ('1A', '1B'):
            carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': grup, 'torn': 'mati', 'primera': '0'})
        genera.genera(self.db, BLOC)
        self.assertFalse([s for s in self.sessions() if s['materia'] == 'MAT' and s['franja'] in (1, 2)])
        regles.desa_vetades(self.db, {'materia': 'MAT', 'vetades': []})
        self.assertEqual(regles.vetades(self.db), {})
        for dolentes in ([[0, 17]], [[5, 1]], 'res'):  # esbarjo, dissabte, i un disbarat
            with self.assertRaisesRegex(dades.Error, 'no són vàlides'):
                regles.desa_vetades(self.db, {'materia': 'MAT', 'vetades': dolentes})
        with self.assertRaisesRegex(dades.Error, 'No existeix'):
            regles.desa_vetades(self.db, {'materia': 'XYZ', 'vetades': []})

    def nomes_dilluns(self, *materies):
        """Un grup d'un bloc nou amb unes matèries que només es poden fer dilluns; retorna les franges."""
        dades.afegeix_bloc(self.db, 'CF U')
        with self.db:
            dades.desa(self.db, 'professorat', {'codi': 'P9'}, 'nova')
            dades.desa(self.db, 'grups', {'codi': 'Q1', 'bloc': 'CF U'}, 'nova')
        franges = [f['num'] for f in carrega.franges(self.db) if f['tipus'] == 'classe']
        for materia, hores in materies:
            carrega.desa(self.db, {'grup': 'Q1', 'materia': materia, 'profs': 'P9', 'hores': str(hores)})
            regles.desa_vetades(self.db, {'materia': materia,
                                          'vetades': [[d, f] for d in range(1, 5) for f in franges]})
        return franges

    def test_les_hores_limitades_passen_davant_de_repartir_en_dies_diferents(self):
        self.nomes_dilluns(('TAL', 3))
        genera.genera(self.db, 'CF U', segons=8)
        self.assertEqual({s['dia'] for s in self.sessions()}, {0})

    def test_diu_quan_les_hores_de_les_materies_impedeixen_l_horari(self):
        franges = self.nomes_dilluns(('TAL', 1), ('MAT', 1))
        for materia in ('TAL', 'MAT'):  # totes dues, només dilluns a primera
            regles.desa_vetades(self.db, {'materia': materia, 'vetades': [
                [d, f] for d in range(5) for f in franges if (d, f) != (0, 1)]})
        with self.assertRaisesRegex(dades.Error, 'Matèries a certes hores'):
            genera.genera(self.db, 'CF U', segons=3)
        regles.desa_vetades(self.db, {'materia': 'TAL', 'vetades': [[d, f] for d in range(5) for f in franges]})
        with self.assertRaisesRegex(dades.Error, 'TAL no té cap hora possible'):
            plantejament.problema(self.db, 'CF U')

    def sessio_llarga(self, hores, repartiment=None, torn='mati', **hores_del_grup):
        """Un grup d'un bloc nou amb una matèria de sessions llargues (de sèrie, una sola sessió)."""
        dades.afegeix_bloc(self.db, 'CF U')
        with self.db:
            dades.desa(self.db, 'professorat', {'codi': 'P9'}, 'nova')
            dades.desa(self.db, 'grups', {'codi': 'Q1', 'bloc': 'CF U'}, 'nova')
        carrega.desa(self.db, {'grup': 'Q1', 'materia': 'TAL', 'profs': 'P9', 'hores': str(hores),
                               'repartiment': repartiment or str(hores)})
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': 'Q1', 'torn': torn, **hores_del_grup})

    def test_als_cicles_una_sessio_llarga_pot_saltar_l_esbarjo(self):
        self.assertEqual([regles.travessa_esbarjo(self.db, b) for b in (BLOC, CICLES)], [False, True])
        self.sessio_llarga(5, torn='tarda')  # a la tarda hi ha tres hores, l'esbarjo i tres més
        genera.genera(self.db, 'CF U')
        sessions = self.sessions()
        self.assertEqual(len({s['dia'] for s in sessions}), 1)
        franges = sorted(s['franja'] for s in sessions)
        self.assertIn(franges, ([7, 8, 9, 10, 11], [8, 9, 10, 11, 12]))
        regles.desa_esbarjo(self.db, {'bloc': 'CF U', 'travessa': False})
        with self.assertRaisesRegex(dades.Error, '5 hores seguides, sense esbarjo'):
            genera.genera(self.db, 'CF U')

    def test_dues_sessions_llargues_van_al_mateix_dia_si_no_hi_ha_mes_remei(self):
        self.sessio_llarga(4, '2+2')
        franges = [f['num'] for f in carrega.franges(self.db) if f['tipus'] == 'classe']
        with self.db:  # en un altre bloc, P9 ja està ocupat de dimarts a divendres
            self.db.executemany('insert into sessio(bloc, dia, franja, grup, materia, profs, aula) '
                                'values(?,?,?,?,?,?,?)', [
                (BLOC, dia, franja, '1A', 'MAT', 'P9', '') for dia in range(1, 5) for franja in franges])
        genera.genera(self.db, 'CF U', segons=8)
        self.assertEqual({s['dia'] for s in self.sessions() if s['bloc'] == 'CF U'}, {0})

    def test_una_sessio_no_passa_del_mati_a_la_tarda(self):
        self.sessio_llarga(3, torn='tot', desde='5', fins='8')  # dues hores de matí i dues de tarda
        with self.assertRaisesRegex(dades.Error, 'no té 3 hores seguides'):
            plantejament.problema(self.db, 'CF U')

    def test_les_guardies(self):
        dades.afegeix_bloc(self.db, 'CF U')
        with self.db:  # un horari posat a mà: P8 fa la primera hora de dilluns i P9 la segona
            self.db.executemany('insert into sessio(bloc, dia, franja, grup, materia, profs, aula) '
                                'values(?,?,?,?,?,?,?)', [
                ('CF U', 0, 1, 'Q1', 'TAL', 'P8', ''), ('CF U', 0, 2, 'Q2', 'TAL', 'P9', '')])
        self.assertEqual(sense_grup.demanades(self.db, 'CF U'), 2)
        self.assertEqual(sense_grup.demanades(self.db, BLOC), 4)
        guardies, mancances = sense_grup.reparteix(self.db)
        self.assertEqual(guardies, [('CF U', 0, 1, 'P9'), ('CF U', 0, 2, 'P8')])
        self.assertEqual(mancances, {('CF U', 0, 1): 1, ('CF U', 0, 2): 1})
        sense_grup.desa_guardies(self.db, {'bloc': 'CF U', 'docents': '1', 'maxim': '3'})
        self.assertEqual(sense_grup.reparteix(self.db)[1], {})
        sense_grup.desa_guardies(self.db, {'bloc': 'CF U', 'docents': '1', 'maxim': '0'})
        self.assertEqual(sense_grup.reparteix(self.db)[0], [])
        files = vistes.graella(self.db, 'CF U', 'guardia', 'Guàrdies')['files']
        self.assertEqual(files[0]['caselles'][0], [['Ningú', 'En falten 1']])

    def dies_de(self, docent):
        """Per a cada dia, les posicions (sense comptar esbarjos) on el docent té classe."""
        posicio = {f['num']: i for i, f in enumerate(
            f for f in carrega.franges(self.db) if f['tipus'] == 'classe')}
        dies = {}
        for s in self.sessions():
            if docent in carrega._separa(s['profs']):
                dies.setdefault(s['dia'], set()).add(posicio[s['franja']])
        return dies

    def forats(self, docent):
        return sum(max(d) - min(d) + 1 - len(d) for d in self.dies_de(docent).values())

    def test_genera_tots_els_blocs_alhora(self):
        # El mateix nom d'«Alhora» a un altre bloc no ajunta les classes.
        carrega.desa(self.db, {'grup': 'CF1', 'materia': 'MAT', 'profs': 'P3', 'hores': '3', 'alhora': 'OPT'})
        self.assertEqual(genera.genera(self.db)['blocs'], [BLOC, CICLES])
        sessions = self.sessions()
        self.assertEqual({s['bloc'] for s in sessions}, {BLOC, CICLES})
        for docent in ('P1', 'P2', 'P3'):
            fa = {}
            for s in sessions:
                if s['profs'] == docent:
                    fa.setdefault((s['dia'], s['franja']), set()).add((s['bloc'], s['materia']))
            self.assertTrue(all(len(x) == 1 or {b for b, _ in x} == {BLOC} for x in fa.values()), fa)
        for bloc in (BLOC, CICLES):
            self.assertFalse(vistes.estat(self.db, bloc)['generat']['canviat'])

    def test_cap_materia_passa_de_les_hores_al_dia(self):
        carrega.desa(self.db, {'grup': 'CF1', 'materia': 'LLE', 'profs': '', 'hores': '11'})  # 6 blocs, 5 dies
        genera.genera(self.db)
        per_dia = {}
        for s in self.sessions():
            per_dia.setdefault((s['grup'], s['materia'], s['dia']), []).append(s['franja'])
        for (grup, materia, _), franges in per_dia.items():
            if grup != 'CF1':
                self.assertLessEqual(len(franges), 2 if materia == 'MAT' else 1, (grup, materia))
            elif materia == 'LLE':
                self.assertLessEqual(len(franges), 3)
        self.assertFalse([p for p in retocs.Horari(self.db, BLOC).pendents() if "vegada" in str(p)])

    def desdobla(self, hores_sencer=2, hores_part=3, fins='5'):
        """SA i SB es parteixen: SAA és de SA, SBB és de SB i SAB té alumnes de tots dos."""
        bloc = 'CF Desdoblats'
        dades.afegeix_bloc(self.db, bloc)
        with self.db:
            for n, codi in enumerate(('SA', 'SB', 'SAA', 'SBB', 'SAB')):
                dades.desa(self.db, 'grups', {'codi': codi, 'bloc': bloc}, 'nova')
                dades.desa(self.db, 'professorat', {'codi': f'D{n}'}, 'nova')
        for n, (codi, origens) in enumerate((('SA', ''), ('SB', ''), ('SAA', 'SA'), ('SBB', 'SB'), ('SAB', 'SA, SB'))):
            carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': codi, 'torn': 'mati', 'fins': fins,
                                            'primera': '1', 'origens': origens})
            for materia in ('TAL', 'MAT'):
                carrega.desa(self.db, {'grup': codi, 'materia': materia, 'profs': f'D{n}',
                                       'hores': str(hores_part if origens else hores_sencer)})
        return bloc

    def test_els_desdoblaments_no_se_solapen_amb_el_grup_sencer(self):
        # 10 + 15 hores en 25: cada alumne té la setmana plena, i SA i SB han de coincidir sempre.
        bloc = self.desdobla(hores_sencer=5, hores_part=7)
        carrega.desa(self.db, {'grup': 'SAB', 'materia': 'LLE', 'profs': 'D4', 'hores': '1'})
        genera.genera(self.db, bloc)
        te = lambda g: {(s['dia'], s['franja']) for s in self.sessions() if s['grup'] == g}
        for sencer, part in (('SA', 'SAA'), ('SA', 'SAB'), ('SB', 'SBB'), ('SB', 'SAB')):
            self.assertFalse(te(sencer) & te(part), (sencer, part))
        self.assertEqual(te('SA'), te('SB'))
        self.assertEqual([p for p in retocs.Horari(self.db, bloc).pendents() if 'comparteixen' in p['text']], [])
        self.assertFalse(vistes.estat(self.db, bloc)['generat']['canviat'])
        # Treure un desdoblament canvia l'horari que caldria: ha de constar.
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': 'SAA', 'torn': 'mati', 'fins': '5', 'primera': '1',
                                        'origens': ''})
        self.assertTrue(vistes.estat(self.db, bloc)['generat']['canviat'])

    def test_les_hores_lliures_i_la_primera_hora_son_per_alumne(self):
        bloc = self.desdobla()
        genera.genera(self.db, bloc)
        for conjunt in (('SA', 'SAA'), ('SA', 'SAB'), ('SB', 'SBB'), ('SB', 'SAB')):
            for dia in range(5):
                hores = sorted(s['franja'] for s in self.sessions() if s['grup'] in conjunt and s['dia'] == dia)
                self.assertEqual(hores, list(range(1, len(hores) + 1)), (conjunt, dia))

    def test_diu_quan_les_hores_d_un_desdoblament_no_hi_caben(self):
        bloc = self.desdobla(hores_sencer=5, hores_part=8)
        with self.assertRaisesRegex(dades.Error, r'alumnes de SA que fan SAA tenen 26 hores \(10 \+ 16\).*caben 25'):
            genera.genera(self.db, bloc)
        self.assertEqual(sum('només n\'hi caben 25' in a for a in carrega.quadre(self.db)['avisos']), 4)

    def test_un_desdoblament_pot_tenir_un_altre_horari_que_el_grup_sencer(self):
        # SA acaba a la 3a hora i SAA pot arribar a la 5a: entre tots dos, 12 + 8 hores. Cadascú, dins les seves.
        bloc = self.desdobla(hores_sencer=4, hores_part=6)
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': 'SA', 'torn': 'mati', 'fins': '3', 'primera': '1'})
        genera.genera(self.db, bloc)
        te = lambda g: {(s['dia'], s['franja']) for s in self.sessions() if s['grup'] == g}
        self.assertFalse(te('SA') & te('SAA'))
        self.assertLessEqual({f for _, f in te('SA')}, {1, 2, 3})
        self.assertGreater(max(f for _, f in te('SAA')), 3)
        # I un de matí i l'altre de tarda.
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': 'SAA', 'torn': 'tarda', 'primera': '0'})
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': 'SA', 'torn': 'mati', 'primera': '0'})
        self.assertEqual(carrega.quadre(self.db)['avisos'], [])
        genera.genera(self.db, bloc, sense_forats=False)
        self.assertLessEqual({f for _, f in te('SA')}, {1, 2, 3, 4, 5, 6})
        self.assertGreater(min(f for _, f in te('SAA')), 6)

    def test_un_desdoblament_no_pot_anar_alhora_amb_el_grup_sencer(self):
        bloc = self.desdobla()
        for grup, docent in (('SA', 'D0'), ('SAA', 'D2')):
            carrega.desa(self.db, {'grup': grup, 'materia': 'LLE', 'profs': docent, 'hores': '1', 'alhora': 'X'})
        with self.assertRaisesRegex(dades.Error, 'SAA és un desdoblament de SA'):
            genera.genera(self.db, bloc)

    def test_regles_del_professorat(self):
        regles.desa_regles(self.db, {'forats': '2', 'minim': '2'})
        self.assertEqual(vistes.estat(self.db, BLOC)['regles'], {'forats': 2, 'minim': 2})
        genera.genera(self.db)
        for docent in ('P1', 'P2', 'P3'):
            self.assertLessEqual(self.forats(docent), 2, docent)
            self.assertTrue(all(len(d) >= 2 for d in self.dies_de(docent).values()), (docent, self.dies_de(docent)))
        self.assertFalse(vistes.estat(self.db, BLOC)['generat']['canviat'])
        regles.desa_regles(self.db, {'forats': '', 'minim': ''})
        self.assertTrue(vistes.estat(self.db, BLOC)['generat']['canviat'])
        with self.assertRaisesRegex(dades.Error, 'número'):
            regles.desa_regles(self.db, {'minim': '1'})

    def un_docent_a_dos_grups(self, bloc_b):
        """P9 fa una hora a Q1 (només pot ser a la franja 1) i una a Q2 (només a la franja 3)."""
        for bloc in ('CF U', bloc_b):
            if bloc not in dades.blocs(self.db):
                dades.afegeix_bloc(self.db, bloc)
        with self.db:
            dades.desa(self.db, 'professorat', {'codi': 'P9'}, 'nova')
            for codi, bloc in (('Q1', 'CF U'), ('Q2', bloc_b)):
                dades.desa(self.db, 'grups', {'codi': codi, 'bloc': bloc}, 'nova')
        for codi, franja in (('Q1', '1'), ('Q2', '3')):
            carrega.desa(self.db, {'grup': codi, 'materia': 'TAL', 'profs': 'P9', 'hores': '1'})
            carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': codi, 'torn': 'mati',
                                            'desde': franja, 'fins': franja})

    def test_sense_forats_de_vegades_no_hi_cap(self):
        self.un_docent_a_dos_grups('CF U')
        regles.desa_regles(self.db, {'minim': '2'})  # el mateix dia, amb una hora lliure entremig
        genera.genera(self.db, 'CF U')
        self.assertEqual((len(self.dies_de('P9')), self.forats('P9')), (1, 1))
        regles.desa_regles(self.db, {'minim': '2', 'forats': '0'})
        with self.assertRaisesRegex(dades.Error, 'regles del professorat'):
            genera.genera(self.db, 'CF U', segons=3)

    def test_el_minim_passa_davant_de_repartir_en_dies_diferents(self):
        # Tres hores soltes d'un docent i almenys dues al dia: han d'anar totes el mateix dia.
        dades.afegeix_bloc(self.db, 'CF U')
        with self.db:
            dades.desa(self.db, 'professorat', {'codi': 'P9'}, 'nova')
            dades.desa(self.db, 'grups', {'codi': 'Q1', 'bloc': 'CF U'}, 'nova')
        carrega.desa(self.db, {'grup': 'Q1', 'materia': 'TAL', 'profs': 'P9', 'hores': '3'})
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': 'Q1', 'torn': 'mati'})
        regles.desa_regles(self.db, {'minim': '2'})
        genera.genera(self.db, 'CF U', segons=8)
        self.assertEqual(len(self.dies_de('P9')), 1)

    def test_les_regles_compten_les_hores_dels_altres_blocs(self):
        self.un_docent_a_dos_grups('CF V')
        genera.genera(self.db, 'CF U')
        regles.desa_regles(self.db, {'minim': '2'})
        genera.genera(self.db, 'CF V')  # ha de posar la classe el dia que P9 ja ve
        self.assertEqual(len(self.dies_de('P9')), 1)
        regles.desa_regles(self.db, {'minim': '2', 'forats': '0'})
        with self.assertRaisesRegex(dades.Error, 'tots els blocs'):
            genera.genera(self.db, 'CF V', segons=3)

    def test_les_hores_de_cada_grup(self):
        # 1A no fa ni la primera ni l'última hora del matí.
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': '1A', 'torn': 'mati', 'aula': 'A1',
                                        'desde': '2', 'fins': '5', 'primera': '1'})
        grup = next(g for g in carrega.quadre(self.db)['grups'] if g['codi'] == '1A')
        self.assertEqual((grup['inici'], grup['final'], grup['disponibles']), ('09:35', '13:50', 20))
        genera.genera(self.db, BLOC)
        hores = {}
        for s in self.sessions():
            hores.setdefault((s['grup'], s['dia']), set()).add(s['franja'])
        for (grup, _), fa in hores.items():
            torn = [2, 3, 4, 5] if grup == '1A' else [1, 2, 3, 4, 5, 6]
            self.assertEqual(sorted(fa, key=torn.index), torn[:len(fa)], grup)

    def test_un_final_abans_del_comencament_no_es_desa(self):
        with self.assertRaisesRegex(dades.Error, 'cap hora de classe'):
            carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': '1A', 'torn': 'mati', 'desde': '5', 'fins': '2'})

    def test_diu_que_impedeix_l_horari_quan_no_tots_poden_comencar_a_primera_hora(self):
        # Onze grups amb dues hores de dos docents: hi ha deu primeres hores entre tots dos, i en calen onze.
        self.poques_hores(11, ('P8', 'P9'))
        with self.assertRaisesRegex(dades.Error, 'no ha de començar cada dia a primera hora'):
            genera.genera(self.db, 'CF Poques', segons=3)

    def test_avisa_si_les_dades_canvien(self):
        self.assertIsNone(vistes.estat(self.db, BLOC)['generat'])
        genera.genera(self.db, BLOC)
        self.assertFalse(vistes.estat(self.db, BLOC)['generat']['canviat'])
        carrega.desa(self.db, {'grup': '1A', 'materia': 'TAL', 'profs': 'P3', 'hores': '1'})
        self.assertTrue(vistes.estat(self.db, BLOC)['generat']['canviat'])


class ProvesComprovacions(Escola):
    def falla(self, text):
        with self.assertRaisesRegex(dades.Error, text):
            plantejament.problema(self.db, BLOC)

    def test_primera_hora_impossible_es_diu_sense_esperar(self):
        self.poques_hores(6, ('P9',))
        with self.assertRaisesRegex(dades.Error, 'El docent P9 és l.únic de Q00.*6 primeres hores'):
            plantejament.problema(self.db, 'CF Poques')
        # Amb un grup que no hagi de començar a primera hora, ja hi cap.
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': 'Q00', 'torn': 'tot', 'primera': '0'})
        plantejament.problema(self.db, 'CF Poques')

    def test_massa_hores(self):
        carrega.desa(self.db, {'grup': '1A', 'materia': 'TAL', 'profs': '', 'hores': '30'})
        self.falla('El grup 1A necessita 39 hores')

    def test_hores_al_dia_segons_el_bloc_i_la_materia(self):
        def parts():
            files = carrega.assignacions(self.db)
            bloc_de = dict(self.db.execute('select codi, bloc from grups'))
            per_id = plantejament.repartiments(self.db, files, bloc_de)
            return {(a['grup'], a['materia']): per_id[a['id']] for a in files}

        carrega.desa(self.db, {'grup': 'CF1', 'materia': 'LLE', 'profs': '', 'hores': '5'})
        abans = parts()
        self.assertEqual(abans['1A', 'LLE'], [1, 1, 1])  # ESO: una hora al dia
        self.assertEqual(abans['CF1', 'LLE'], [2, 2, 1])  # cicles: blocs de dues
        self.assertEqual(abans['1A', 'MAT'], [2, 1, 1])  # el repartiment escrit mana
        for materia, hores in (('LLE', '3'), ('FRA', '2')):
            dades.desa(self.db, 'materies', {'codi': materia, 'bloc': BLOC, 'hores_dia': hores}, 'edita')
        ara = parts()
        self.assertEqual((ara['1A', 'LLE'], ara['CF1', 'LLE']), ([3], [3, 2]))
        self.assertEqual((ara['1A', 'FRA'], ara['1A', 'ALE']), ([1, 1], [1, 1]))  # «Alhora»: la més curta mana
        with self.assertRaisesRegex(dades.Error, '1, 2 o 3'):
            dades.desa(self.db, 'materies', {'codi': 'LLE', 'bloc': BLOC, 'hores_dia': '5'}, 'edita')

    def test_alhora_amb_repartiments_diferents(self):
        for grup, repartiment in (('1B', '2'), ('1B', '1+1')):
            carrega.desa(self.db, {'grup': grup, 'materia': 'ALE' if repartiment == '2' else 'TAL', 'profs': '',
                                   'hores': '2', 'repartiment': repartiment, 'alhora': 'OPT'})
        self.falla('OPT')

    def test_alhora_ningu_a_dos_llocs(self):
        fila = {'grup': '1B', 'materia': 'ALE', 'hores': '2', 'alhora': 'OPT'}
        for profs, aula, text in (('P2', 'A2', 'P2 hauria de ser a la vegada'), ('P1', 'A3', None),
                                  ('', 'A1', 'docents diferents')):
            db_fila = {**fila, 'profs': profs, 'aula': aula}
            carrega.desa(self.db, db_fila)
            if text:
                self.falla(text)
            else:
                plantejament.problema(self.db, BLOC)
            with self.db:
                self.db.execute("delete from carrega where grup='1B' and materia='ALE'")
        carrega.desa(self.db, {**fila, 'profs': 'P2', 'aula': 'A1'})
        self.assertIn('P2 hi fa ALE i FRA', plantejament.problema(self.db, BLOC)['avisos'][0])

    def rotacio(self):
        """Tres matèries trimestrals que van rodant entre 1A i 1B, a la mateixa hora i amb els mateixos docents."""
        with self.db:
            for codi in ('MUS', 'PLA', 'TEC'):
                dades.desa(self.db, 'materies', {'codi': codi, 'bloc': BLOC}, 'nova')
        for grup, ordre in (('1A', ('MUS', 'PLA', 'TEC')), ('1B', ('PLA', 'TEC', 'MUS'))):
            for trimestre, materia in enumerate(ordre, 1):
                carrega.desa(self.db, {'grup': grup, 'materia': materia, 'hores': '2', 'alhora': 'ROT',
                                       'profs': {'MUS': 'P1', 'PLA': 'P2', 'TEC': 'P3'}[materia],
                                       'trimestre': str(trimestre)})

    def test_rotacio_trimestral(self):
        self.assertFalse(any('trimestre' in a for _, _, hi_son in plantejament.problema(self.db, BLOC)['activitats']
                             for a in hi_son))  # sense trimestres, els horaris fets no consten com a canviats
        self.rotacio()
        self.assertEqual(plantejament.problema(self.db, BLOC)['avisos'], [])
        quadre = carrega.quadre(self.db)
        self.assertEqual(quadre['avisos'], [])
        self.assertEqual([g['assignades'] for g in quadre['grups'] if g['codi'] == '1A'], [11])
        genera.genera(self.db, BLOC)
        rotacio = [s for s in self.sessions() if s['materia'] in ('MUS', 'PLA', 'TEC')]
        self.assertEqual(len({(s['dia'], s['franja']) for s in rotacio}), 2)  # tot va a les mateixes dues hores
        self.assertEqual(len(rotacio), 12)
        self.assertEqual({(s['grup'], s['aula']) for s in rotacio}, {('1A', 'A1'), ('1B', 'A2')})
        textos = [e[0] for f in vistes.graella(self.db, BLOC, 'grup', '1A')['files'] for c in f['caselles'] for e in c]
        self.assertIn('MUS · 1r trim.', textos)
        self.assertIn('TEC · 3r trim.', textos)

    def test_el_trimestre_es_descarrega_i_es_torna_a_importar(self):
        self.rotacio()
        abans = [(a['grup'], a['materia'], a['trimestre']) for a in carrega.assignacions(self.db)]
        contingut = exporta.excel(self.db, 'assignacions')
        with self.db:
            self.db.execute('update carrega set trimestre=0')
        carrega.importa(self.db, contingut)
        self.assertEqual([(a['grup'], a['materia'], a['trimestre']) for a in carrega.assignacions(self.db)], abans)
        with self.assertRaisesRegex(dades.Error, 'trimestre ha de ser'):
            carrega.desa(self.db, {'grup': '1A', 'materia': 'MAT', 'hores': '1', 'trimestre': '4'})

    def test_avisa_de_les_hores_que_queden_lliures_part_del_curs(self):
        carrega.desa(self.db, {'grup': '1A', 'materia': 'TAL', 'hores': '1', 'trimestre': '1'})
        carrega.desa(self.db, {'grup': '1B', 'materia': 'TAL', 'hores': '1', 'trimestre': '2', 'alhora': 'ROT'})
        avisos = carrega.quadre(self.db)['avisos']
        self.assertIn('1A · TAL és d\'un trimestre', avisos[0])
        self.assertIn('el grup 1B no hi té res al 1r i 3r trimestre', avisos[1])

    def test_sessio_massa_llarga_per_cabre_entre_esbarjos(self):
        carrega.desa(self.db, {'grup': '1A', 'materia': 'TAL', 'profs': '', 'hores': '3', 'repartiment': '3'})
        self.falla('3 hores seguides')

    def test_una_aula_usada_no_es_pot_esborrar(self):
        for codi in ('A1', 'A3'):
            with self.assertRaises(dades.Error):
                dades.esborra(self.db, 'aules', codi)

    def test_un_fitxer_anterior_guanya_la_columna_aula(self):
        cami = self.cami.parent / 'antic.db'
        antic = sqlite3.connect(cami)
        antic.execute('create table carrega(id integer primary key, grup text, materia text, profs text, '
                      'hores integer, repartiment text, alhora text)')
        antic.execute("insert into carrega values(1, '1A', 'MAT', '', 3, '', '')")
        antic.commit()
        antic.close()
        db = dades.obre(cami)
        self.assertEqual(carrega.assignacions(db)[0]['aula'], '')
        db.close()


class ProvesReunions(Escola):
    def reunio(self, **x):
        sense_grup.desa_fixa(self.db, {'nom': 'Claustre', 'dia': '2', 'franja': '1', 'tots': True, **x})

    def test_qui_hi_va(self):
        self.reunio(durada='2')
        self.reunio(nom='Equip directiu', dia='0', franja='2', tots=False, docents=['P2'])
        hores = sense_grup.dels_docents(self.db)
        self.assertEqual(sorted(hores), ['P1', 'P2', 'P3'])
        self.assertEqual(hores['P1'], {(2, 1): [('Claustre', 'Reunió')], (2, 2): [('Claustre', 'Reunió')]})
        self.assertEqual(hores['P2'][0, 2], [('Equip directiu', 'Reunió')])
        with self.assertRaisesRegex(dades.Error, 'Tria qui hi va'):
            self.reunio(tots=False)
        sense_grup.esborra_fixa(self.db, sense_grup.fixes(self.db)[0]['id'])
        self.assertEqual([r['nom'] for r in sense_grup.fixes(self.db)], ['Claustre'])

    @unittest.skipUnless(motor.troba_fet(), 'no hi ha el FET')
    def test_a_la_reunio_ni_classe_ni_guardia(self):
        self.reunio()
        regles.desa_regles(self.db, {'forats': '2'})
        genera.genera(self.db, segons=20)
        self.assertFalse([s for s in self.sessions() if (s['dia'], s['franja']) == (2, 1)])
        self.assertFalse([g for g in sense_grup.reparteix(self.db)[0] if g[1:3] == (2, 1)])
        files = vistes.graella(self.db, BLOC, 'docent', 'P1')['files']
        self.assertEqual(files[0]['caselles'][2], [['Claustre', 'Reunió']])
        self.assertIn('Claustre', [f[5] for f in vistes.llista_de_sessions(self.db)[1]])

    @unittest.skipUnless(motor.troba_fet(), 'no hi ha el FET')
    def test_una_reunio_a_la_tarda_no_compta_com_a_hores_lliures(self):
        # Els docents de matí tenen claustre a la tarda: amb «0 hores lliures» l'horari ha de sortir igualment.
        franges = [f['num'] for f in carrega.franges(self.db) if f['tipus'] == 'classe']
        self.reunio(franja=str(franges[-2]))
        regles.desa_regles(self.db, {'forats': '2'})
        p = plantejament.problema(self.db, BLOC)
        dimecres = {(2, i) for i, f in enumerate(p['franges']) if f['tipus'] == 'classe'}
        self.assertTrue(set(map(tuple, p['reunions']['P1'])) <= dimecres)
        genera.genera(self.db, BLOC, segons=20)

    def test_un_claustre_que_no_deixa_prou_hores_al_grup(self):
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': '1A', 'torn': 'mati', 'desde': '1', 'fins': '3'})
        for dia in range(5):
            self.reunio(dia=str(dia))
        carrega.desa(self.db, {'grup': '1A', 'materia': 'TAL', 'profs': 'P3', 'hores': '2'})  # ja en són 11
        with self.assertRaisesRegex(dades.Error, 'El grup 1A necessita 11 hores.*només n.hi caben 10'):
            plantejament.problema(self.db, BLOC)

    def test_la_descarrega_completa_les_recupera(self):
        self.reunio(durada='2')
        self.reunio(nom='Equip directiu', dia='0', franja='2', tots=False, docents=['P2', 'P3'])
        sense_ids = lambda db: [{k: v for k, v in r.items() if k != 'id'} for r in sense_grup.fixes(db)]
        with closing(dades.obre(self.cami.parent / 'nou.db')) as nou:
            exporta.importa_tot(nou, exporta.excel(self.db, 'tot'))
            self.assertEqual(sense_ids(nou), sense_ids(self.db))


class ProvesCarrecs(Escola):
    def carrec(self, codi='P1', nom='Tutoria', hores='2', tipus='lectiva', **x):
        carrecs.desa(self.db, {'codi': codi, 'nom': nom, 'hores': hores, 'tipus': tipus, **x})

    def test_un_carrec_amb_el_mateix_nom_no_es_repeteix(self):
        self.carrec()
        with self.assertRaisesRegex(dades.Error, 'ja té el càrrec'):
            self.carrec(nom='tutoria')
        ident = carrecs.tots(self.db)[0]['id']
        self.carrec(hores='1', id=ident)
        self.assertEqual([(c['nom'], c['hores']) for c in carrecs.tots(self.db)], [('Tutoria', 1)])
        with self.assertRaisesRegex(dades.Error, 'no existeix'):
            self.carrec(codi='P99')

    def test_la_importacio_substitueix_o_no_fa_res(self):
        self.carrec()
        titols = ['Docent', 'Càrrec', 'Hores', 'Compta com']
        r = carrecs.importa_files(self.db, [titols, ['p1', 'Tutoria', 1, 'Permanència'], ['P2', 'Biblioteca', 2, 'a part']])
        self.assertEqual((r['importades'], r['substituides']), (2, 1))
        self.assertEqual([(c['codi'], c['hores'], c['tipus']) for c in carrecs.tots(self.db)],
                         [('P1', 1, 'permanencia'), ('P2', 2, 'apart')])
        with self.assertRaisesRegex(dades.Error, 'Fila 3'):
            carrecs.importa_files(self.db, [titols, ['P3', 'TIC', 1, 'Lectiva'], ['P3', 'Altre', 1, 'Potser']])
        self.assertEqual(len(carrecs.tots(self.db)), 2)

    @unittest.skipUnless(motor.troba_fet(), 'no hi ha el FET')
    def test_les_hores_van_a_hores_lliures(self):
        sense_grup.desa_fixa(self.db, {'nom': 'Claustre', 'dia': '2', 'franja': '1', 'tots': True})
        self.carrec(hores='3')
        genera.genera(self.db, segons=20)
        posades, sense_lloc = sense_grup.collocacio(self.db)
        self.assertEqual((len(posades), sense_lloc), (3, 0))
        hores = {(dia, franja) for dia, franja, _, _ in posades}
        self.assertEqual(len(hores), 3)
        ocupades = {(s['dia'], s['franja']) for s in self.sessions() if 'P1' in s['profs'].split(', ')}
        ocupades |= {(d, f) for _, d, f, p in sense_grup.reparteix(self.db)[0] if p == 'P1'}
        self.assertFalse(hores & (ocupades | {(2, 1)}))
        caselles = [c for f in vistes.graella(self.db, BLOC, 'docent', 'P1')['files'] for c in f['caselles']]
        self.assertEqual(sum(c.count(['Tutoria', 'Càrrec']) for c in caselles), 3)
        self.assertEqual([f[5] for f in vistes.llista_de_sessions(self.db)[1]].count('Tutoria'), 3)

    @unittest.skipUnless(motor.troba_fet(), 'no hi ha el FET')
    def test_la_permanencia_limita_les_guardies(self):
        genera.genera(self.db, segons=20)
        fetes = lambda: sum(p == 'P1' for _, _, _, p in sense_grup.reparteix(self.db)[0])
        self.assertGreater(fetes(), 0)
        self.carrec(nom='Biblioteca', hores='6', tipus='permanencia')
        self.assertEqual(fetes(), 0)
        p1 = next(d for d in carrega.quadre(self.db)['docents'] if d['codi'] == 'P1')
        self.assertEqual((p1['altres'], p1['permanencia'], p1['maxim_permanencia']), (6, 6, 6))
        self.carrec(nom='Biblioteca', hores='6', tipus='apart', id=carrecs.tots(self.db)[0]['id'])
        self.assertGreater(fetes(), 0)

    def test_la_mitja_jornada_te_mitja_permanencia(self):
        self.assertEqual([carrecs.maxim_permanencia(h) for h in (18, 12, 9, 0, 20)], [6, 4, 3, 0, 6])


@unittest.skipUnless(motor.troba_fet(), 'no hi ha el FET')
class ProvesVigencia(Escola):
    """Les dades poden canviar mentre el motor treballa: un horari fet amb dades antigues no s'ha de desar."""

    def setUp(self):
        super().setUp()
        genera.genera(self.db)
        self.abans = self.desat()

    def desat(self):
        return [sorted(self.db.execute(f'select * from {taula}').fetchall())
                for taula in ('sessio', 'generat', 'retoc')]

    def genera_amb_un_canvi(self, bloc, canvi):
        """Genera, i mentre el motor treballa algú altre fa `canvi` des d'una altra connexió."""
        col_loca_de_debo, fets = motor.col_loca, []

        def col_loca(*arguments, **opcions):
            llocs = col_loca_de_debo(*arguments, **opcions)
            if not fets:
                fets.append(True)
                with closing(dades.obre(self.cami)) as altra:
                    canvi(altra)
            return llocs

        with mock.patch.object(motor, 'col_loca', col_loca):
            return genera.genera(self.db, bloc)

    def descarta(self, bloc, canvi):
        with self.assertRaisesRegex(dades.Error, 'han canviat mentre es generava'):
            self.genera_amb_un_canvi(bloc, canvi)

    def test_si_canvia_la_carrega_es_conserva_l_horari_anterior(self):
        def canvi(db):
            with db:
                db.execute("update carrega set hores=5, repartiment='' where grup='1A' and materia='MAT'")
        for bloc in (BLOC, None):
            with self.subTest(bloc=bloc):
                with self.db:
                    self.db.execute("update carrega set hores=4, repartiment='2+1+1' where grup='1A' and materia='MAT'")
                self.descarta(bloc, canvi)
                self.assertEqual(self.desat(), self.abans)

    def test_si_s_esborra_el_que_calia_tambe_es_descarta(self):
        def canvi(db):
            with db:
                db.execute('delete from carrega')
        self.descarta(BLOC, canvi)
        self.assertEqual(self.desat(), self.abans)

    def test_si_un_altre_bloc_ocupa_el_mateix_docent_es_descarta(self):
        def canvi(db):  # P1 fa classe a tots dos blocs
            with db:
                db.execute("update sessio set franja=1, dia=0 where rowid=(select min(rowid) from sessio where bloc=?)",
                           (CICLES,))
        self.descarta(BLOC, canvi)
        propies = lambda desat: [s for s in desat[0] if s[0] == BLOC]
        self.assertEqual(propies(self.desat()), propies(self.abans))

    def test_un_retoc_fet_mentrestant_no_es_perd(self):
        def canvi(db):
            with db:
                db.execute("insert into retoc(bloc, canvis) values(?, '[]')", (BLOC,))
                db.execute('update generat set retocat=1 where bloc=?', (BLOC,))
        self.descarta(BLOC, canvi)
        self.assertEqual(self.db.execute('select count(*) from retoc').fetchone()[0], 1)

    def test_un_canvi_que_no_hi_te_res_a_veure_no_atura_res(self):
        def canvi(db):  # una aula nova, i una classe d'un docent que no és d'aquest bloc
            with db:
                dades.desa(db, 'aules', {'codi': 'A9'}, 'nova')
                dades.desa(db, 'professorat', {'codi': 'P9'}, 'nova')
                db.execute("update sessio set profs='P9', aula='A9' where bloc=?", (CICLES,))
        with self.db:  # l'altre bloc no comparteix ni docents ni aules amb aquest
            self.db.execute("update sessio set profs='P8', aula='A8' where bloc=?", (CICLES,))
        self.assertGreater(self.genera_amb_un_canvi(BLOC, canvi)['hores'], 0)
        self.assertFalse(vistes.estat(self.db, BLOC)['generat']['canviat'])

    def test_la_comprovacio_i_el_desament_van_junts(self):
        problema, vistos = plantejament.problema, []

        def mira(db, *blocs):
            if vistos:  # la segona vegada: s'està comprovant si res no ha canviat
                with closing(sqlite3.connect(self.cami, timeout=0)) as altra:
                    vistos.append(altra.execute('select count(*) from sessio').fetchone()[0])  # consultar, sí
                    with self.assertRaisesRegex(sqlite3.OperationalError, 'locked'):
                        altra.execute("update carrega set hores=1")  # canviar, no
                self.assertEqual(self.desat(), self.abans)  # i encara no s'ha tocat l'horari
            vistos.append(None)
            return problema(db, *blocs)

        mira_un_cop = iter([mira, mira])
        with mock.patch.object(plantejament, 'problema', lambda db, *b: next(mira_un_cop, problema)(db, *b)):
            genera.genera(self.db, BLOC)
        self.assertEqual(len(vistos), 3)


@unittest.skipUnless(motor.troba_fet(), 'no hi ha el FET')
class ProvesAtura(Escola):
    def setUp(self):
        super().setUp()
        genera.genera(self.db, BLOC)
        self.abans = self.db.execute('select * from sessio').fetchall()

    def atura(self, col_loca, *mes):
        with mock.patch.object(motor, 'col_loca', col_loca), self.assertRaisesRegex(dades.Error, 'Has aturat'):
            genera.genera(self.db, BLOC, True, 5, *mes)
        self.assertEqual(self.db.execute('select * from sessio').fetchall(), self.abans)

    def test_aturar_mata_el_motor_i_conserva_l_horari(self):
        """Un motor que no acabaria mai: en aturar-lo no ha de quedar en marxa."""
        engegats, control, de_debo = [], motor.Control(), motor.col_loca
        popen = subprocess.Popen

        def etern(_, **opcions):
            engegats.append(popen([sys.executable, '-c', 'import time; time.sleep(60)'], **opcions))
            threading.Timer(.3, control.atura).start()
            return engegats[-1]

        inici = time.monotonic()
        with mock.patch.object(motor.subprocess, 'Popen', etern):
            self.atura(de_debo, control)
        self.assertLess(time.monotonic() - inici, 10)
        self.assertEqual(len(engegats), 1)  # no en prova cap més
        self.assertIsNotNone(engegats[0].poll())

    def test_aturar_mentre_es_busca_per_que_no_surt(self):
        control = motor.Control()

        def no_surt(*_, control, **__):
            if control.fase == genera.BUSCANT_PERQUE:
                control.atura()
            control.comprova()

        with mock.patch.object(motor, 'col_loca', no_surt), self.assertRaisesRegex(dades.Error, 'Has aturat'):
            genera.genera(self.db, BLOC, True, 5, control)

    def test_aturar_a_l_ultim_moment_no_desa_res(self):
        control, de_debo = motor.Control(), motor.col_loca

        def surt_i_s_atura(*arguments, **opcions):
            llocs = de_debo(*arguments, **opcions)
            control.atura()
            return llocs

        self.atura(surt_i_s_atura, control)

    def test_aturar_mentre_es_desa_ho_desfa_o_diu_que_no_hi_es_a_temps(self):
        control, empremta = motor.Control(), plantejament.empremta
        desat = lambda: [self.db.execute(f'select * from {x}').fetchall() for x in ('sessio', 'generat', 'retoc')]
        abans, respostes = desat(), []

        def atura_escrivint(p):  # es crida quan les sessions noves ja són escrites, abans de donar-les per bones
            respostes.append(control.atura())
            return empremta(p)

        with mock.patch.object(plantejament, 'empremta', atura_escrivint):
            self.atura(motor.col_loca, control)
        self.assertEqual((respostes, desat()), ([True], abans))

        control = motor.Control()
        genera.genera(self.db, BLOC, True, 5, control)
        self.assertFalse(control.atura())  # ja està desat: no es pot dir que s'ha aturat


class ProvesComprovacio(Escola):
    def punts(self):
        return {p['titol']: p['detalls'] for p in vistes.estat(self.db, BLOC)['comprovacio']}

    def test_aplega_el_que_no_quadra(self):
        abans = self.punts()
        self.assertNotIn('Assignacions sense docent', abans)
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': '1A', 'torn': 'mati', 'primera': '0', 'hores': '29'})
        with self.db:
            dades.desa(self.db, 'grups', {'codi': 'BUIT', 'nom': 'Grup buit', 'bloc': BLOC}, 'nova')
            dades.desa(self.db, 'aules', {'codi': 'X9'}, 'nova')
            self.db.execute("update carrega set profs='' where id=(select min(id) from carrega where grup='1A')")
            self.db.execute("update prof_hores set hores=1")
            self.db.execute("insert or replace into prof_hores(codi, hores) values('P1', 1)")
        punts = self.punts()
        self.assertEqual(punts['Grups sense cap assignació'], ['Grup buit'])
        self.assertTrue(any('de 29 h' in x for x in punts['Grups amb hores que no quadren']))
        self.assertEqual(len(punts['Assignacions sense docent']), 1)
        self.assertTrue(punts['Assignacions sense aula'])
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': '1A', 'torn': 'mati', 'primera': '0', 'aula': 'X9'})
        self.assertFalse(any(x.startswith('1A') for x in self.punts().get('Assignacions sense aula', [])))


class ProvesDesiderates(Escola):
    def demana(self, codi, **x):
        desiderates.desa(self.db, {'codi': codi, **x})

    def dies(self, docent):
        return {s['dia'] for s in self.sessions() if docent in s['profs'].split(', ')}

    def test_peticions_i_limit(self):
        self.demana('P3', lliure_dia='0', lliure_part='tarda', sense_primera='mati', hores=[[1, 1], [2, 2]])
        textos = [text for _, text, _, _ in desiderates.de_cadascu(self.db)['P3']]
        self.assertEqual(textos, ['Dilluns lliure (tarda)', 'Sense primera hora (matí)',
                                  'Dimarts 08:40', 'Dimecres 09:35'])
        with self.assertRaisesRegex(dades.Error, 'demana 5 hores lliures i el màxim és 4'):
            self.demana('P3', hores=[[d, 1] for d in range(5)])
        self.demana('P3')  # sense cap petició, es treu
        self.assertEqual(desiderates.totes(self.db), {})

    @unittest.skipUnless(motor.troba_fet(), 'no hi ha el FET')
    def test_obligatories_i_preferencies(self):
        self.demana('P3', lliure_dia='0', obliga_lliure=True)
        # Els grups comencen cada dia a primera hora i sense P2 no es pot: aquesta preferència no hi cap.
        self.demana('P2', sense_primera='mati')
        self.demana('P1', hores=[[4, 7]])
        resultat = genera.genera(self.db, BLOC, segons=8)
        self.assertEqual(resultat['incompleixen'], 1)
        self.assertNotIn(0, self.dies('P3'))
        fallen = desiderates.incompliments(self.db)
        self.assertEqual(fallen, {'P1': [], 'P2': [('Sense primera hora (matí)', False)], 'P3': []})
        self.assertFalse(vistes.estat(self.db, BLOC)['generat']['canviat'])
        self.demana('P2', sense_primera='mati', obliga_vores=True)
        self.assertTrue(vistes.estat(self.db, BLOC)['generat']['canviat'])
        with self.assertRaisesRegex(dades.Error, 'desiderata obligatòria'):
            genera.genera(self.db, BLOC, segons=3)

    def test_obligatories_que_no_deixen_prou_hores(self):
        for dia in ('0', '1', '2', '3', '4'):
            self.demana('P1', lliure_dia=dia, lliure_part='tarda' if dia > '0' else 'dia', obliga_lliure=True)
            if dia == '0':
                plantejament.problema(self.db, CICLES)  # quatre tardes: les 12 hores encara hi caben
        self.demana('P1', lliure_dia='0', sense_primera='tarda', sense_ultima='tarda',
                    obliga_lliure=True, obliga_vores=True)
        plantejament.problema(self.db, CICLES)
        self.assertEqual(len(desiderates.caselles_demanades(self.db, True)['P1']), 20)

    def test_les_guardies_respecten_les_desiderates(self):
        dades.afegeix_bloc(self.db, 'CF U')
        with self.db:
            self.db.executemany('insert into sessio(bloc, dia, franja, grup, materia, profs, aula) '
                                'values(?,?,?,?,?,?,?)', [
                                    ('CF U', 0, 1, 'Q1', 'TAL', 'P1', ''), ('CF U', 0, 2, 'Q1', 'TAL', 'P2', '')])
        sense_grup.desa_guardies(self.db, {'bloc': 'CF U', 'docents': '1', 'maxim': '5'})
        self.demana('P2', hores=[[0, 1]], obliga_hores=True)
        guardies, mancances = sense_grup.reparteix(self.db)
        self.assertEqual(guardies, [('CF U', 0, 2, 'P1')])
        self.assertEqual(mancances, {('CF U', 0, 1): 1})

    def test_excel(self):
        self.demana('P1', hores=[[0, 1], [0, 2]], lliure_dia='4', lliure_part='tarda', sense_ultima='mati',
                    obliga_lliure=True)
        abans = desiderates.totes(self.db)
        contingut = exporta.excel(self.db, 'desiderates')
        desiderates.esborra(self.db, 'P1')
        self.assertEqual(desiderates.importa_excel(self.db, contingut), {'importades': 1})
        self.assertEqual(desiderates.totes(self.db), abans)

        # Com sortiria d'un formulari; sense les columnes de direcció, el que era obligatori ho continua sent.
        r = desiderates.importa_files(self.db, [['Codi', 'Hores lliures [Dimarts]'], ['p1', '9:35; 8:40'],
                                                ['P2', '']])
        self.assertEqual(r, {'importades': 1})
        self.assertEqual(desiderates.totes(self.db)['P1']['hores'], [[1, 1], [1, 2]])
        self.assertTrue(desiderates.totes(self.db)['P1']['obliga_lliure'])

        abans = desiderates.totes(self.db)
        with self.assertRaisesRegex(dades.Error, '(?s)Fila 2: .*«7:00».*Fila 3: .*No existeix el docent'):
            desiderates.importa_files(self.db, [['Codi', 'Dilluns'], ['P2', '7:00'], ['P9', '8:40'], ['P3', '8:40']])
        self.assertEqual(desiderates.totes(self.db), abans)

    def test_un_curs_nou_no_copia_les_desiderates(self):
        self.demana('P1', sense_primera='mati')
        carpeta = self.cami.parent / 'horaris'
        abans = horaris.crea(carpeta, 'Institut Inventat', '2027-2028', contingut=exporta.excel(self.db, 'tot'))
        nou = horaris.crea(carpeta, 'Institut Inventat', '2028-2029', origen=abans)
        for ident, quantes in ((abans, 1), (nou, 0)):
            with closing(dades.obre(horaris.cami(carpeta, ident))) as db:
                self.assertEqual(len(desiderates.totes(db)), quantes)

    def test_la_descarrega_completa_recupera_les_regles(self):
        with self.db:
            dades.desa(self.db, 'professorat', {'codi': 'P1', 'departament': 'Ciències'}, 'edita')
        regles.desa_regles(self.db, {'forats': '0', 'minim': '2'})
        sense_grup.desa_guardies(self.db, {'bloc': CICLES, 'docents': '0', 'maxim': '7'})
        regles.desa_esbarjo(self.db, {'bloc': BLOC, 'travessa': True})
        sense_grup.desa_reunio(self.db, {'departament': 'Ciències', 'dia': '1', 'franja': '2'})
        regles.desa_vetades(self.db, {'materia': 'MAT', 'vetades': [[0, 1], [4, 2]]})
        desiderates.desa_limit(self.db, {'limit': '2'})

        def desades(db):
            return (regles.regles(db), sense_grup.maxim(db), desiderates.limit(db),
                    [(sense_grup.demanades(db, b), regles.travessa_esbarjo(db, b)) for b in (BLOC, CICLES)],
                    sense_grup.reunions(db), regles.vetades(db))

        with closing(dades.obre(self.cami.parent / 'nou.db')) as nou:
            exporta.importa_tot(nou, exporta.excel(self.db, 'tot'))
            self.assertEqual(desades(nou), desades(self.db))

    def test_un_excel_fet_en_un_idioma_s_importa_en_qualsevol_altre(self):
        self.addCleanup(idiomes.posa, 'ca')
        self.demana('P1', hores=[[0, 1]], obliga_hores=True, lliure_dia=2, lliure_part='tarda', sense_primera='mati')
        carrecs.desa(self.db, {'codi': 'P2', 'nom': 'Tutoria', 'hores': '1', 'tipus': 'permanencia'})
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': '1B', 'torn': 'tot', 'primera': '1', 'hores': '20'})
        sense_grup.desa_fixa(self.db, {'nom': 'Claustre', 'dia': '2', 'franja': '6', 'tots': True})
        regles.desa_regles(self.db, {'forats': '5', 'minim': '2'})
        regles.desa_esbarjo(self.db, {'bloc': BLOC, 'travessa': True})
        regles.desa_vetades(self.db, {'materia': 'MAT', 'vetades': [[0, 1], [3, 2]]})

        def contingut(db):
            llibre = openpyxl.load_workbook(io.BytesIO(exporta.excel(db, 'tot')))
            return {f.title: [list(x) for x in f.iter_rows(values_only=True)] for f in llibre.worksheets}

        original = contingut(self.db)
        for fet, obert in (('es', 'ca'), ('en', 'fr'), ('fr', 'en'), ('ca', 'es')):
            with self.subTest(fet=fet, obert=obert):
                idiomes.posa(fet)
                fitxers = {llista: exporta.excel(self.db, llista) for llista in ('tot', 'hores-grups', 'desiderates')}
                plantilles = [(carrega.plantilla(), carrega.importa), (carrecs.plantilla(), carrecs.importa_excel),
                              (carrega.plantilla_grups(), carrega.importa_grups)]
                idiomes.posa(obert)
                with closing(dades.obre(self.cami.parent / f'{fet}-{obert}.db')) as nou:
                    exporta.importa_tot(nou, fitxers['tot'])
                    carrega.importa_grups(nou, fitxers['hores-grups'])
                    desiderates.importa_excel(nou, fitxers['desiderates'])
                    for plantilla, importa_la in plantilles:  # només porten l'exemple
                        self.assertEqual(importa_la(nou, plantilla)['importades'], 0)
                    idiomes.posa('ca')
                    self.assertEqual(contingut(nou), original)

    def test_formulari_en_un_altre_idioma(self):
        full = [['Codi', 'Free hours [Monday]', 'Día libre'], ['P1', '8:40', 'martes']]
        self.assertEqual(desiderates.importa_files(self.db, full)['importades'], 1)
        d = desiderates.totes(self.db)['P1']
        self.assertEqual((d['hores'], d['lliure_dia']), ([[0, 1]], 1))

    def test_la_descarrega_completa_les_recupera(self):
        desiderates.desa_limit(self.db, {'limit': '6'})
        self.demana('P1', hores=[[d, 1] for d in range(5)] + [[0, 2]], obliga_hores=True)
        contingut = exporta.excel(self.db, 'tot')
        nou = dades.obre(self.cami.parent / 'nou.db')
        exporta.importa_tot(nou, contingut)
        self.assertEqual(desiderates.totes(nou), desiderates.totes(self.db))
        self.assertEqual(desiderates.limit(nou), 6)
        nou.close()


if __name__ == '__main__':
    unittest.main()
