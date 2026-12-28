// L'idioma de la pantalla. El servidor hi posa a sobre IDIOMA, IDIOMES i TEXTOS (la traducció de cada text català).
document.documentElement.lang = IDIOMA;

const traduccio = clau => (Object.hasOwn(TEXTOS, clau) ? TEXTOS[clau] : clau);

// t`Falten ${n} hores`: el text en l'idioma triat. La clau és el text català, amb {0}, {1}… on van els valors.
// Els salts de línia del codi no compten.
function t(parts, ...valors) {
  const clau = parts.reduce((text, part, i) => `${text}{${i - 1}}${part}`).replace(/\s*\n\s*/g, ' ');
  return traduccio(clau).replace(/\{(\d+)\}/g, (_, i) => valors[i]);
}

// Els textos de la pàgina. Un paràgraf amb negretes o enllaços porta `data-t` i es tradueix sencer.
function tradueixPagina() {
  const sencer = text => text.trim().replace(/\s+/g, ' ');
  for (const node of document.querySelectorAll('[data-t]')) node.innerHTML = traduccio(sencer(node.innerHTML));
  const cami = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (cami.nextNode()) {
    const node = cami.currentNode;
    if (node.data.trim() && !node.parentElement.closest('script, [data-t]')) {
      const [, abans, text, despres] = /^(\s*)(.*?)(\s*)$/s.exec(node.data);
      node.data = abans + traduccio(sencer(text)) + despres;
    }
  }
  for (const atribut of ['placeholder', 'aria-label', 'title']) {
    for (const node of document.querySelectorAll(`[${atribut}]`)) {
      node.setAttribute(atribut, traduccio(node.getAttribute(atribut)));
    }
  }
}
if (IDIOMA !== 'ca') tradueixPagina();
