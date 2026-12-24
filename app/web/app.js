// La pantalla. Els textos s'escriuen sempre amb textContent, mai com a HTML.
const LLISTES = {
  professorat: {titol: 'Professorat', camps: ['codi', 'departament'],
    explicacio: 'El professorat és comú a tots els blocs. Només es desa el codi i el departament.'},
  grups: {titol: 'Grups', camps: ['codi', 'nom'],
    explicacio: 'Grups del bloc triat.'},
  materies: {titol: 'Matèries', camps: ['codi', 'nom', 'departament'],
    explicacio: 'Matèries i mòduls del bloc triat.'},
  aules: {titol: 'Aules', camps: ['codi', 'nom'],
    explicacio: 'Les aules són comunes a tots els blocs.'},
};
const AMB_BLOC = ['grups', 'materies'];
const ETIQUETES = {codi: 'Codi', nom: 'Nom', departament: 'Departament'};

let dades;
let pestanya = 'professorat';
const $ = id => document.getElementById(id);

function el(nom, atributs = {}, ...fills) {
  const node = Object.assign(document.createElement(nom), atributs);
  node.append(...fills);
  return node;
}

function digues(text, error = false) {
  $('missatge').textContent = text;
  $('missatge').className = error ? 'error' : 'be';
}

async function envia(cami, cos, parametres = {}) {
  const resposta = await fetch(`${cami}?${new URLSearchParams(parametres)}`, {
    method: 'POST', headers: {'X-Horaria': '1'}, body: cos,
  });
  const resultat = await resposta.json();
  if (!resposta.ok) throw new Error(resultat.error);
  return resultat;
}

// Fa una acció, torna a llegir les dades i explica què ha passat.
async function accio(fes) {
  try {
    const text = await fes();
    await carrega();
    digues(text);
  } catch (e) {
    digues(e.message, true);
  }
}

async function carrega(bloc = $('bloc').value) {
  dades = await (await fetch('/api/dades')).json();
  $('bloc').replaceChildren(...dades.blocs.map(b => el('option', {value: b, textContent: b})));
  if (dades.blocs.includes(bloc)) $('bloc').value = bloc;
  pinta();
}

function visibles(llista) {
  const files = dades[llista];
  return AMB_BLOC.includes(llista) ? files.filter(f => f.bloc === $('bloc').value) : files;
}

function pinta() {
  const {camps, explicacio} = LLISTES[pestanya];
  $('pestanyes').replaceChildren(...Object.entries(LLISTES).map(([clau, l]) => el('button', {
    textContent: `${l.titol} (${visibles(clau).length})`,
    className: clau === pestanya ? 'activa' : '',
    onclick: () => { pestanya = clau; $('formulari').replaceChildren(); digues(''); pinta(); },
  })));
  $('explicacio').textContent = explicacio;
  $('plantilla').href = `/plantilla?taula=${pestanya}`;

  // El formulari només es refà en canviar de pestanya, per no perdre el que s'està escrivint.
  if (!$('formulari').children.length) {
    $('formulari').replaceChildren(
      ...camps.map(c => el('label', {}, ETIQUETES[c], el('input', {name: c, required: c === 'codi'}))),
      el('button', {textContent: 'Desa'}),
    );
  }
  $('capcalera').replaceChildren(el('tr', {}, ...camps.map(c => el('th', {textContent: ETIQUETES[c]})), el('th')));

  const files = visibles(pestanya).map(fila => el('tr', {},
    ...camps.map(c => el('td', {textContent: fila[c]})),
    el('td', {}, el('button', {textContent: 'Esborra', className: 'secundari', onclick: () => {
      if (confirm(`Vols esborrar «${fila.codi}»?`)) accio(async () => {
        await envia('/api/esborra', JSON.stringify({codi: fila.codi}), {taula: pestanya});
        return `S'ha esborrat «${fila.codi}».`;
      });
    }})),
  ));
  $('files').replaceChildren(...(files.length ? files
    : [el('tr', {}, el('td', {colSpan: camps.length + 1, textContent: 'Encara no hi ha res.'}))]));
}

$('bloc').onchange = () => { digues(''); pinta(); };

$('nou-bloc').onsubmit = e => {
  e.preventDefault();
  const nom = $('nom-bloc').value.trim();
  accio(async () => {
    await envia('/api/bloc', JSON.stringify({nom}));
    $('nom-bloc').value = '';
    await carrega(nom);
    return `S'ha creat el bloc «${nom}».`;
  });
};

$('esborra-bloc').onclick = () => {
  const nom = $('bloc').value;
  if (nom && confirm(`Vols esborrar el bloc «${nom}»?`)) accio(async () => {
    await envia('/api/esborra-bloc', JSON.stringify({nom}));
    return `S'ha esborrat el bloc «${nom}».`;
  });
};

$('formulari').onsubmit = e => {
  e.preventDefault();
  const formulari = e.target;
  const fila = Object.fromEntries(new FormData(formulari));
  if (AMB_BLOC.includes(pestanya)) fila.bloc = $('bloc').value;
  accio(async () => {
    const {resultat} = await envia('/api/desa', JSON.stringify(fila), {taula: pestanya});
    formulari.reset();
    return `«${fila.codi.trim()}»: fila ${resultat}.`;
  });
};

$('fitxer').onchange = e => {
  const fitxer = e.target.files[0];
  if (!fitxer) return;
  accio(async () => {
    try {
      const r = await envia('/api/importa', fitxer, {taula: pestanya, bloc: $('bloc').value});
      const saltades = r.saltada ? ` ${r.saltada} files sense codi no s'han carregat.` : '';
      return `Importat: ${r.nova} de noves i ${r.actualitzada} d'actualitzades.${saltades}`;
    } finally {
      e.target.value = '';
    }
  });
};

carrega();
