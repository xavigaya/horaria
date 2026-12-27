"""Proves dels retocs a mà, amb un horari inventat i posat a mà (no cal el FET)."""
import unittest

from test_genera import BLOC, Escola

from app import carrega, dades, genera, retocs, sense_grup

DILLUNS, DIMARTS = 0, 1


class ProvesRetocs(Escola):
    def setUp(self):
        super().setUp()
        # Dilluns, 1A: MAT MAT LLE OPT(FRA+ALE). 1B: LLE a primera i MAT a tercera. L'esbarjo és entre la 2 i la 3.
        for grup, hora, materia, profs, aula in (
                ('1A', 1, 'MAT', 'P1', 'A1'), ('1A', 2, 'MAT', 'P1', 'A1'), ('1A', 3, 'LLE', 'P2', 'A1'),
                ('1A', 4, 'FRA', 'P2', 'A1'), ('1A', 4, 'ALE', 'P3', 'A3'),
                ('1B', 1, 'LLE', 'P2', 'A2'), ('1B', 3, 'MAT', 'P1', 'A2')):
            self.db.execute('insert into sessio(bloc, dia, franja, grup, materia, profs, aula) values(?,?,?,?,?,?,?)',
                            (BLOC, DILLUNS, hora, grup, materia, profs, aula))
        self.db.execute('insert into generat(bloc, quan, sense_forats, empremta) values(?,?,?,?)', (BLOC, '', 1, ''))
        self.db.commit()

    def ids(self, grup, hora, materia, dia=DILLUNS):
        return [i for i, in self.db.execute('select rowid from sessio where grup=? and franja=? and materia=? and dia=?',
                                            (grup, hora, materia, dia))]

    def on(self):
        return sorted(self.db.execute('select grup, materia, dia, franja from sessio'))

    def desti(self, ids, dia, franja):
        r = retocs.opcions(self.db, BLOC, ids)
        return next(d for d in r['destins'] if (d['dia'], d['franja']) == (dia, franja))

    def test_el_que_va_alhora_i_les_sessions_llargues_van_senceres(self):
        self.assertEqual(retocs.opcions(self.db, BLOC, self.ids('1A', 4, 'ALE'))['classe'], '1A · FRA, 1A · ALE')
        r = retocs.opcions(self.db, BLOC, self.ids('1A', 2, 'MAT'))
        self.assertEqual((r['durada'], len(r['ids'])), (2, 2))

    def test_es_mou_una_sessio_llarga_amb_les_hores_que_torna_la_tria(self):
        # La pantalla envia a «mou» el que li ha tornat «opcions»: totes les hores de la sessió, no només una.
        r = retocs.opcions(self.db, BLOC, self.ids('1A', 2, 'MAT'))
        retocs.mou(self.db, BLOC, r['ids'], DIMARTS, 1)
        self.assertEqual([x for x in self.on() if x[:2] == ('1A', 'MAT')],
                         [('1A', 'MAT', DIMARTS, 1), ('1A', 'MAT', DIMARTS, 2)])
        for dolentes in (r['ids'] + self.ids('1A', 3, 'LLE'), []):  # hores de dies diferents, o cap
            with self.assertRaisesRegex(dades.Error, 'ja no és on era'):
                retocs.mou(self.db, BLOC, dolentes, DIMARTS, 3)

    def test_intercanviar_dues_classes_del_grup(self):
        lle = self.ids('1A', 3, 'LLE')
        d = self.desti(lle, DILLUNS, 4)
        self.assertEqual((d['estat'], d['intercanvi']), ('be', ['1A · FRA', '1A · ALE']))
        retocs.mou(self.db, BLOC, lle, DILLUNS, 4)
        self.assertIn(('1A', 'LLE', DILLUNS, 4), self.on())
        self.assertIn(('1A', 'ALE', DILLUNS, 3), self.on())

    def test_intercanviar_dues_classes_iguals_no_es_cap_canvi(self):
        self.db.execute('update sessio set materia=?, profs=?, aula=? where grup=? and franja=3', ('LLE', 'P2', 'A2', '1B'))
        self.db.execute('update sessio set dia=? where grup=? and franja=3', (DIMARTS, '1B'))
        self.assertEqual(self.desti(self.ids('1B', 1, 'LLE'), DIMARTS, 3)['estat'], 'aqui')

    def test_avisa_del_que_es_trenca(self):
        d = self.desti(self.ids('1B', 1, 'LLE'), DILLUNS, 4)
        self.assertEqual(d['estat'], 'avis')
        self.assertIn('P2 ja té 1A (FRA) a aquesta hora.', d['problemes'])
        d = self.desti(self.ids('1A', 3, 'LLE'), DIMARTS, 1)
        self.assertEqual(d['problemes'], ['1A quedaria amb hores lliures entremig el dilluns.'])

    def test_avisa_de_reunions_i_de_l_esbarjo(self):
        sense_grup.desa_fixa(self.db, {'nom': 'Claustre', 'dia': str(DIMARTS), 'franja': '1', 'tots': True})
        d = self.desti(self.ids('1A', 3, 'LLE'), DIMARTS, 1)
        self.assertIn('P2 té «Claustre» a aquesta hora.', d['problemes'])
        d = self.desti(self.ids('1A', 1, 'MAT'), DILLUNS, 2)
        self.assertIn('La sessió de MAT de 1A quedaria partida per l\'esbarjo.', d['problemes'])
        self.assertIn('P1 ja té 1B (MAT) a aquesta hora.', d['problemes'])

    def test_avisa_si_un_desdoblament_xoca_amb_el_grup_sencer(self):
        self.assertFalse(any('comparteixen' in t for t in self.pendents()))
        carrega.desa_previsio(self.db, {'tipus': 'grup', 'codi': '1B', 'torn': 'mati', 'primera': '1', 'origens': '1A'})
        self.assertEqual(sum('1A i 1B comparteixen alumnes i tenen classe alhora' in t for t in self.pendents()), 2)
        # Entre tots dos grups, els alumnes no tenen cap hora lliure: abans sí que constava.
        self.assertFalse(any('hores lliures' in t for t in self.pendents()))
        d = self.desti(self.ids('1B', 1, 'LLE'), DILLUNS, 4)
        self.assertIn('1B comparteix alumnes amb 1A, que té FRA a aquesta hora.', d['problemes'])
        d = self.desti(self.ids('1B', 1, 'LLE'), DILLUNS, 5)
        self.assertEqual((d['estat'], d['problemes']), ('be', []))

    def test_no_es_parteix_una_sessio_llarga(self):
        lle = self.ids('1A', 3, 'LLE')
        d = self.desti(lle, DILLUNS, 1)
        self.assertEqual(d['estat'], 'no')
        with self.assertRaisesRegex(dades.Error, 'sessió de 2 hores'):
            retocs.mou(self.db, BLOC, lle, DILLUNS, 1)

    def test_fora_de_les_hores_del_grup_no_s_hi_pot_anar(self):
        d = self.desti(self.ids('1A', 3, 'LLE'), DIMARTS, 8)
        self.assertEqual(d['estat'], 'no')
        self.assertIn('1A no fa classe a aquesta hora', d['problemes'][0])

    def test_es_pot_desfer_i_queda_marcat_com_a_retocat(self):
        abans = self.on()
        retocs.mou(self.db, BLOC, self.ids('1A', 3, 'LLE'), DIMARTS, 1)
        self.assertEqual(genera.estat(self.db, BLOC)['retocats'], [BLOC])
        self.assertEqual(retocs.graella(self.db, BLOC, 'grup', '1A')['desfer'], 1)
        retocs.desfes(self.db, BLOC)
        self.assertEqual(self.on(), abans)
        self.assertEqual(genera.estat(self.db, BLOC)['retocats'], [])
        with self.assertRaisesRegex(dades.Error, 'res per desfer'):
            retocs.desfes(self.db, BLOC)

    def pendents(self):
        return [p['text'] for p in retocs.graella(self.db, BLOC, 'grup', '1A')['problemes']]

    def test_els_problemes_es_queden_fins_que_es_resolen(self):
        inicials = self.pendents()
        self.assertEqual(inicials, ['1B té hores lliures entremig el dilluns.'])
        fet = retocs.mou(self.db, BLOC, self.ids('1B', 1, 'LLE'), DILLUNS, 4)
        self.assertIn('1B · LLE: dilluns', fet)
        self.assertIn('Avisos acceptats: P2 ja té 1A (FRA)', fet)
        xoc = next(p for p in retocs.graella(self.db, BLOC, 'docent', 'P2')['problemes']
                   if 'dues classes alhora' in p['text'])
        self.assertEqual((xoc['vista'], xoc['codi'], xoc['caselles']), ('docent', 'P2', [[DILLUNS, 4]]))
        self.assertEqual(sorted(xoc['grups']), ['1A', '1B'])
        retocs.desfes(self.db, BLOC)
        self.assertEqual(self.pendents(), inicials)

    def test_el_que_va_alhora_no_es_cap_problema(self):
        for taula in ('sessio', 'carrega'):
            self.db.execute(f'update {taula} set profs=? where materia=?', ('P2', 'ALE'))
        self.db.execute("update carrega set alhora=''")
        self.assertIn('P2 té dues classes alhora, dilluns ', ' '.join(self.pendents()))
        self.db.execute('update carrega set alhora=? where materia in (?,?)', ('OPT', 'FRA', 'ALE'))
        self.assertNotIn('dues classes alhora', ' '.join(self.pendents()))

    def test_dues_classes_iguals_que_xoquen_es_poden_tornar_a_separar(self):
        # P1 fa MAT a tots dos grups i a la mateixa aula: en portar 1B a l'hora de 1A, xoquen però no s'ajunten.
        self.db.execute("update sessio set aula='A1' where materia='MAT'")
        abans, seva = self.on(), self.ids('1B', 3, 'MAT')
        retocs.mou(self.db, BLOC, seva, DILLUNS, 2)
        self.assertTrue(any('P1 té dues classes alhora' in t for t in self.pendents()))
        casella = retocs.graella(self.db, BLOC, 'docent', 'P1')['files'][1]['caselles'][DILLUNS]
        self.assertEqual(sorted(x['text'] for x in casella), ['1A · MAT', '1B · MAT'])
        self.assertEqual(retocs.opcions(self.db, BLOC, seva)['ids'], seva)
        retocs.mou(self.db, BLOC, seva, DILLUNS, 3)
        self.assertEqual(self.on(), abans)

    def test_els_grups_amb_la_mateixa_etiqueta_continuen_junts(self):
        self.db.execute('insert into sessio(bloc, dia, franja, grup, materia, profs, aula) values(?,?,?,?,?,?,?)',
                        (BLOC, DILLUNS, 4, '1B', 'FRA', 'P2', 'A1'))
        casella = retocs.graella(self.db, BLOC, 'docent', 'P2')['files']
        fra = [x for f in casella if f['caselles'] for x in f['caselles'][DILLUNS] if 'FRA' in x['text']]
        self.assertEqual([len(x['ids']) for x in fra], [2])
        self.assertEqual(len(retocs.opcions(self.db, BLOC, self.ids('1B', 4, 'FRA'))['ids']), 3)

    def test_pendents_de_reunions_i_de_sessions_partides(self):
        sense_grup.desa_fixa(self.db, {'nom': 'Claustre', 'dia': str(DILLUNS), 'franja': '1', 'tots': True})
        # La càrrega, com l'horari: les Mates de 1A són només aquesta sessió de 2 hores.
        self.db.execute("update carrega set hores=2, repartiment='2' where grup='1A' and materia='MAT'")
        retocs.mou(self.db, BLOC, self.ids('1A', 1, 'MAT'), DILLUNS, 2)
        textos = self.pendents()
        self.assertIn('La sessió de 2 hores de MAT de 1A ha quedat partida.', textos)
        self.assertTrue(any('P2 té classe amb 1B i «Claustre» alhora' in t for t in textos), textos)

    def test_els_grups_i_les_materies_surten_pel_nom(self):
        self.db.execute("update grups set nom='Primer ' || codi")
        self.db.execute("update materies set nom='Matemàtiques' where codi='MAT'")
        files = retocs.graella(self.db, BLOC, 'docent', 'P1')['files']
        self.assertEqual(files[0]['caselles'][DILLUNS][0]['text'], 'Primer 1A · Matemàtiques')
        self.assertEqual(genera.graella(self.db, BLOC, 'grup', '1A')['files'][0]['caselles'][DILLUNS][0][0],
                         'Matemàtiques')
        self.assertEqual(retocs.opcions(self.db, BLOC, self.ids('1A', 2, 'MAT'))['classe'], 'Primer 1A · Matemàtiques')
        self.assertIn('Primer 1B té hores lliures entremig el dilluns.', self.pendents())
        titols, sessions = genera.llista_de_sessions(self.db)
        self.assertIn(('Primer 1A', 'Matemàtiques'),
                      {(s[titols.index('Grup')], s[titols.index('Matèria')]) for s in sessions})

    def test_la_graella_diu_que_es_pot_clicar(self):
        files = retocs.graella(self.db, BLOC, 'docent', 'P2')['files']
        primera = files[0]['caselles'][DILLUNS]
        self.assertEqual([(e['text'], len(e['ids'])) for e in primera], [('1B · LLE', 1)])
        with self.assertRaises(dades.Error):
            retocs.graella(self.db, BLOC, 'aula', 'A1')


if __name__ == '__main__':
    unittest.main()
