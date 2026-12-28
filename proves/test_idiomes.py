"""Proves dels idiomes: que no hi falti ni hi sobri cap text, i que es puguin triar."""
import ast
import re
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from app import idiomes
from app.dades import Error

APP = Path(idiomes.__file__).parent
WEB = APP / 'web'


def _plantilla(codi, i):
    """Llegeix la plantilla que comença a `i`, després de l'accent obert. Retorna la clau, els textos de dins i on acaba."""
    clau, dins, n = '', [], 0
    while codi[i] != '`':
        if codi[i] == '\\':
            clau += {'n': '\n'}.get(codi[i + 1], codi[i + 1])
            i += 2
        elif codi.startswith('${', i):
            clau += f'{{{n}}}'
            n += 1
            seus, i = _textos_js(codi, i + 2, '}')
            dins += seus
        else:
            clau += codi[i]
            i += 1
    return re.sub(r'\s*\n\s*', ' ', clau), dins, i + 1


def _textos_js(codi, i=0, final=None):
    """Els textos marcats amb t`…`, també els que hi ha dins d'un altre."""
    trobats, fondaria = [], 0
    while i < len(codi):
        c = codi[i]
        if c == final and not fondaria:
            return trobats, i + 1
        if codi.startswith('//', i):
            i = codi.find('\n', i)
            continue
        if c == "'":
            i = re.compile(r"'(?:\\.|[^'\\])*'").match(codi, i).end()
            continue
        if c == '`':
            marcat = codi[i - 1] == 't' and not re.match(r'\w', codi[i - 2])
            clau, dins, i = _plantilla(codi, i + 1)
            trobats += ([clau] if marcat else []) + dins
            continue
        fondaria += (c == '{') - (c == '}')
        i += 1
    return trobats, i


class _Pagina(HTMLParser):
    SENSE_FINAL = {'meta', 'link', 'input', 'br'}

    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.html, self.textos, self.pila, self.sencer = html, [], [], None
        self.feed(html)

    def _lloc(self):
        linia, columna = self.getpos()
        return sum(len(x) + 1 for x in self.html.split('\n')[:linia - 1]) + columna

    def handle_starttag(self, nom, atributs):
        atributs = dict(atributs)
        self.textos += [atributs[a] for a in ('placeholder', 'aria-label', 'title') if a in atributs]
        if nom not in self.SENSE_FINAL:
            self.pila.append(nom)
        if 'data-t' in atributs:
            self.sencer = (len(self.pila), self._lloc() + len(self.get_starttag_text()))

    def handle_endtag(self, nom):
        if self.sencer and len(self.pila) == self.sencer[0]:
            self.textos.append(self.html[self.sencer[1]:self._lloc()])
            self.sencer = None
        self.pila.pop()

    def handle_data(self, text):
        if text.strip() and not self.sencer and 'body' in self.pila and self.pila[-1] != 'script':
            self.textos.append(text)


def textos_de_la_pantalla():
    trobats = set()
    for fitxer in WEB.glob('*.js'):
        if fitxer.name != 'idioma.js':
            trobats |= set(_textos_js(fitxer.read_text(encoding='utf-8'))[0])
    pagina = _Pagina((WEB / 'index.html').read_text(encoding='utf-8'))
    # Els números i el nom del programa són iguals a tot arreu.
    return trobats | {x for x in (' '.join(x.split()) for x in pagina.textos) if not x.isdigit() and x != 'Horaria'}


def textos_del_motor():
    """El que passa per `t('…')` i el que s'assenyala amb `marca(…)`."""
    trobats = set()
    for fitxer in APP.glob('*.py'):
        for node in ast.walk(ast.parse(fitxer.read_text(encoding='utf-8'))):
            nom = node.func.id if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) else ''
            if nom == 't' and isinstance(node.args[0], ast.Constant):
                trobats.add(node.args[0].value)
            elif nom == 'marca':
                que = node.args[0]
                valors = que.values if isinstance(que, ast.Dict) else getattr(que, 'elts', [que])
                trobats |= {v.value for v in valors}
    return trobats


class ProvesIdiomes(unittest.TestCase):
    def test_cada_idioma_te_tots_els_textos(self):
        textos = textos_de_la_pantalla() | textos_del_motor()
        self.assertGreater(len(textos), 600)
        for codi in idiomes.IDIOMES:
            if codi == 'ca':
                continue
            traduits = idiomes.textos(codi)
            with self.subTest(idioma=codi):
                self.assertEqual(sorted(textos - traduits.keys()), [], 'falten per traduir')
                self.assertEqual(sorted(traduits.keys() - textos), [], 'ja no es fan servir')

    def test_al_motor_no_hi_ha_cap_missatge_sense_marcar(self):
        for fitxer in APP.glob('*.py'):
            for node in ast.walk(ast.parse(fitxer.read_text(encoding='utf-8'))):
                if isinstance(node, ast.Call) and getattr(node.func, 'id', getattr(node.func, 'attr', '')) == 'Error':
                    directes = [a for a in node.args if isinstance(a, (ast.Constant, ast.JoinedStr))]
                    self.assertEqual(directes, [], f'{fitxer.name}:{node.lineno}')

    def test_les_traduccions_conserven_valors_etiquetes_i_espais(self):
        peces = lambda text: sorted(re.findall(r'\{\d+\}|</?\w+[^>]*>', text))
        vores = lambda text: (text[:1] == ' ', text[-1:] == ' ')
        for codi in idiomes.IDIOMES:
            for catala, text in idiomes.textos(codi).items():
                with self.subTest(idioma=codi, text=catala):
                    self.assertTrue(text.strip())
                    self.assertEqual(peces(text), peces(catala))
                    self.assertEqual(vores(text), vores(catala))

    def test_es_recorda_l_idioma_triat(self):
        self.addCleanup(idiomes.posa, 'ca')
        with tempfile.TemporaryDirectory() as carpeta:
            self.assertEqual(idiomes.triat(carpeta), 'ca')
            idiomes.tria(carpeta, 'fr')
            self.assertEqual(idiomes.triat(carpeta), 'fr')
            with self.assertRaises(Error):
                idiomes.tria(carpeta, '../x')
            self.assertEqual(idiomes.triat(carpeta), 'fr')
            (Path(carpeta) / idiomes.FITXER).write_text('xx')
            self.assertEqual(idiomes.triat(carpeta), 'ca')


if __name__ == '__main__':
    unittest.main()
