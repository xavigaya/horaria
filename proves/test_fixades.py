"""Proves de les classes fixades i de la comparació amb l'horari anterior, amb una escola inventada."""
import unittest
from contextlib import closing
from unittest import mock

from test_genera import BLOC, CICLES, Escola

from app import anterior, dades, fixades, genera, horaris, motor, regles, retocs, sense_grup, vistes


class Fixades(Escola):
    def ids(self, grup, materia, nomes_una=True):
        files = self.db.execute('select rowid from sessio where grup=? and materia=? order by dia, franja',
                                (grup, materia)).fetchall()
        return [i for i, in files][:1 if nomes_una else None]

    def on(self, *filtre):
        return sorted(self.db.execute('select bloc, grup, materia, profs, aula, dia, franja, fixada from sessio'
                                      + (' where ' + filtre[0] if filtre else ''), filtre[1:]))

    def torna(self, bloc=BLOC):
        return anterior.torna(self.db, anterior.canvis(self.db, bloc)['clau'])

    def fixa(self, grup, materia):
        retocs.fixa(self.db, BLOC if grup != 'CF1' else CICLES, self.ids(grup, materia), True)

    def deixa_mal(self, text):
        abans = self.on()
        with self.assertRaisesRegex(dades.Error, text):
            genera.genera(self.db, BLOC, segons=10)
        self.assertEqual(self.on(), abans)


@unittest.skipUnless(motor.troba_fet(), 'no hi ha el FET')
class ProvesFixades(Fixades):
    def setUp(self):
        super().setUp()
        genera.genera(self.db)

    def test_en_tornar_a_generar_es_queden_on_son(self):
        self.fixa('1A', 'MAT')  # la sessió sencera, si és de dues hores
        self.fixa('1A', 'ALE')  # va alhora amb el francès de tots dos grups
        self.fixa('CF1', 'TAL')
        fixes = self.on('fixada')
        self.assertEqual({(f[1], f[2]) for f in fixes},
                         {('1A', 'MAT'), ('1A', 'ALE'), ('1A', 'FRA'), ('1B', 'FRA'), ('CF1', 'TAL')})
        for bloc in (BLOC, CICLES, None):
            with self.subTest(bloc=bloc):
                self.assertEqual(genera.genera(self.db, bloc)['soltes'], [])
                self.assertEqual(self.on('fixada'), fixes)
                self.assertFalse(vistes.estat(self.db, BLOC)['generat']['canviat'])

    def test_fixades_en_un_lloc_que_el_motor_no_hauria_triat(self):
        # Tota la setmana fixada i dues sessions mogudes al mateix dia: es respecta igualment.
        ids = self.db.execute("select rowid from sessio where grup='1B' and materia='LLE' order by dia").fetchall()
        with self.db:
            self.db.execute("delete from sessio where not (grup='1B' and materia='LLE')")
            for (i,), franja in zip(ids, (2, 4, 1)):
                self.db.execute('update sessio set dia=?, franja=?, fixada=1 where rowid=?', (0 if franja != 1 else 3, franja, i))
        fixes = self.on('fixada')
        genera.genera(self.db, BLOC, sense_forats=False)
        self.assertEqual(self.on('fixada'), fixes)

    def test_si_canvia_el_docent_o_l_aula_l_hora_es_conserva(self):
        self.fixa('1B', 'LLE')
        hores = [f[5:] for f in self.on('fixada')]
        with self.db:
            self.db.execute("update carrega set profs='P3', aula='A3' where grup='1B' and materia='LLE'")
        self.assertEqual(genera.genera(self.db, BLOC)['soltes'], [])
        self.assertEqual([f[3:] for f in self.on('fixada')], [('P3', 'A3', *h) for h in hores])

    def test_si_l_assignacio_ja_no_hi_es_es_diu(self):
        self.fixa('1B', 'LLE')
        with self.db:
            self.db.execute("delete from carrega where grup='1B' and materia='LLE'")
        soltes = genera.genera(self.db, BLOC)['soltes']
        self.assertEqual(len(soltes), 1)
        self.assertIn('1B · LLE', soltes[0])
        self.assertEqual(fixades.quantes(self.db, BLOC), 0)

    def test_si_no_pot_ser_alla_es_diu_de_seguida_i_no_es_toca_res(self):
        self.fixa('1A', 'LLE')
        dia, franja = self.on('fixada')[0][5:7]
        reunio = {'nom': 'Claustre', 'dia': str(dia), 'franja': str(franja), 'durada': '1', 'docents': ['P2']}
        sense_grup.desa_fixa(self.db, reunio)
        with mock.patch.object(motor, 'col_loca', side_effect=AssertionError('no cal cridar el motor')):
            self.deixa_mal('1A · LLE.*P2 hi té una reunió')
            sense_grup.esborra_fixa(self.db, sense_grup.fixes(self.db)[0]['id'])
            regles.desa_vetades(self.db, {'materia': 'LLE', 'vetades': [[dia, franja]]})
            self.deixa_mal('la matèria no es pot fer')
            regles.desa_vetades(self.db, {'materia': 'LLE', 'vetades': []})
            with self.db:  # una altra classe fixada del mateix grup, a la mateixa hora
                self.db.execute("update sessio set dia=?, franja=?, fixada=1 where rowid=(select rowid from sessio "
                                "where grup='1A' and materia='MAT' and dia<>? limit 1)", (dia, franja, dia))
            self.deixa_mal('xoca amb')

    def test_si_les_fixades_ho_impedeixen_el_diagnostic_ho_diu(self):
        # 1A només té una classe el dilluns i és a l'última hora: sense hores lliures i començant a primera, no pot ser.
        with self.db:
            self.db.execute("delete from sessio where not (grup='1A' and materia='LLE')")
            self.db.execute("update sessio set dia=rowid%5, franja=6, fixada=1")
            self.db.execute("delete from carrega where grup='1A' and materia<>'LLE'")
        self.deixa_mal('Si deixes anar alguna classe fixada')

    def test_un_bloc_no_perd_les_fixades_dels_altres(self):
        self.fixa('CF1', 'TAL')
        fixes = self.on('fixada')
        genera.genera(self.db, BLOC)
        self.assertEqual(self.on('fixada'), fixes)

    def test_fixar_mentre_es_genera_no_es_perd(self):
        de_debo, fets = motor.col_loca, []

        def col_loca(*a, **k):
            if not fets:
                fets.append(True)
                with closing(dades.obre(self.cami)) as altra, altra:
                    altra.execute("update sessio set fixada=1 where bloc=?", (BLOC,))
            return de_debo(*a, **k)

        with mock.patch.object(motor, 'col_loca', col_loca):
            self.deixa_mal_mentre()
        self.assertGreater(fixades.quantes(self.db, BLOC), 0)

    def deixa_mal_mentre(self):
        with self.assertRaisesRegex(dades.Error, 'han canviat mentre es generava'):
            genera.genera(self.db, BLOC)

    # --- Abans i després ------------------------------------------------------------------------

    def tot(self):
        return {taula: sorted(self.db.execute(f'select {", ".join(c for c in camps if c not in ("rowid", "id"))} from {taula}'))
                for taula, camps in anterior.CAMPS.items()}

    def test_es_compara_i_es_pot_tornar_enrere_i_endavant(self):
        self.assertIsNone(vistes.estat(self.db, BLOC)['canvis'])  # la primera vegada no hi ha res per comparar
        self.assertRaisesRegex(dades.Error, 'cap horari anterior', anterior.torna, self.db, '')
        self.fixa('1A', 'MAT')
        una = self.ids('1B', 'LLE')
        lliure = next(d for d in retocs.opcions(self.db, BLOC, una)['destins'] if d['estat'] in ('be', 'avis'))
        retocs.mou(self.db, BLOC, una, lliure['dia'], lliure['franja'])
        primer = self.tot()
        genera.genera(self.db, BLOC)
        segon = self.tot()
        canvis = vistes.estat(self.db, BLOC)['canvis']
        self.assertEqual(canvis['blocs'], [BLOC])
        self.assertIsNone(vistes.estat(self.db, CICLES)['canvis'])
        moguts = {(f['grup'], f['materia']) for f in canvis['files']}
        diferents = {f[3:5] for f in set(primer['sessio']) ^ set(segon['sessio'])}
        self.assertEqual(moguts, diferents)

        self.assertEqual(self.torna(), {'blocs': [BLOC]})
        ara = self.tot()
        for taula in ('sessio', 'generat', 'carrec_fix'):
            self.assertEqual(ara[taula], primer[taula])
        retocs.desfes(self.db, BLOC)  # els retocs d'aquell horari encara es poden desfer
        self.assertEqual(vistes.estat(self.db, BLOC)['retocats'], [])
        self.torna()  # i es pot tornar a l'altre
        self.assertEqual(self.tot(), segon)

    def test_amb_tots_els_blocs_torna_tot(self):
        primer = self.tot()
        genera.genera(self.db)
        self.assertEqual(vistes.estat(self.db, CICLES)['canvis']['blocs'], [BLOC, CICLES])
        self.torna()
        self.assertEqual(self.tot(), primer)

    def test_un_bloc_esborrat_o_un_horari_nou_no_en_deixen_rastre(self):
        genera.genera(self.db)
        self.db.commit()
        ident = horaris.crea(self.cami.parent, 'Institut Nou', '2030-2031', origen=self.cami.stem)
        with closing(dades.obre(horaris.cami(self.cami.parent, ident))) as nou:
            self.assertFalse(nou.execute('select 1 from anterior').fetchone())
        dades.afegeix_bloc(self.db, 'CF Buit')
        dades.esborra_bloc(self.db, 'CF Buit')
        self.assertRaises(dades.Error, anterior.torna, self.db, '')


class ProvesCanvis(Fixades):
    """La comparació, amb un horari posat a mà (no cal el FET)."""

    def posa(self, *files):
        with self.db:
            self.db.execute('delete from sessio')
            self.db.executemany('insert into sessio(bloc, dia, franja, grup, materia, profs, aula) values(?,?,?,?,?,?,?)',
                                [(BLOC, *f) for f in files])
            self.db.execute("insert or replace into generat(bloc, quan, sense_forats, empremta) values(?, 'ahir', 1, '')", (BLOC,))

    def canvis(self, abans, ara):
        self.posa(*abans)
        with self.db:
            anterior.desa(self.db, BLOC)
        self.posa(*ara)
        return anterior.canvis(self.db, BLOC)

    def test_que_es_diu_de_cada_canvi(self):
        r = self.canvis([(0, 1, '1A', 'MAT', 'P1', 'A1'), (1, 1, '1A', 'MAT', 'P1', 'A1'), (0, 2, '1A', 'LLE', 'P2', 'A1'),
                         (0, 1, '1B', 'LLE', 'P2', 'A2')],
                        [(0, 1, '1A', 'MAT', 'P1', 'A1'), (2, 3, '1A', 'MAT', 'P1', 'A1'), (0, 2, '1A', 'LLE', 'P3', 'A1'),
                         (0, 1, '1B', 'LLE', 'P2', 'A2')])
        self.assertEqual(r['files'], [
            {'grup': '1A', 'materia': 'LLE', 'docents': 'P2, P3', 'abans': ['dilluns 09:35 (P2 · A1)'],
             'ara': ['dilluns 09:35 (P3 · A1)']},
            {'grup': '1A', 'materia': 'MAT', 'docents': 'P1', 'abans': ['dimarts 08:40'], 'ara': ['dimecres 10:50']}])
        self.assertEqual((r['quan'], r['grups'], r['docents']), ('ahir', 1, 3))

    def test_un_intercanvi_de_docents_o_aules_es_veu(self):
        r = self.canvis([(0, 1, '1A', 'MAT', 'P1', 'A1'), (1, 1, '1A', 'MAT', 'P2', 'A1')],
                        [(0, 1, '1A', 'MAT', 'P2', 'A1'), (1, 1, '1A', 'MAT', 'P1', 'A1')])
        self.assertEqual(r['files'][0]['abans'], ['dilluns 08:40 (P1 · A1)', 'dimarts 08:40 (P2 · A1)'])
        self.assertEqual(r['files'][0]['ara'], ['dilluns 08:40 (P2 · A1)', 'dimarts 08:40 (P1 · A1)'])

    def test_nomes_es_torna_a_l_horari_que_s_ha_ensenyat(self):
        una, altra = [(0, 1, '1A', 'MAT', 'P1', 'A1')], [(1, 1, '1A', 'MAT', 'P1', 'A1')]
        vista = self.canvis(una, altra)['clau']
        self.canvis(altra, una)  # mentrestant, algú altre genera
        abans = self.on()
        with self.assertRaisesRegex(dades.Error, 'ja no és el que veies'):
            anterior.torna(self.db, vista)
        self.assertEqual(self.on(), abans)

    def test_diu_quins_blocs_es_quedaran_sense_horari(self):
        self.posa((0, 1, '1A', 'MAT', 'P1', 'A1'))
        with self.db:
            anterior.desa(self.db, None)  # es generen tots junts, i CICLES no en tenia
            self.db.execute("insert into generat(bloc, quan, sense_forats, empremta) values(?, 'avui', 1, '')", (CICLES,))
        r = anterior.canvis(self.db, BLOC)
        self.assertEqual((r['blocs'], r['sense']), ([BLOC], [CICLES]))

    def test_sense_canvis_no_es_diu_res(self):
        igual = [(0, 1, '1A', 'MAT', 'P1', 'A1')]
        self.assertEqual(self.canvis(igual, igual)['files'], [])

    def test_una_classe_fixada_no_s_intercanvia_pero_es_pot_moure(self):
        self.posa((0, 1, '1A', 'LLE', 'P2', 'A1'), (0, 2, '1A', 'MAT', 'P1', 'A1'))
        self.fixa('1A', 'MAT')
        with self.assertRaisesRegex(dades.Error, 'MAT, que és una classe fixada'):
            retocs.mou(self.db, BLOC, self.ids('1A', 'LLE'), 0, 2)
        retocs.mou(self.db, BLOC, self.ids('1A', 'MAT'), 0, 3)
        self.assertEqual([f[5:] for f in self.on('fixada')], [(0, 3, 1)])
        g = retocs.graella(self.db, BLOC, 'grup', '1A')
        self.assertEqual((g['fixades'], sum(e['fixada'] for f in g['files'] for c in f['caselles'] for e in c)), (1, 1))
        retocs.deixa_anar(self.db, BLOC)
        self.assertEqual(self.on('fixada'), [])
        with self.assertRaisesRegex(dades.Error, 'Només es poden fixar classes'):
            retocs.fixa(self.db, BLOC, ['[0, 1, "P1", "Tutoria"]'], True)


if __name__ == '__main__':
    unittest.main()
