// Les llistes que es poden ordenar i filtrar per qualsevol columna. Fa servir les funcions d'app.js.
const BUIT = t`(buit)`;
const compara = new Intl.Collator(IDIOMA, {numeric: true, sensitivity: 'base'}).compare;
const vistes = {};  // l'ordre i els filtres triats a cada llista

const oblidaVistes = () => Object.keys(vistes).forEach(clau => delete vistes[clau]);
const textCasella = c => c instanceof Node ? c.textContent : String(c ?? '');

// `columnes`: {titol, tria}. Amb `tria`, el filtre és una llista dels valors que hi ha; si no, un text.
// `files`: {clau, caselles, botons, cerca}. `cercador` és la casella que cerca a tota la fila.
// `baixa`: el botó que descarrega en Excel les files visibles de la llista.
function pintaTaula(clau, opcions) {
  const {capcalera, cos, buit, recompte, cercador, baixa, columnes, files, senseFiles} = opcions;
  const vista = vistes[clau] ||= {columna: null, sentit: 1, filtres: []};
  // En canviar de llista es comença per dalt; si és la mateixa (s'ha desat una fila), es queda on era.
  const desplaca = cos.closest('.desplaca');
  if (desplaca && cos.dataset.llista !== clau) {
    cos.dataset.llista = clau;
    desplaca.scrollTop = 0;
  }

  const compleix = (fila, filtre, i) => {
    if (!filtre) return true;
    const text = textCasella(fila.caselles[i]);
    if (columnes[i].tria) return text === (filtre === BUIT ? '' : filtre);
    return senseAccents(text).includes(senseAccents(filtre.trim()));
  };

  // Les caselles buides van sempre al final, tant si s'ordena cap amunt com cap avall.
  const perColumna = (a, b) => {
    const [x, y] = [a, b].map(f => textCasella(f.caselles[vista.columna]));
    return (!x - !y) || vista.sentit * compara(x, y);
  };

  function omple() {
    const cerca = senseAccents(cercador.value.trim());
    const visibles = files.filter(f => senseAccents(f.cerca).includes(cerca)
      && columnes.every((_, i) => compleix(f, vista.filtres[i], i)));
    if (vista.columna !== null) visibles.sort(perColumna);
    cos.replaceChildren(...visibles.map(f => el('tr', {},
      ...f.caselles.map(c => el('td', {}, c ?? '')), el('td', {}, ...f.botons))));
    baixa.boto.onclick = () => baixaExcel(baixa.llista, visibles.map(f => f.clau));
    baixa.boto.title = t`Les files que es veuen: ${visibles.length}`;
    buit.textContent = visibles.length ? ''
      : files.length ? t`Cap resultat amb aquesta cerca o aquests filtres.` : senseFiles;
    const filtrat = cerca || vista.filtres.some(Boolean);
    recompte.replaceChildren(...filtrat ? [
      t`${visibles.length} de ${files.length}`,
      ambIcona('sense-filtres', el('button', {textContent: t`Treu els filtres`, className: 'discret', onclick: () => {
        vista.filtres = [];
        cercador.value = '';
        pintaTaula(clau, opcions);
      }})),
    ] : []);
  }

  const titols = columnes.map(({titol}, i) => el('th', {}, el('button', {
    type: 'button', textContent: titol, className: 'ordena', title: t`Ordena per ${titol.toLowerCase()}`,
    // Un clic ordena, el segon inverteix l'ordre i el tercer torna a l'ordre original.
    onclick: () => {
      if (vista.columna !== i) Object.assign(vista, {columna: i, sentit: 1});
      else if (vista.sentit === 1) vista.sentit = -1;
      else vista.columna = null;
      marca();
      omple();
    },
  })));
  const marca = () => titols.forEach((th, i) => {
    if (vista.columna !== i) th.removeAttribute('aria-sort');
    else th.setAttribute('aria-sort', vista.sentit === 1 ? 'ascending' : 'descending');
  });

  const filtres = columnes.map(({titol, tria}, i) => {
    const triat = vista.filtres[i] || '';
    let camp;
    if (tria) {
      const valors = new Set(files.map(f => textCasella(f.caselles[i]) || BUIT));
      if (triat) valors.add(triat);
      camp = el('select', {}, ...[['', t`Tots`], ...[...valors].sort(compara).map(v => [v, v])].map(opcio));
    } else {
      camp = el('input', {type: 'search', placeholder: t`Filtra…`, autocomplete: 'off'});
    }
    camp.value = triat;
    camp.ariaLabel = t`Filtra per ${titol.toLowerCase()}`;
    camp.oninput = () => { vista.filtres[i] = camp.value; omple(); };
    return el('th', {}, camp);
  });

  capcalera.replaceChildren(el('tr', {}, ...titols, el('th')), el('tr', {className: 'filtres'}, ...filtres, el('th')));
  marca();
  omple();
}
