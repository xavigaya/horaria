import io
import sqlite3
import unittest
from contextlib import closing

import openpyxl

from test_genera import Escola

from app import copies, dades, genera, horaris, ieduca


class ProvesIeduca(Escola):
    def sessio(self, trimestre=0, profs='P1, P2'):
        with self.db:
            self.db.execute('insert into generat(bloc, quan, sense_forats, empremta) values(?,?,?,?)',
                            ('ESO i Batxillerat', 'ara', 1, ''))
            self.db.execute('insert into sessio(bloc, dia, franja, grup, materia, profs, aula, trimestre) '
                            'values(?,?,?,?,?,?,?,?)',
                            ('ESO i Batxillerat', 0, 1, '1A', 'MAT', profs, '', trimestre))

    def files(self):
        full = openpyxl.load_workbook(io.BytesIO(ieduca.excel(self.db))).active
        return [list(f) for f in full.iter_rows(values_only=True)]

    def test_una_fila_per_docent_amb_les_columnes_d_ieduca(self):
        self.sessio()
        files = self.files()
        self.assertEqual(files[0], ieduca.TITOLS)
        classes = [f for f in files[1:] if f[4] == '1A']
        self.assertEqual(classes, [[1, 1, 'MAT', None, '1A', p, None, None] for p in ('P1', 'P2')])

    def test_guardies_amb_el_codi_triat_o_cap(self):
        self.sessio()
        with self.db:  # una segona hora, d'un altre docent: P1 i P2 hi poden fer guàrdia
            self.db.execute("insert into sessio(bloc, dia, franja, grup, materia, profs, aula) "
                            "values('ESO i Batxillerat', 0, 2, '1B', 'LLE', 'P3', '')")
        codis = {f[2] for f in self.files()[1:] if not f[4]}
        self.assertEqual(codis, {'GUA'})
        ieduca.desa(self.db, {'que': ieduca.GUARDIA, 'valor': ''})
        self.assertEqual([f for f in self.files()[1:] if not f[4]], [])
        self.assertTrue(any('no té codi' in a for a in ieduca.estat(self.db)['avisos']))

    def test_les_materies_trimestrals_demanen_dates(self):
        self.sessio(trimestre=2)
        with self.assertRaisesRegex(dades.Error, 'trimestre 2'):
            ieduca.excel(self.db)
        for data, valor in (('inici', '2027-01-07'), ('fi', '2027-03-19')):
            ieduca.desa(self.db, {'data': data, 'trimestre': 2, 'valor': valor})
        self.assertIn([1, 1, 'MAT', None, '1A', 'P1', '07/01/27', '19/03/27'], self.files())

    def test_recuperar_una_copia_torna_els_codis_i_les_dates_d_aleshores(self):
        horaris.anomena(self.cami.parent, 'prova', 'Nom Antic', '2025-2026')
        self.sessio(trimestre=2)
        ieduca.desa(self.db, {'que': ieduca.GUARDIA, 'valor': 'VELL'})
        for data, valor in (('inici', '2027-01-07'), ('fi', '2027-03-19')):
            ieduca.desa(self.db, {'data': data, 'trimestre': 2, 'valor': valor})
        abans = self.files()
        nom = copies.fes(self.cami, 'manual')

        horaris.anomena(self.cami.parent, 'prova', 'Institut Inventat', '2026-2027')
        ieduca.desa(self.db, {'que': ieduca.GUARDIA, 'valor': 'NOU'})
        ieduca.desa(self.db, {'que': 'Claustre', 'valor': 'CLA'})  # a la còpia encara no hi era
        ieduca.desa(self.db, {'data': 'fi', 'trimestre': 2, 'valor': '2027-04-01'})
        copies.recupera(self.cami, nom)
        self.assertEqual(self.files(), abans)
        self.assertEqual(ieduca._ajustos(self.db),
                         {'codi:Guàrdia': 'VELL', 'inici:2': '2027-01-07', 'fi:2': '2027-03-19'})
        [horari] = horaris.llista(self.cami.parent)  # de l'horari d'ara, només qui és
        self.assertEqual((horari['institut'], horari['curs']), ('Institut Inventat', '2026-2027'))

    def test_recuperar_una_copia_antiga(self):
        horaris.anomena(self.cami.parent, 'prova', 'Institut Inventat', '2026-2027')
        ieduca.desa(self.db, {'que': ieduca.GUARDIA, 'valor': 'NOU'})
        nom = copies.fes(self.cami, 'manual')
        with closing(sqlite3.connect(copies.carpeta(self.cami) / nom)) as antiga, antiga:
            for taula, in antiga.execute("select name from sqlite_master where type='table'").fetchall():
                if taula not in ('bloc', 'professorat', 'grups', 'materies', 'aules'):  # la primera versió
                    antiga.execute(f'drop table {taula}')
        copies.recupera(self.cami, nom)
        with closing(dades.obre(self.cami)) as db:
            self.assertEqual(len(dades.tot(db)['grups']), 3)
            self.assertEqual(ieduca._ajustos(db), {})
        [horari] = horaris.llista(self.cami.parent)
        self.assertEqual((horari['institut'], horari['curs']), ('Institut Inventat', '2026-2027'))

    def test_si_l_horari_d_ara_no_te_nom_es_queda_el_de_la_copia(self):
        horaris.anomena(self.cami.parent, 'prova', 'Institut Inventat', '2026-2027')
        nom = copies.fes(self.cami, 'manual')
        with self.db:
            self.db.execute('delete from info')
        copies.recupera(self.cami, nom)
        self.assertEqual(horaris.llista(self.cami.parent)[0]['institut'], 'Institut Inventat')

    def test_sense_horari(self):
        with self.assertRaisesRegex(dades.Error, 'cap horari'):
            ieduca.excel(self.db)


del Escola  # que les proves de base no es repeteixin aquí

if __name__ == '__main__':
    unittest.main()
