"""Proves de les còpies de seguretat i de l'edició, amb dades inventades."""
import datetime
import http.client
import json
import os
import sqlite3
import sys
import threading
import time
import urllib.request
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

from test_dades import Base

from app import copies, dades, horaris, importa, registre, servidor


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


class ProvesCopiesMalmeses(Base):
    """Una còpia espatllada no ha d'aturar res, ni desaparèixer, ni fer malbé les dades d'ara."""

    def aula(self, codi):
        with self.db:
            dades.desa(self.db, 'aules', {'codi': codi, 'nom': 'Una aula amb un nom ben llarg ' * 20}, 'nova')

    def aules(self):
        with closing(dades.obre(self.cami)) as db:
            return [a['codi'] for a in dades.tot(db)['aules']]

    def omple(self):
        for i in range(40):  # prou dades perquè ocupin més d'una pàgina del fitxer
            self.aula(f'A{i:02}')

    def fitxer(self, nom):
        return copies.carpeta(self.cami) / nom

    def espatlla(self, nom, com='tallada'):
        fitxer = self.fitxer(nom)
        bytes_ = fitxer.read_bytes()
        if com == 'tallada':
            fitxer.write_bytes(bytes_[:len(bytes_) // 2])
        elif com == 'escombraries':
            fitxer.write_bytes(b'aixo no es cap base de dades' * 100)
        elif com == 'buida':
            fitxer.write_bytes(b'')
        else:  # s'obre bé, però té trossos de dins esborrats
            fitxer.write_bytes(bytes_[:4096 * 2] + b'\x07' * (len(bytes_) - 4096 * 2))
        return fitxer.read_bytes()

    COM = ('tallada', 'escombraries', 'buida', 'per dins')

    def test_se_segueixen_fent_copies(self):
        self.omple()
        for com in self.COM:
            with self.subTest(com=com):
                self.aula(f'NOVA {com}')
                nom = copies.fes(self.cami, 'manual')
                self.espatlla(nom, com)
                nova = copies.fes(self.cami, 'inici')
                self.assertIsNotNone(nova)  # l'última no serveix: en cal una de bona
                self.assertFalse(copies.malmesa(self.fitxer(nova)))
                self.assertTrue(self.fitxer(nom).exists())
                self.assertIsNone(copies.fes(self.cami, 'inici'))

    def test_el_programa_s_obre_i_ho_diu(self):
        horaris.anomena(self.cami.parent, 'prova', 'Institut Inventat', '2026-2027')
        self.omple()
        nom = copies.fes(self.cami, 'manual')
        self.espatlla(nom, 'escombraries')
        with mock.patch.object(sys, 'argv', ['horaria', '--dades', str(self.cami.parent), '--port', '0', '--sense-navegador']), \
                mock.patch.object(servidor, '_atura'), mock.patch.object(servidor.signal, 'signal'), \
                mock.patch.object(servidor.Servidor, 'serve_forever', side_effect=KeyboardInterrupt), \
                mock.patch('builtins.print'):
            servidor.main()
        files = [f for f in registre.llegeix(self.cami.parent) if nom in f[4]]
        self.assertEqual([(f[3], f[5]) for f in files], [('Còpia de seguretat malmesa', 'Error')])
        self.assertEqual([c['malmesa'] for c in copies.estat(self.cami)], [False, True])

    def test_es_recupera_una_d_anterior(self):
        self.aula('BONA')
        bona = copies.fes(self.cami, 'manual')
        self.omple()
        self.espatlla(copies.fes(self.cami, 'manual'), 'escombraries')
        copies.recupera(self.cami, bona)
        self.assertEqual(self.aules(), ['BONA'])

    def test_no_se_n_recupera_cap_de_malmesa(self):
        self.omple()
        self.aula('ARA')
        for com in self.COM:
            with self.subTest(com=com):
                nom = copies.fes(self.cami, 'manual')
                self.espatlla(nom, com)
                abans = self.cami.read_bytes()
                with self.assertRaisesRegex(dades.Error, 'malmesa'):
                    copies.recupera(self.cami, nom)
                self.assertEqual(self.cami.read_bytes(), abans)

    def test_les_malmeses_no_s_esborren_ni_treuen_lloc_a_les_bones(self):
        self.omple()
        espatllades = {}
        for i in range(3):
            self.aula(f'M{i}')
            nom = copies.fes(self.cami, 'importar')
            espatllades[nom] = self.espatlla(nom)
        for i in range(copies.MAXIM_AUTOMATIQUES + 2):
            self.aula(f'B{i}')
            copies.fes(self.cami, 'importar')
        for nom, contingut in espatllades.items():
            self.assertEqual(self.fitxer(nom).read_bytes(), contingut)
        self.assertEqual(sum(not c['malmesa'] for c in copies.estat(self.cami)), copies.MAXIM_AUTOMATIQUES)

    def test_si_falla_mentre_es_recupera_les_dades_es_queden_com_estaven(self):
        self.aula('ABANS')
        nom = copies.fes(self.cami, 'manual')
        self.omple()
        tenia = self.aules()
        with closing(sqlite3.connect(self.cami)) as altra:
            altra.execute('begin exclusive')  # un altre programa té el fitxer agafat i no es pot escriure
            with mock.patch.object(copies, 'fes'), mock.patch.object(copies, 'ESPERA', .3), \
                    self.assertRaisesRegex(dades.Error, 'no s\'han canviat'):
                copies.recupera(self.cami, nom)
        self.assertEqual(self.aules(), tenia)

    def a_mig_desar(self):
        """Deixa el fitxer i el seu diari com quedarien si l'ordinador s'apagués mentre es desa."""
        self.db.execute('pragma cache_size=1')
        self.db.execute('begin immediate')
        self.db.execute("update aules set nom=nom || 'a mig desar'")
        diari = self.cami.with_name(self.cami.name + '-journal')
        contingut = self.cami.read_bytes(), diari.read_bytes()
        self.db.rollback()
        self.db.close()
        self.cami.write_bytes(contingut[0])
        diari.write_bytes(contingut[1])
        return diari, contingut

    def test_si_ara_no_es_pot_acabar_de_desfer_no_es_perd_el_diari(self):
        self.omple()
        bona = copies.fes(self.cami, 'manual')
        diari, contingut = self.a_mig_desar()
        self.cami.chmod(0o444)  # sense permís per escriure, SQLite no pot desfer el canvi a mitges
        if os.access(self.cami, os.W_OK):
            self.skipTest('aquest usuari pot escriure a tot arreu')
        with self.assertRaisesRegex(dades.Error, 'no s\'han canviat'):
            copies.recupera(self.cami, bona)
        self.assertEqual((self.cami.read_bytes(), diari.read_bytes()), contingut)
        self.cami.chmod(0o644)
        self.assertEqual(len(self.aules()), 40)  # quan es pot, es desfà sol

    def test_unes_dades_irrecuperables_es_guarden_amb_el_diari(self):
        self.omple()
        bona = copies.fes(self.cami, 'manual')
        self.db.close()
        diari = self.cami.with_name(self.cami.name + '-journal')
        self.cami.write_bytes(b'aixo no es cap base de dades' * 100)
        diari.write_bytes(b'un diari que no serveix')
        connecta = copies._connecta

        def illegible(fitxer, **_):  # SQLite no arriba a mirar el diari: si pogués, l'aprofitaria o el trauria
            if fitxer != self.cami:
                return connecta(fitxer, **_)
            error = sqlite3.DatabaseError('malmès')
            error.sqlite_errorcode = sqlite3.SQLITE_CORRUPT
            raise error

        patch = mock.patch.object(copies, '_connecta', illegible)
        patch.start()
        self.addCleanup(patch.stop)
        with mock.patch.object(copies.os, 'replace', side_effect=[None, OSError]), self.assertRaises(dades.Error):
            copies.recupera(self.cami, bona)
        self.assertEqual(self.cami.read_bytes(), b'aixo no es cap base de dades' * 100)
        diari.write_bytes(b'un diari que no serveix')
        for f in copies.carpeta(self.cami).glob('*recuperar*'):
            f.unlink()
        copies.recupera(self.cami, bona)
        self.assertEqual(len(self.aules()), 40)
        self.assertFalse(diari.exists())
        [guardat] = copies.carpeta(self.cami).glob('*recuperar.db-journal')
        self.assertEqual(guardat.read_bytes(), b'un diari que no serveix')

    def test_una_copia_ocupada_no_es_malmesa_pero_tampoc_no_s_esborra(self):
        self.omple()
        nom = copies.fes(self.cami, 'importar')
        self.aula('NOVA')
        with mock.patch.object(copies, 'ESPERA', .05), closing(sqlite3.connect(self.fitxer(nom))) as altra:
            altra.execute('begin exclusive')
            self.assertEqual([c['malmesa'] for c in copies.estat(self.cami)], [False])
            with mock.patch.object(copies, 'MAXIM_AUTOMATIQUES', 0):
                copies.fes(self.cami, 'importar')
        self.assertEqual([c['nom'] for c in copies.llista(self.cami)], [nom])

    def test_mirar_una_copia_amb_diari_no_la_modifica(self):
        self.omple()
        bona = copies.fes(self.cami, 'manual')
        diari, contingut = self.a_mig_desar()
        nom = '20260101-080000-000000-recuperar.db'  # com la que es guarda quan les dades són irrecuperables
        for f, bytes_ in zip((self.fitxer(nom), self.fitxer(nom + '-journal')), contingut):
            f.write_bytes(bytes_)
        self.assertEqual([c['malmesa'] for c in copies.estat(self.cami) if c['nom'] == nom], [True])
        copies.fes(self.cami, 'inici')
        with self.assertRaises(dades.Error):
            copies.recupera(self.cami, nom)
        self.assertEqual((self.fitxer(nom).read_bytes(), self.fitxer(nom + '-journal').read_bytes()), contingut)
        copies.recupera(self.cami, bona)

    def test_en_substituir_es_respecten_els_bloquejos_i_els_permisos(self):
        nom = copies.fes(self.cami, 'manual')
        self.db.close()
        self.cami.write_bytes(b'')  # buit: es pot obrir, però no és cap horari
        with closing(sqlite3.connect(self.cami)) as altra:
            altra.execute('begin immediate')
            with mock.patch.object(copies, 'ESPERA', .3), self.assertRaisesRegex(dades.Error, 'no s\'han canviat'):
                copies.recupera(self.cami, nom)
        self.assertEqual(self.cami.read_bytes(), b'')
        dolent = b'aixo no es cap base de dades' * 100
        self.cami.write_bytes(dolent)
        self.cami.chmod(0o444)
        if os.access(self.cami, os.W_OK):
            self.skipTest('aquest usuari pot escriure a tot arreu')
        with self.assertRaisesRegex(dades.Error, 'no s\'han canviat'):
            copies.recupera(self.cami, nom)
        self.assertEqual(self.cami.read_bytes(), dolent)

    def test_recuperar_no_toca_els_fitxers_d_un_altre(self):
        nom = copies.fes(self.cami, 'manual')
        altre = self.cami.with_suffix('.part')
        altre.write_bytes(b'es d un altre')
        copies.recupera(self.cami, nom)
        self.db.close()
        self.cami.write_bytes(b'')
        copies.recupera(self.cami, nom)
        self.assertEqual(altre.read_bytes(), b'es d un altre')
        self.assertEqual(sorted(f.name for f in self.cami.parent.iterdir() if f.suffix == '.part'), [altre.name])

    def test_un_tall_de_corrent_mentre_es_desa_no_fa_desapareixer_l_horari(self):
        horaris.anomena(self.cami.parent, 'prova', 'Institut Inventat', '2026-2027')
        self.omple()
        tenia = self.aules()
        self.db.execute('pragma cache_size=1')
        self.db.execute('begin immediate')
        self.db.execute("update aules set nom=nom || 'a mig desar'")
        tallat = self.cami.with_name('tallat.db')  # el fitxer i el seu diari, tal com quedarien
        for final in ('', '-journal'):
            Path(f'{tallat}{final}').write_bytes(Path(f'{self.cami}{final}').read_bytes())
        self.db.rollback()
        self.assertIn('tallat', [h['id'] for h in horaris.llista(self.cami.parent)])
        self.assertFalse(copies.malmesa(tallat))
        with closing(dades.obre(tallat)) as db:
            self.assertEqual([a['codi'] for a in dades.tot(db)['aules']], tenia)
            self.assertFalse(any('mig desar' in a['nom'] for a in dades.tot(db)['aules']))

    def test_una_copia_o_unes_dades_ocupades_no_ho_deixen_penjat(self):
        self.aula('ABANS')
        nom = copies.fes(self.cami, 'manual')
        self.aula('ARA')
        for ocupat in (self.fitxer(nom), self.cami):
            with self.subTest(ocupat=ocupat.name), closing(sqlite3.connect(ocupat)) as altra:
                altra.execute('begin exclusive')
                errors = []

                def prova():
                    try:
                        copies.recupera(self.cami, nom)
                    except Exception as e:
                        errors.append(e)

                with mock.patch.object(copies, 'ESPERA', .3):
                    fil = threading.Thread(target=prova, daemon=True)
                    fil.start()
                    fil.join(5)
                    penjat = fil.is_alive()
                altra.rollback()
                fil.join(5)
                self.assertFalse(penjat)
                self.assertIsInstance(errors[0], dades.Error)
                self.assertRegex(str(errors[0]), 'no s\'han canviat')
        self.assertEqual(self.aules(), ['ABANS', 'ARA'])

    def test_unes_dades_malmeses_es_poden_substituir_per_una_copia(self):
        self.omple()
        bona = copies.fes(self.cami, 'manual')
        self.db.close()
        contingut = self.cami.read_bytes()
        espatllat = contingut[:4096 * 2] + b'\x07' * (len(contingut) - 4096 * 2)
        self.cami.write_bytes(espatllat)
        copies.recupera(self.cami, bona)
        self.assertEqual(len(self.aules()), 40)
        desada = next(c for c in copies.estat(self.cami) if c['motiu'] == 'recuperar')
        self.assertTrue(desada['malmesa'])  # tal com estava també es conserva, per si algú en pot treure res
        self.assertEqual(self.fitxer(desada['nom']).read_bytes(), espatllat)

    def test_si_la_copia_no_s_acaba_de_fer_no_en_queda_cap_a_mitges(self):
        def comprova():
            with mock.patch.object(copies.os, 'replace', side_effect=OSError), self.assertRaises(OSError):
                copies.fes(self.cami, 'manual')
            self.assertEqual(list(copies.carpeta(self.cami).iterdir()), [])

        comprova()
        diari = self.cami.with_name(self.cami.name + '-journal')
        diari.write_bytes(b'un diari')
        with mock.patch.object(copies, '_corrupta', return_value=True):  # la còpia tal com està, amb el diari
            comprova()
        self.assertEqual(diari.read_bytes(), b'un diari')
        diari.unlink()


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

    def test_es_recupera_encara_que_les_dades_d_ara_siguin_illegibles(self):
        with self.db:
            dades.desa(self.db, 'aules', {'codi': 'A1'}, 'nova')
        self.db.close()
        nom = copies.fes(self.cami, 'manual')
        self.cami.write_bytes(b'aixo no es cap base de dades' * 100)
        self.envia('/api/recupera?h=prova', {'nom': nom})
        self.assertEqual([a['codi'] for a in json.loads(self.llegeix('/api/dades?h=prova'))['aules']], ['A1'])

    def test_un_horari_illegible_surt_a_la_llista_si_te_copies(self):
        carpeta = self.cami.parent
        horaris.anomena(carpeta, 'prova', 'Institut Inventat', '2026-2027')
        self.db.close()
        copies.fes(self.cami, 'manual')
        (carpeta / 'sense-copies.db').write_bytes(b'un altre fitxer')
        for contingut in (b'aixo no es cap base de dades' * 100, b''):
            self.cami.write_bytes(contingut)
            [horari] = json.loads(self.llegeix('/api/horaris'))
            self.assertEqual(horari, {'id': 'prova', 'institut': 'Institut Inventat', 'curs': '2026-2027', 'malmes': True})
            self.assertEqual(self.cami.read_bytes(), contingut)  # mirar-ho no canvia res
        [copia, *_] = [c for c in json.loads(self.llegeix('/api/copies?h=prova')) if not c['malmesa']]
        self.envia('/api/recupera?h=prova', {'nom': copia['nom']})
        [horari] = json.loads(self.llegeix('/api/horaris'))
        self.assertEqual((horari['institut'], horari.get('malmes')), ('Institut Inventat', None))

    def test_una_copia_ocupada_no_impedeix_veure_la_llista(self):
        carpeta = self.cami.parent
        horaris.anomena(carpeta, 'prova', 'Institut Inventat', '2026-2027')
        sa = horaris.crea(carpeta, 'Un Altre', '2026-2027')
        copies.fes(self.cami, 'manual')
        ocupada = copies.carpeta(self.cami) / copies.fes(self.cami, 'manual')
        amb_diari = copies.carpeta(self.cami) / '20990101-080000-000000-manual.db'  # la més nova, i a mig desar
        self.db.execute('pragma cache_size=1')
        self.db.execute('begin immediate')
        self.db.executemany('insert into aules values(?,?)', [(f'A{i}', 'x' * 500) for i in range(200)])
        for final in ('', '-journal'):
            Path(f'{amb_diari}{final}').write_bytes(Path(f'{self.cami}{final}').read_bytes())
        self.db.rollback()
        self.db.close()
        abans = amb_diari.read_bytes()
        self.cami.write_bytes(b'dolent' * 500)
        with mock.patch.object(copies, 'ESPERA', .05), closing(sqlite3.connect(ocupada)) as altra:
            altra.execute('begin exclusive')
            llista = json.loads(self.llegeix('/api/horaris'))
        self.assertEqual([(h['id'], h.get('malmes')) for h in llista], [(sa, None), ('prova', True)])
        self.assertEqual(amb_diari.read_bytes(), abans)
        self.assertTrue(Path(f'{amb_diari}-journal').exists())

    def test_un_horari_ocupat_no_es_malmes_i_es_mira_un_sol_cop(self):
        copies.fes(self.cami, 'manual')
        with mock.patch.object(horaris, '_llegeix', side_effect=sqlite3.OperationalError('ocupat')) as llegeix:
            self.assertEqual(json.loads(self.llegeix('/api/horaris')), [])
        self.assertEqual(llegeix.call_count, 1)

    def test_el_nom_d_un_horari_malmes_continua_ocupat(self):
        carpeta = self.cami.parent
        horaris.anomena(carpeta, 'prova', 'Institut Inventat', '2026-2027')
        self.db.close()
        copies.fes(self.cami, 'manual')
        self.cami.write_bytes(b'dolent' * 500)
        with self.assertRaisesRegex(dades.Error, 'Ja hi ha un horari'):
            horaris.crea(carpeta, 'institut inventat', '2026-2027')
        with mock.patch.object(copies, 'malmesa') as malmesa:  # si només calen els bons, no es miren les còpies
            self.assertEqual(horaris.llista(carpeta), [])
        malmesa.assert_not_called()

    def test_una_copia_amb_una_data_impossible_no_fa_nosa(self):
        nom = copies.fes(self.cami, 'manual')
        (copies.carpeta(self.cami) / '20261301-080000-000000-manual.db').write_bytes(b'')
        self.assertEqual([c['nom'] for c in copies.llista(self.cami)], [nom])

    def test_la_llista_diu_quines_estan_malmeses(self):
        self.envia('/api/copia?h=prova', {})
        [copia] = json.loads(self.llegeix('/api/copies?h=prova'))
        self.assertFalse(copia['malmesa'])
        (copies.carpeta(self.cami) / copia['nom']).write_bytes(b'res')
        [copia] = json.loads(self.llegeix('/api/copies?h=prova'))
        self.assertTrue(copia['malmesa'])

    def test_recorda_desar_una_copia_fora_de_l_ordinador(self):
        def recordatori():
            return json.loads(self.llegeix('/api/copia-fora?h=prova'))

        def fa_dies(dies):
            fitxer = copies.carpeta(self.cami) / 'descarrega.json'
            anotat = json.loads(fitxer.read_text())
            anotat['quan'] = (datetime.date.today() - datetime.timedelta(dies)).isoformat()
            fitxer.write_text(json.dumps(anotat))

        def canvia(materia):
            with closing(dades.obre(self.cami)) as db, db:
                db.execute("insert into carrega(grup, materia, profs, hores) values('1A', ?, '', 1)", (materia,))

        self.assertEqual(recordatori(), {'cal': False, 'dies': None})  # encara no hi ha feina feta
        canvia('M1')
        self.assertEqual(recordatori(), {'cal': True, 'dies': None})
        for cami in ('/copia?h=prova', '/exporta?h=prova&llista=tot'):
            with self.subTest(cami):
                self.llegeix(cami)
                for _ in range(100):  # s'apunta just després d'enviar el fitxer
                    if recordatori()['dies'] == 0:
                        break
                    time.sleep(.05)
                self.assertEqual(recordatori(), {'cal': False, 'dies': 0})
                fa_dies(20)
                self.assertEqual(recordatori(), {'cal': False, 'dies': 20})  # res no ha canviat
                canvia(cami)
                self.assertEqual(recordatori(), {'cal': True, 'dies': 20})
                fa_dies(13)
                self.assertFalse(recordatori()['cal'])
        with mock.patch.object(servidor.Peticio, '_descarrega', side_effect=BrokenPipeError):  # no ha arribat sencer
            with self.assertRaises((OSError, http.client.HTTPException)):
                self.llegeix('/copia?h=prova')
        self.assertEqual(recordatori()['dies'], 13)
        self.llegeix('/exporta?h=prova&llista=aules')  # una sola llista no és una còpia
        self.assertEqual(recordatori()['dies'], 13)
        self.assertEqual(copies.llista(self.cami), [])  # l'anotació no es confon amb cap còpia

    def test_les_copies_descarregades_porten_la_data_i_l_hora(self):
        for cami, final in (('/copia?h=prova', r'\.db'), ('/exporta?h=prova&llista=tot', r'_.+\.xlsx')):
            with self.subTest(cami), urllib.request.urlopen(self.adreca + cami) as resposta:
                self.assertRegex(resposta.headers['Content-Disposition'],
                                 r'filename="prova_\d{4}-\d\d-\d\d_\d\d-\d\d-\d\d' + final + '"')

    def test_descarregar_les_dades(self):
        self.assertTrue(self.llegeix('/copia?h=prova').startswith(b'SQLite format 3'))


if __name__ == '__main__':
    unittest.main()
