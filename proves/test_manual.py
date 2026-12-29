"""Proves del manual: que hi sigui en tots els idiomes, amb els mateixos apartats, i que no hi hagi cap enllaç trencat."""
import re
import unittest
from pathlib import Path

from app import idiomes

DOCS = Path(__file__).resolve().parent.parent / 'docs'
MANUALS = {codi: DOCS / ('MANUAL.md' if codi == 'ca' else f'MANUAL.{codi}.md') for codi in idiomes.IDIOMES}


def _ancora(titol):
    """L'adreça que GitHub posa a cada títol."""
    return re.sub(r'[^\w\- ]', '', titol.lower()).replace(' ', '-')


def _estructura(text):
    """Els nivells dels títols, les imatges i les files de cada taula, per ordre."""
    peces = re.findall(r'^(#+) |^!\[.*\]\(.*/(.+)\)$|^(\|)', text, re.MULTILINE)
    return [''.join(p) for p in peces]


class ProvesManual(unittest.TestCase):
    def test_tots_els_idiomes_tenen_els_mateixos_apartats(self):
        catala = _estructura(MANUALS['ca'].read_text(encoding='utf-8'))
        self.assertGreater(len(catala), 100)
        for codi, fitxer in MANUALS.items():
            with self.subTest(idioma=codi):
                self.assertEqual(_estructura(fitxer.read_text(encoding='utf-8')), catala)

    def test_no_hi_ha_cap_enllac_trencat(self):
        for codi, fitxer in MANUALS.items():
            text = fitxer.read_text(encoding='utf-8')
            ancores = {_ancora(titol) for titol in re.findall(r'^#+ (.+)$', text, re.MULTILINE)}
            for desti in re.findall(r'\]\(([^)]+)\)', text):
                with self.subTest(idioma=codi, enllac=desti):
                    if desti.startswith('#'):
                        self.assertIn(desti[1:], ancores)
                    elif not desti.startswith('https://'):
                        self.assertTrue((DOCS / desti).is_file())
                    if desti.startswith('img/') and codi != 'ca':
                        self.assertTrue(desti.startswith(f'img/{codi}/'))
            for altre in MANUALS.values():
                self.assertTrue(altre == fitxer or f']({altre.name})' in text)


if __name__ == '__main__':
    unittest.main()
