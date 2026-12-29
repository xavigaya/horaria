// La pantalla. Els textos s'escriuen sempre amb textContent, mai com a HTML.
const LLISTES = {
  professorat: {titol: t`Professorat`, nou: t`Afegeix un docent`, camps: ['codi', 'nom', 'departament'],
    senseCap: t`Encara no hi ha docents.`,
    explicacio: t`Comú a tots els blocs. En importar, qui ja té el mateix codi s'actualitza.`},
  grups: {titol: t`Grups`, nou: t`Afegeix un grup`, camps: ['codi', 'nom'],
    senseCap: t`Encara no hi ha grups.`,
    explicacio: t`Els grups del bloc triat.`},
  materies: {titol: t`Matèries`, nou: t`Afegeix una matèria`,
    camps: ['codi', 'nom', 'departament', 'hores_dia'],
    senseCap: t`Encara no hi ha matèries.`,
    explicacio: t`Les matèries i els mòduls del bloc triat. «Hores al dia»: quantes se'n fan seguides.`},
  aules: {titol: t`Aules`, nou: t`Afegeix una aula`, camps: ['codi', 'nom'],
    senseCap: t`Encara no hi ha aules.`,
    explicacio: t`Comunes a tots els blocs.`},
};
const AMB_BLOC = ['grups', 'materies'];
const ETIQUETES = {codi: t`Codi`, nom: t`Nom`, departament: t`Departament`, hores_dia: t`Hores al dia`};
const PER_TRIAR = ['departament', 'hores_dia'];  // columnes que es filtren triant d'una llista

let dades;
let horari = sessionStorage.getItem('horari') || '';  // l'institut i curs amb què es treballa
let pestanya = 'professorat';
let temporitzador;
const $ = id => document.getElementById(id);

function el(nom, atributs = {}, ...fills) {
  const node = Object.assign(document.createElement(nom), atributs);
  node.append(...fills);
  return node;
}

// Els botons amb text porten la icona amb `data-icona`, que es dibuixa des del full d'estil.
function ambIcona(icona, node) {
  node.dataset.icona = icona;
  return node;
}

// Els botons amb icona no ensenyen el text: es llegeix en passar-hi el ratolí. El text canvia segons el moment, per
// això el títol es torna a posar cada vegada que canvia la pantalla.
function posaTitols() {
  for (const node of document.querySelectorAll('[data-icona]')) {
    const text = node.textContent.trim();
    if (node.title !== text) node.title = text;
  }
}
new MutationObserver(posaTitols).observe(document.body,
  {subtree: true, childList: true, characterData: true, attributeFilter: ['data-icona']});
posaTitols();

// Els botons d'editar i esborrar d'una fila: una icona, amb el nom en passar-hi el ratolí.
const ICONES = {
  Edita: [t`Edita`, 'M4 20h4L19 9l-4-4L4 16zM13.5 6.5l4 4'],
  Esborra: [t`Esborra`, 'M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5'],
};
function botoIcona(nom, onclick) {
  const svg = 'http://www.w3.org/2000/svg';
  const dibuix = document.createElementNS(svg, 'svg');
  dibuix.setAttribute('viewBox', '0 0 24 24');
  dibuix.setAttribute('aria-hidden', 'true');
  const tracat = document.createElementNS(svg, 'path');
  tracat.setAttribute('d', ICONES[nom][1]);
  dibuix.append(tracat);
  return el('button', {type: 'button', title: ICONES[nom][0], ariaLabel: ICONES[nom][0], onclick,
    className: `discret icona${nom === 'Esborra' ? ' vermell' : ''}`}, dibuix);
}

function avisa(text, error = false) {
  clearTimeout(temporitzador);
  $('avis').textContent = text;
  $('avis').className = text ? (error ? 'visible error' : 'visible') : '';
  temporitzador = setTimeout(() => { $('avis').className = ''; }, error ? 12000 : 5000);
}

async function demana(cami, opcions) {
  let resposta;
  try {
    resposta = await fetch(cami, opcions);
  } catch {
    throw new Error(t`No puc parlar amb el programa. Comprova que Horaria encara està obert.`);
  }
  const resultat = await resposta.json();
  if (!resposta.ok) throw new Error(resultat.error);
  return resultat;
}

// Totes les adreces diuen de quin horari es parla.
const adreca = (cami, parametres = {}) => `${cami}?${new URLSearchParams({h: horari, ...parametres})}`;

function envia(cami, cos, parametres = {}) {
  return demana(adreca(cami, parametres), {method: 'POST', headers: {'X-Horaria': '1'}, body: cos});
}

const opcio = ([value, textContent]) => el('option', {value, textContent});

// Un camp de la finestra: una llista per triar (`opcions`) o un text, amb suggeriments si n'hi ha.
function campDialeg(c) {
  const etiqueta = el('label', {}, c.etiqueta);
  if (c.node) return c.node;  // un camp fet a mida
  if (c.opcions) {
    const select = el('select', {name: c.nom}, ...c.opcions.map(opcio));
    if (c.valor) select.value = c.valor;
    etiqueta.append(select);
  } else {
    const input = el('input', {name: c.nom, value: c.valor ?? '', readOnly: !!c.fix, autocomplete: 'off'});
    etiqueta.append(input);
    if (c.suggeriments) {
      input.setAttribute('list', `llista-${c.nom}`);
      etiqueta.append(el('datalist', {id: `llista-${c.nom}`}, ...c.suggeriments.map(opcio)));
    }
  }
  if (c.ajuda) etiqueta.append(el('small', {textContent: c.ajuda}));
  return etiqueta;
}

// Obre la finestra per escriure o confirmar. `fes` rep els valors; si falla, la finestra no es tanca.
function dialeg({titol, text = '', camps = [], boto = t`Desa`, perill = false, fes}) {
  $('dialeg-titol').textContent = titol;
  $('dialeg-text').textContent = text;
  $('dialeg-error').textContent = '';
  $('dialeg-camps').replaceChildren(...camps.map(campDialeg));
  $('dialeg-si').textContent = boto;
  $('dialeg-si').dataset.icona = {[t`Desa`]: 'desa', [t`Esborra`]: 'esborra', [t`Crea`]: 'afegeix', [t`Recupera`]: 'recupera',
    [t`Torna a generar`]: 'regenera', [t`Mou igualment`]: 'mou'}[boto] || 'fet';
  $('dialeg-si').className = perill ? 'perill' : 'principal';
  $('dialeg-form').onsubmit = async e => {
    e.preventDefault();
    const valors = Object.fromEntries(new FormData(e.target));
    $('dialeg-si').disabled = true;
    try {
      const missatge = await fes(valors);
      $('dialeg').close();
      avisa(missatge);
    } catch (error) {
      $('dialeg-error').textContent = error.message;
    } finally {
      $('dialeg-si').disabled = false;
    }
  };
  $('dialeg').showModal();
  const primer = $('dialeg-camps').querySelector('select, input:not([readonly])');
  if (primer) primer.focus();
}

// Demana un fitxer al programa i el desa amb el nom que li proposa.
async function baixaFitxer(cami, opcions) {
  try {
    const resposta = await fetch(cami, opcions);
    if (!resposta.ok) throw new Error((await resposta.json()).error);
    const nom = /filename="(.+?)"/.exec(resposta.headers.get('Content-Disposition'))[1];
    const url = URL.createObjectURL(await resposta.blob());
    el('a', {href: url, download: nom}).click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  } catch (error) {
    avisa(error.message, true);
  }
}

// Baixa en Excel les files que es veuen a la pantalla, en el mateix ordre.
// El registre no és de cap horari: té la seva adreça.
const baixaExcel = (llista, claus) => baixaFitxer(
  llista === 'registre' ? '/api/registre/exporta' : adreca('/api/exporta', {llista}),
  {method: 'POST', headers: {'X-Horaria': '1'}, body: JSON.stringify({claus})});

async function carrega(bloc = $('bloc').value) {
  dades = await demana(adreca('/api/dades'));
  $('bloc').replaceChildren(...dades.blocs.length ? dades.blocs.map(b => el('option', {value: b, textContent: b}))
    : [el('option', {value: '', textContent: t`Cap bloc`})]);
  $('bloc').disabled = $('esborra-bloc').disabled = !dades.blocs.length;
  $('sense-blocs').hidden = dades.blocs.length > 0;
  if (dades.blocs.includes(bloc)) $('bloc').value = bloc;
  pinta();
}

function delBloc(llista) {
  const files = dades[llista];
  return AMB_BLOC.includes(llista) ? files.filter(f => f.bloc === $('bloc').value) : files;
}

const senseAccents = text => text.normalize('NFKD').replace(/\p{Diacritic}/gu, '').toLowerCase();

// Els grups i les matèries s'ensenyen pel nom; el codi només es fa servir per dins.
const nomDe = (llista, codi) => dades[llista].find(x => x.codi === codi)?.nom || codi;

// Per triar-ne un: si dos es diuen igual, s'hi afegeix el codi per distingir-los. {codi: etiqueta}
function etiquetes(llista) {
  const cops = new Map();
  const clau = x => senseAccents(x.nom || x.codi);
  for (const x of dades[llista]) cops.set(clau(x), (cops.get(clau(x)) || 0) + 1);
  return new Map(dades[llista].map(x => [x.codi,
    cops.get(clau(x)) > 1 ? `${x.nom || x.codi} (${x.codi})` : x.nom || x.codi]));
}

// Les parelles [codi, etiqueta] d'uns quants codis, per ordre alfabètic de l'etiqueta.
function perNom(llista, codis) {
  const noms = etiquetes(llista);
  return codis.map(c => [c, noms.get(c) || c]).sort((a, b) => compara(a[1], b[1]));
}

function pinta() {
  const {camps, explicacio, senseCap} = LLISTES[pestanya];
  $('pestanyes').replaceChildren(...Object.entries(LLISTES).map(([clau, l]) => el('button', {
    className: clau === pestanya ? 'activa' : '',
    onclick: () => { pestanya = clau; $('cerca').value = ''; pinta(); },
  }, l.titol, el('span', {className: 'compte', textContent: delBloc(clau).length}))));
  $('explicacio').textContent = explicacio;
  const avisos = [
    ...dades.ambigus.map(({taula, codis}) => t`${LLISTES[taula].titol}: ${codis.join(', ')} només es diferencien per les majúscules. Si són el mateix, deixa'n un i passa-hi les classes.`),
    ...dades.falten.map(({taula, codi, on}) => t`${LLISTES[taula]?.titol ?? t`Blocs`}: «${codi}» no existeix, però encara surt a: ${on.join(', ')}. Corregeix-ho allà o torna'l a crear.`),
  ];
  $('avisos-dades').replaceChildren(...avisos.map(textContent => el('li', {textContent})));
  $('plantilla').href = `/plantilla?taula=${pestanya}`;

  pintaTaula(pestanya, {
    capcalera: $('capcalera'), cos: $('files'), buit: $('buit'), recompte: $('recompte'), cercador: $('cerca'),
    baixa: {boto: $('descarrega'), llista: pestanya},
    columnes: camps.map(c => ({titol: ETIQUETES[c], tria: PER_TRIAR.includes(c)})),
    files: delBloc(pestanya).map(fila => ({
      clau: fila.codi,
      cerca: camps.map(c => fila[c] || '').join(' '),
      caselles: camps.map(c => (c === 'hores_dia' ? fila[c] || perDefecte() : fila[c] || '')),
      botons: [
        botoIcona('Edita', () => edita(fila)),
        botoIcona('Esborra', () => esborra(fila)),
      ],
    })),
    senseFiles: AMB_BLOC.includes(pestanya) && !dades.blocs.length
      ? t`Abans crea un bloc, amb «Nou bloc», o importa un fitxer amb la columna «Bloc».`
      : `${senseCap} ${t`Importa un fitxer o fes servir «Afegeix».`}`,
  });
}

// Els departaments que ja té algun docent, sense repetits i per ordre alfabètic.
const departaments = () => [...new Set(dades.professorat.map(p => p.departament).filter(Boolean))]
  .sort((a, b) => a.localeCompare(b, IDIOMA));

// Com es diu una fila als missatges: els grups i les matèries, pel nom.
const comEsDiu = (taula, fila) => (AMB_BLOC.includes(taula) && fila.nom?.trim()) || fila.codi.trim();

// Els blocs d'ESO o Batxillerat, segons el nom: hi ha matèries trimestrals i de partida fan una hora al dia; els
// cicles, dues.
const esEso = bloc => dades.blocs_eso.includes(bloc);
const perDefecte = () => t`Per defecte (${esEso($('bloc').value) ? 1 : 2})`;

function formulariFila(titol, fila, mode) {
  const taula = pestanya;
  const bloc = $('bloc').value;
  dialeg({
    titol,
    camps: LLISTES[taula].camps.map(c => ({nom: c, etiqueta: ETIQUETES[c], valor: fila[c],
      fix: c === 'codi' && mode === 'edita',
      opcions: c === 'hores_dia' ? [['', perDefecte()], ['1', '1'], ['2', '2'], ['3', '3']] : undefined,
      suggeriments: taula === 'professorat' && c === 'departament' ? departaments().map(d => [d, '']) : undefined})),
    fes: async valors => {
      if (AMB_BLOC.includes(taula)) valors.bloc = bloc;
      await envia('/api/desa', JSON.stringify(valors), {taula, mode});
      await carrega();
      return t`S'ha desat «${comEsDiu(taula, valors)}».`;
    },
  });
}

const edita = fila => formulariFila(t`Edita «${comEsDiu(pestanya, fila)}»`, fila, 'edita');
$('afegeix').onclick = () => formulariFila(LLISTES[pestanya].nou, {}, 'nova');

function esborra(fila) {
  const taula = pestanya;
  dialeg({
    titol: t`Esborrar «${comEsDiu(taula, fila)}»?`,
    text: t`Abans es desa una còpia de seguretat.`,
    boto: t`Esborra`,
    perill: true,
    fes: async () => {
      await envia('/api/esborra', JSON.stringify({codi: fila.codi}), {taula});
      await carrega();
      return t`S'ha esborrat «${comEsDiu(taula, fila)}».`;
    },
  });
}

$('nou-bloc').onclick = () => dialeg({
  titol: t`Nou bloc`,
  text: t`Un departament (per exemple, Informàtica) o un grup d'estudis que comparteixen horaris i professorat
    (per exemple, ESO i Batxillerat).`,
  camps: [{nom: 'nom', etiqueta: t`Nom del bloc`,
    ajuda: t`Si el nom diu ESO o Batxillerat, comença amb els valors habituals d'aquests estudis; si no, amb els dels cicles.`}],
  boto: t`Crea`,
  fes: async ({nom}) => {
    await envia('/api/bloc', JSON.stringify({nom}));
    await carrega(nom.trim());
    return t`S'ha creat el bloc «${nom.trim()}».`;
  },
});

$('esborra-bloc').onclick = () => {
  const nom = $('bloc').value;
  if (!nom) return;
  dialeg({
    titol: t`Esborrar el bloc «${nom}»?`,
    text: t`Només es pot esborrar si no té grups ni matèries.`,
    boto: t`Esborra`,
    perill: true,
    fes: async () => {
      await envia('/api/esborra-bloc', JSON.stringify({nom}));
      await carrega();
      return t`S'ha esborrat el bloc «${nom}».`;
    },
  });
};

$('bloc').onchange = () => {
  pinta();
  if (!$('vista-carrega').hidden) pintaFeina();
  if (!$('vista-genera').hidden) llegeixGenera().catch(error => avisa(error.message, true));
  if (!$('vista-retoca').hidden) llegeixRetoca().catch(error => avisa(error.message, true));
};
$('cerca').oninput = () => pinta();
$('importa').onclick = () => $('fitxer').click();

$('fitxer').onchange = async e => {
  const fitxer = e.target.files[0];
  if (!fitxer) return;
  $('importa').disabled = true;
  avisa(t`Important…`);
  try {
    const r = await envia('/api/importa', fitxer, {taula: pestanya, bloc: $('bloc').value});
    await carrega();
    const saltades = r.saltada ? t` Files sense codi, no carregades: ${r.saltada}.` : '';
    avisa(t`Importació feta. Noves: ${r.nova}. Actualitzades: ${r.actualitzada}.${saltades}`);
  } catch (error) {
    avisa(error.message, true);
  } finally {
    e.target.value = '';
    $('importa').disabled = false;
  }
};

async function pintaCopies() {
  $('descarrega-copia').href = adreca('/copia');
  const copies = await demana(adreca('/api/copies'));
  $('copies').replaceChildren(...copies.map(c => el('tr', {},
    el('td', {textContent: c.data}),
    el('td', {textContent: c.explicacio}),
    el('td', {}, c.malmesa ? el('span', {className: 'estat sobra', textContent: t`Malmesa`, title: t`No es pot recuperar. No s'esborra sola.`})
      : ambIcona('recupera', el('button', {textContent: t`Recupera`, className: 'discret', onclick: () => recupera(c)}))),
  )));
  $('sense-copies').hidden = copies.length > 0;
}

function recupera(copia) {
  dialeg({
    titol: t`Recuperar la còpia del ${copia.data}?`,
    text: t`Les dades tornaran a ser les d'aquell moment. Com estan ara també es desarà en una còpia.`,
    boto: t`Recupera`,
    fes: async () => {
      await envia('/api/recupera', JSON.stringify({nom: copia.nom}));
      await demanaHoraris();  // si era malmès, ara ja es pot fer servir tot
      if (!horari) {  // una còpia antiga no porta el nom: s'ha de posar abans de continuar
        await mostra('horaris');
        return t`Dades recuperades.`;
      }
      await carrega();
      await pintaCopies();
      return t`Dades recuperades.`;
    },
  });
}

$('fes-copia').onclick = async () => {
  try {
    await envia('/api/copia', '{}');
    await pintaCopies();
    avisa(t`Còpia feta.`);
  } catch (error) {
    avisa(error.message, true);
  }
};

// Un detall llarg es plega: se'n veu la primera línia, i la resta en clicar-la.
function detallRegistre(text) {
  const [primera, ...resta] = text.split('\n');
  return resta.length < 6 ? text
    : el('details', {}, el('summary', {textContent: primera}), `\n${resta.join('\n')}`);
}

async function pintaRegistre() {
  const {files} = await demana('/api/registre');
  const columnes = [t`Quan`, t`Horari`, t`Acció`, t`Detall`, t`Resultat`];
  pintaTaula('registre', {
    capcalera: $('capcalera-registre'), cos: $('files-registre'), buit: $('buit-registre'),
    recompte: $('recompte-registre'), cercador: $('cerca-registre'),
    baixa: {boto: $('descarrega-registre'), llista: 'registre'},
    columnes: columnes.map(titol => ({titol, tria: [t`Horari`, t`Acció`, t`Resultat`].includes(titol)})),
    files: files.map(([clau, ...caselles]) => ({
      clau, cerca: caselles.join(' '), botons: [],
      caselles: caselles.map((c, i) => (i === 4 && c !== t`Fet` ? el('span', {className: 'estat sobra', textContent: c})
        : i === 3 ? detallRegistre(c) : c)),
    })),
    senseFiles: t`Encara no hi ha res apuntat.`,
  });
}

const llegeixRegistre = () => pintaRegistre().catch(error => avisa(error.message, true));
$('actualitza-registre').onclick = $('cerca-registre').oninput = llegeixRegistre;

async function mostra(vista) {
  document.querySelector('main').scrollTop = 0;
  for (const boto of document.querySelectorAll('[data-vista]')) {
    boto.classList.toggle('actiu', boto.dataset.vista === vista);
  }
  for (const nom of ['horaris', 'dades', 'carrega', 'desiderates', 'genera', 'retoca', 'exporta', 'copies', 'registre']) {
    $(`vista-${nom}`).hidden = vista !== nom;
  }
  // El selector de bloc és un de sol i acompanya les pantalles que el necessiten.
  const ambBloc = ['dades', 'carrega', 'genera', 'retoca'].includes(vista);
  if (ambBloc) $(`vista-${vista}`).querySelector('header').append($('blocs'));
  $('nou-bloc').hidden = $('esborra-bloc').hidden = vista !== 'dades';
  try {
    if (vista === 'horaris') {
      await pintaHoraris();
    } else if (vista === 'copies') {
      await pintaCopies();
    } else if (vista === 'exporta') {
      await llegeixExporta();
    } else if (vista === 'registre') {
      await pintaRegistre();
    } else {
      await carrega();
      if (vista === 'carrega') await llegeixFeina();
      if (vista === 'desiderates') await llegeixDesiderates();
      if (vista === 'genera') await llegeixGenera();
      if (vista === 'retoca') await llegeixRetoca();
    }
    await pintaRecordatori();
  } catch (error) {
    avisa(error.message, true);
  }
}

for (const boto of document.querySelectorAll('[data-vista]')) boto.onclick = () => mostra(boto.dataset.vista);
$('dialeg-no').onclick = () => $('dialeg').close();
$('tanca').onclick = () => dialeg({
  titol: t`Vols tancar Horaria?`, text: t`Tot el que has fet ja està desat.`, boto: t`Tanca`,
  fes: async () => {
    await demana('/api/tanca', {method: 'POST', headers: {'X-Horaria': '1'}});
    document.querySelector('aside').remove();
    $('peu').remove();
    document.querySelector('main').replaceChildren(el('div', {className: 'targeta'},
      el('h1', {}, t`Horaria s'ha tancat`),
      el('p', {}, t`Ja pots tancar aquesta pestanya. Per tornar-hi, obre Horaria des del menú de programes.`)));
    return t`Horaria s'ha tancat.`;
  },
});
