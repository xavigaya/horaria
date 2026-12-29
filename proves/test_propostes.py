"""Proves de les propostes d'horari per triar, amb una escola inventada."""
import io
import json
import unittest
from contextlib import closing
from unittest import mock

import openpyxl
from test_genera import BLOC, CICLES, Escola

from app import anterior, carrecs, dades, desiderates, exporta, genera, horaris, motor, plantejament, propostes, retocs, sense_grup, vistes


@unittest.skipUnless(motor.troba_fet(), 'no hi ha el FET')
class ProvesPropostes(Escola):
    def sessions(self):
        return sorted(self.db.execute('select * from sessio'))

    def llista(self, bloc=BLOC):
        return propostes.llista(self.db, bloc, genera.empremta)

    def tria(self, ident, clau=None):
        d_on = self.db.execute('select bloc from proposta where id=?', (ident,)).fetchone()
        clau = clau or (self.llista(d_on[0])['clau'] if d_on else '')
        return propostes.tria(self.db, ident, clau, genera.empremta)

    def test_no_canvia_res_fins_que_se_n_tria_una(self):
        self.assertIsNone(self.llista())
        genera.genera(self.db)
        d_abans = self.sessions()
        fases = []
        control = motor.Control()
        de_debo = motor.col_loca
        with mock.patch.object(motor, 'col_loca', lambda *a, **k: fases.append(control.proposta) or de_debo(*a, **k)):
            r = genera.genera(self.db, BLOC, quantes=3, control=control)
        self.assertEqual(fases, [(1, 3), (2, 3), (3, 3)])
        self.assertEqual(r['propostes'], 3)
        self.assertEqual(self.sessions(), d_abans)
        self.assertIsNone(vistes.estat(self.db, BLOC)['canvis'])  # tampoc no toca l'anterior
        ll = self.llista()
        self.assertEqual((ll['valides'], ll['blocs'], len(ll['files'])), (True, [BLOC], 4))
        self.assertEqual([(f['abans'], f['en_us']) for f in ll['files']], [(True, True)] + [(False, False)] * 3)
        self.assertIsNone(self.llista(CICLES))

        cicles = [s for s in d_abans if s[0] == CICLES]
        for quina in (2, 3, 0):  # se'n pot posar una, i després una altra, i tornar a la que hi havia
            self.assertEqual(self.tria(ll['files'][quina]['id']), {'blocs': [BLOC], 'anterior': True})
            ara = self.llista()
            self.assertTrue(ara['valides'])
            self.assertEqual([f['en_us'] for f in ara['files']], [i == quina for i in range(4)])
            self.assertEqual([s for s in self.sessions() if s[0] == CICLES], cicles)
            self.assertFalse(vistes.estat(self.db, BLOC)['generat']['canviat'])
        self.assertEqual(self.sessions(), d_abans)
        self.assertIsNotNone(vistes.estat(self.db, BLOC)['canvis'])

    def test_els_numeros_son_els_que_es_veuran_en_posar_la(self):
        desiderates.desa(self.db, {'codi': 'P2', 'sense_primera': 'mati'})  # no s'hi pot complir
        desiderates.desa(self.db, {'codi': 'P1', 'hores': [[0, 1]]})
        genera.genera(self.db, None, quantes=2, segons=10)
        ll = self.llista()
        self.assertEqual(ll['blocs'], sorted([BLOC, CICLES]))
        self.assertFalse(any(f['abans'] for f in ll['files']))  # no hi havia cap horari
        dades.afegeix_bloc(self.db, 'CF Buit')
        self.assertEqual(len(self.llista('CF Buit')['files']), len(ll['files']))
        self.assertFalse(self.tria(ll['files'][0]['id'])['anterior'])
        for f in ll['files']:
            self.tria(f['id'])
            e = [vistes.estat(self.db, b) for b in (BLOC, CICLES)]
            self.assertEqual(f['guardies'], sum(x['guardies']['falten'] for x in e))
            self.assertEqual(f['incompleixen'], len([1 for x in desiderates.incompliments(self.db).values() for _ in x]))
            greus = {p['text'] for b in (BLOC, CICLES) for p in retocs.Horari(self.db, b).pendents() if not p['lleu']}
            self.assertEqual(f['problemes'], len(greus))

    def test_els_numeros_segueixen_les_regles_d_ara(self):
        genera.genera(self.db, BLOC, quantes=2)
        sense_grup.desa_guardies(self.db, {'bloc': BLOC, 'docents': '0', 'maxim': '3'})
        self.assertEqual({f['guardies'] for f in self.llista()['files']}, {0})
        sense_grup.desa_guardies(self.db, {'bloc': BLOC, 'docents': '3', 'maxim': '0'})
        ll = self.llista()
        self.assertTrue(ll['valides'])  # les guàrdies es reparteixen després: les propostes continuen sent bones
        self.assertTrue(all(f['guardies'] > 0 for f in ll['files']))

    def test_diu_quins_blocs_es_quedarien_sense_horari(self):
        genera.genera(self.db, BLOC)
        genera.genera(self.db, None, quantes=2)
        files, clau = self.llista()['files'], self.llista()['clau']
        self.assertEqual([f['es_perd']['sense'] for f in files], [[], [], []])
        self.assertEqual([f['falten'] for f in files], [[CICLES], [], []])
        self.tria(files[1]['id'])  # ara també en tenen els cicles
        self.assertEqual([f['es_perd']['sense'] for f in self.llista()['files']], [[CICLES], [], []])
        d_ara = self.sessions()
        with self.assertRaisesRegex(dades.Error, 'ja no és el que veies'):  # confirmat des d'una pantalla antiga
            self.tria(files[0]['id'], clau)
        self.assertEqual(self.sessions(), d_ara)
        self.assertEqual(self.tria(files[0]['id']), {'blocs': [BLOC], 'anterior': True})

    def test_l_horari_d_abans_fet_amb_unes_altres_dades_es_distingeix(self):
        genera.genera(self.db, BLOC)
        with self.db:
            self.db.execute("update carrega set hores=2 where grup='1A' and materia='LLE'")
        genera.genera(self.db, BLOC, quantes=2)
        ll = self.llista()
        self.assertTrue(ll['valides'])
        self.assertEqual([f['antiga'] for f in ll['files']], [True, False, False])

    def test_avisa_si_es_perden_retocs(self):
        genera.genera(self.db, BLOC)
        genera.genera(self.db, BLOC, quantes=2)
        files, clau = self.llista()['files'], self.llista()['clau']
        self.assertEqual(files[1]['es_perd'], {'sense': [], 'retocats': []})
        with self.db:  # es retoca després de fer les propostes
            self.db.execute("update sessio set aula='A9' where rowid=(select min(rowid) from sessio where bloc=?)", (BLOC,))
            self.db.execute('update generat set retocat=1 where bloc=?', (BLOC,))
        retocat = self.sessions()
        self.assertEqual(self.llista()['files'][1]['es_perd']['retocats'], [BLOC])
        with self.assertRaisesRegex(dades.Error, 'ja no és el que veies'):
            self.tria(files[1]['id'], clau)
        self.assertEqual(self.sessions(), retocat)
        self.tria(files[1]['id'])

        genera.genera(self.db, BLOC, quantes=2)
        with self.db:
            self.db.execute('update generat set retocat=1 where bloc=?', (BLOC,))
        genera.genera(self.db, BLOC, quantes=2)  # els retocs ja són a la llista: s'hi pot tornar
        ll = self.llista()
        self.assertEqual((ll['files'][1]['es_perd']['retocats'], propostes.retocats(self.db, BLOC)['blocs']), ([], []))
        self.tria(ll['files'][1]['id'])  # ara els retocs només els guarda la primera de la llista
        genera.genera(self.db, CICLES, quantes=2)
        self.assertEqual([propostes.retocats(self.db, b)['blocs'] for b in (BLOC, CICLES, None)], [[BLOC], [], [BLOC]])
        abans, claus = self.llista(), propostes.retocats(self.db, BLOC)['claus']
        with mock.patch.object(motor, 'col_loca', side_effect=AssertionError('no ha de fer esperar')):
            with self.assertRaisesRegex(dades.Error, 'ja no és el que veies'):  # una altra pestanya ho ha canviat
                genera.genera(self.db, BLOC, quantes=2)
        self.assertEqual(self.llista(), abans)
        genera.genera(self.db, BLOC, quantes=2, confirmats=claus)
        self.assertNotEqual(self.llista(), abans)

    def test_cada_bloc_conserva_les_seves(self):
        genera.genera(self.db, BLOC, quantes=2)
        d_eso = self.llista()['files']
        genera.genera(self.db, CICLES, quantes=2)
        self.assertEqual([f['id'] for f in self.llista()['files']], [f['id'] for f in d_eso])
        self.assertEqual(self.llista(CICLES)['blocs'], [CICLES])
        genera.genera(self.db, None, quantes=2)  # les de tots els blocs les substitueixen totes
        self.assertEqual(self.llista(), self.llista(CICLES))

    def test_un_carrec_esborrat_no_torna(self):
        genera.genera(self.db, BLOC)
        with self.db:
            self.db.execute("insert into carrec(codi, nom, hores, tipus) values('P1', 'Tutoria', 1, 'lectiva')")
            self.db.execute("insert into carrec_fix(codi, nom, dia, franja, bloc) values('P1', 'Tutoria', 0, 1, ?)", (BLOC,))
        genera.genera(self.db, BLOC, quantes=2)
        files = self.llista()['files']
        self.tria(files[1]['id'])
        self.tria(files[0]['id'])
        self.assertTrue(self.db.execute('select 1 from carrec_fix').fetchone())
        carrecs.esborra(self.db, self.db.execute('select id from carrec').fetchone()[0])
        if self.llista()['valides']:
            self.tria(files[1]['id'])
            self.tria(files[0]['id'])
            self.assertTrue(self.llista()['files'][0]['en_us'])
        self.assertIsNone(self.db.execute('select 1 from carrec_fix').fetchone())

    def test_un_bloc_que_ja_no_te_assignacions_no_atura_la_consulta(self):
        genera.genera(self.db)
        with self.db:
            self.db.execute('delete from carrega where grup in (select codi from grups where bloc=?)', (CICLES,))
        genera.genera(self.db, None, quantes=2)
        files = self.llista()['files']
        self.assertEqual([(f['antiga'], f['falten'], f['es_perd']['sense']) for f in files],
                         [(True, [], []), (False, [], [CICLES]), (False, [], [CICLES])])
        d_abans = self.sessions()
        self.tria(files[1]['id'])
        canvis = vistes.estat(self.db, CICLES)['canvis']  # des del bloc que s'ha quedat sense, també s'hi pot tornar
        self.assertEqual(canvis['sense'], [])
        anterior.torna(self.db, canvis['clau'])
        self.assertEqual(self.sessions(), d_abans)

    def test_el_mateix_horari_fet_amb_les_dades_d_ara_es_pot_posar(self):
        genera.genera(self.db, BLOC)
        with self.db:
            self.db.execute("update generat set empremta='antiga' where bloc=?", (BLOC,))
            nou = anterior.d_ara(self.db, BLOC)
            nou['generat'] = [[*g[:3], plantejament.empremta(plantejament.problema(self.db, BLOC)), 0] for g in nou['generat']]
            propostes.desa(self.db, BLOC, [nou], genera.empremta(self.db, BLOC))
        vella, nova = self.llista()['files']
        self.assertEqual((vella['en_us'], nova['en_us']), (True, False))
        self.tria(nova['id'])
        self.assertFalse(vistes.estat(self.db, BLOC)['generat']['canviat'])

    def test_un_carrec_mogut_a_ma_tambe_fa_que_sigui_un_altre_horari(self):
        genera.genera(self.db, BLOC)
        genera.genera(self.db, BLOC, quantes=2)
        self.assertTrue(self.llista()['files'][0]['en_us'])
        with self.db:
            self.db.execute("insert into carrec_fix(codi, nom, dia, franja, bloc) values('P1', 'Tutoria', 0, 1, ?)", (BLOC,))
        self.assertFalse(any(f['en_us'] for f in self.llista()['files']))

    def test_amb_dades_noves_ja_no_valen(self):
        genera.genera(self.db, BLOC, quantes=2)
        ident = self.llista()['files'][0]['id']
        with self.db:
            self.db.execute("update carrega set hores=2 where grup='1A' and materia='LLE'")
        self.assertFalse(self.llista()['valides'])
        with self.assertRaisesRegex(dades.Error, 'Les dades han canviat'):
            self.tria(ident)
        self.assertEqual(self.sessions(), [])
        genera.genera(self.db, BLOC, quantes=2)  # les noves no reaprofiten els identificadors de les velles
        with self.assertRaisesRegex(dades.Error, 'ja no hi és'):
            self.tria(ident)

    def test_respecta_les_classes_fixades(self):
        genera.genera(self.db)
        retocs.fixa(self.db, BLOC, [self.db.execute("select rowid from sessio where grup='1A' and materia='LLE'").fetchone()[0]], True)
        fixes = [s for s in self.sessions() if s[-1]]
        genera.genera(self.db, BLOC, quantes=2)
        for f in self.llista()['files']:
            self.tria(f['id'])
            self.assertEqual([s for s in self.sessions() if s[-1]], fixes)

    def test_si_s_atura_es_conserven_les_que_hi_havia(self):
        genera.genera(self.db, BLOC, quantes=2)
        abans = self.llista()
        control, de_debo = motor.Control(), motor.col_loca

        def col_loca(*a, **k):
            if control.proposta == (2, 2):
                control.atura()
            return de_debo(*a, **k)

        with mock.patch.object(motor, 'col_loca', col_loca), self.assertRaisesRegex(dades.Error, 'Has aturat'):
            genera.genera(self.db, BLOC, quantes=2, control=control)
        self.assertEqual(self.llista(), abans)

    def test_si_una_no_surt_es_queden_les_altres(self):
        de_debo, fetes = motor.col_loca, []

        def col_loca(*a, **k):
            fetes.append(1)
            return None if len(fetes) == 2 else de_debo(*a, **k)

        with mock.patch.object(motor, 'col_loca', col_loca):
            self.assertEqual(genera.genera(self.db, BLOC, quantes=3)['propostes'], 2)

    def test_quantes_en_deixa_demanar(self):
        for quantes in (0, 6, 'moltes', None):
            with self.assertRaisesRegex(dades.Error, 'entre 1 i 5'):
                genera.genera(self.db, BLOC, quantes=quantes)

    def test_no_passen_a_un_horari_nou_ni_sobreviuen_a_un_bloc(self):
        genera.genera(self.db, None, quantes=2)
        ident = horaris.crea(self.cami.parent, 'Institut Nou', '2030-2031', origen=self.cami.stem)
        with closing(dades.obre(horaris.cami(self.cami.parent, ident))) as nou:
            self.assertFalse(nou.execute('select 1 from proposta').fetchone())
        dades.afegeix_bloc(self.db, 'CF Buit')
        dades.esborra_bloc(self.db, 'CF Buit')
        self.assertIsNotNone(self.llista())  # les dels altres blocs no es toquen


class ProvesSenseMotor(Escola):
    def test_les_repetides_nomes_hi_surten_un_cop(self):
        una = {'carrec_fix': [], 'sessio': [(0, BLOC, 0, 1, '1A', 'MAT', 'P1', 'A1', 0, 0)]}
        mateixa = {'carrec_fix': [], 'sessio': [(9, BLOC, 0, 1, '1A', 'MAT', 'P1', 'A1', 0, 1)]}
        altra = {'carrec_fix': [], 'sessio': [(0, BLOC, 1, 1, '1A', 'MAT', 'P1', 'A1', 0, 0)]}
        self.assertEqual(propostes.diferents([una, mateixa, altra]), [una, altra])

    def test_el_que_es_obligatori_es_distingeix(self):
        with self.db:
            for p, hora, materia in (('P1', 1, 'MAT'), ('P2', 2, 'LLE')):
                self.db.execute("insert into sessio(bloc, dia, franja, grup, materia, profs, aula) values(?,0,?,'1A',?,?,'A1')",
                                (BLOC, hora, materia, p))
            self.db.execute("insert into generat(bloc, quan, sense_forats, empremta) values(?, '', 0, '')", (BLOC,))
        desiderates.desa(self.db, {'codi': 'P1', 'hores': [[0, 1]], 'obliga_hores': True})
        desiderates.desa(self.db, {'codi': 'P2', 'hores': [[0, 2]]})
        self.assertEqual(json.loads(json.dumps(desiderates.estat(self.db)['docents'][0]['incompleix'])), [['Dilluns 08:40', True]])
        compliment = {f[0]: f[-1] for f in desiderates.files(self.db)}
        self.assertEqual((compliment['P1'], compliment['P2']), ('No: Dilluns 08:40 (obligatori)', 'No: Dilluns 09:35'))
        full = openpyxl.load_workbook(io.BytesIO(exporta.problemes(self.db, BLOC))).active
        files = {f[1]: f[3] for f in full.iter_rows(min_row=2, values_only=True) if 'desiderata' in f[2]}
        self.assertEqual(files, {'P1': 'Cal resoldre', 'P2': 'Desiderata no obligatòria'})


if __name__ == '__main__':
    unittest.main()
