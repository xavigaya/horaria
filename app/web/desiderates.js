// El pas 3: les desiderates del professorat. Fa servir les funcions d'app.js i taules.js.
const DIES_DESIDERATA = ['Dilluns', 'Dimarts', 'Dimecres', 'Dijous', 'Divendres'];
const DIES_CURTS = ['Dl', 'Dt', 'Dc', 'Dj', 'Dv'];
const PARTS = [['dia', 'Tot el dia'], ['mati', 'Matí'], ['tarda', 'Tarda']];
const VORES = [['', 'No'], ['mati', 'Matí'], ['tarda', 'Tarda']];

let desiderates;

async function llegeixDesiderates() {
  desiderates = await demana(adreca('/api/desiderates'));
  pintaDesiderates();
}

const horaDe = num => desiderates.franges.find(f => f.num === num)?.inici;

// El que demana un docent, en poques paraules per a cada columna.
function resum(d) {
  if (!d) return ['', '', '', ''];
  const marca = (text, obliga) => (text && obliga ? `${text} (obligatori)` : text);
  const hores = d.hores.map(([dia, num]) => `${DIES_CURTS[dia]} ${horaDe(num) || '?'}`).join(', ');
  const lliure = d.lliure_dia === null ? ''
    : DIES_DESIDERATA[d.lliure_dia] + (d.lliure_part === 'dia' ? '' : ` ${Object.fromEntries(PARTS)[d.lliure_part].toLowerCase()}`);
  const vores = [['primera', d.sense_primera], ['última', d.sense_ultima]]
    .filter(([, torn]) => torn).map(([nom, torn]) => `${nom} (${Object.fromEntries(VORES)[torn].toLowerCase()})`);
  return [marca(hores, d.obliga_hores), marca(lliure, d.obliga_lliure),
    marca(vores.length ? `Sense ${vores.join(' ni ')}` : '', d.obliga_vores)];
}

function compliment({desiderata, incompleix}) {
  if (!desiderata) return '';
  if (!incompleix) return el('span', {className: 'apagat', textContent: 'Sense horari'});
  return el('span', {className: `estat ${incompleix.length ? 'falta' : 'be'}`,
    textContent: incompleix.length ? `No: ${incompleix.join(', ')}` : 'Tot complert'});
}

function pintaDesiderates() {
  $('limit-desiderates').value = desiderates.limit;
  const amb = desiderates.docents.filter(d => d.desiderata).length;
  $('recompte-docents').textContent = `${amb} de ${desiderates.docents.length} docents han demanat alguna cosa.`;
  pintaTaula('desiderates', {
    capcalera: $('capcalera-desiderates'), cos: $('files-desiderates'), buit: $('buit-desiderates'),
    recompte: $('recompte-desiderates'), cercador: $('cerca-desiderates'),
    baixa: {boto: $('descarrega-desiderates'), llista: 'desiderates'},
    columnes: ['Codi', 'Nom', 'Hores lliures', 'Dia o tarda lliure', 'Entrada i sortida', 'Compliment']
      .map(titol => ({titol, tria: false})),
    files: desiderates.docents.map(d => {
      const [hores, lliure, vores] = resum(d.desiderata);
      return {
        clau: d.codi,
        cerca: `${d.codi} ${d.nom} ${d.departament}`,
        caselles: [d.codi, d.nom, hores, lliure, vores, compliment(d)],
        botons: [
          el('button', {textContent: 'Edita', className: 'discret', onclick: () => editaDesiderata(d)}),
          ...d.desiderata ? [el('button', {textContent: 'Esborra', className: 'discret vermell',
            onclick: () => esborraDesiderata(d)})] : [],
        ],
      };
    }),
    senseFiles: 'Encara no hi ha professorat. Afegeix-lo al pas «Dades».',
  });
}

async function canviaDesiderata(cami, cos, missatge) {
  await envia(cami, JSON.stringify(cos));
  await llegeixDesiderates();
  return missatge;
}

const casella = (name, checked, text, extres = {}) => el('label', {className: 'marca-opcio'},
  el('input', {type: 'checkbox', name, checked, ...extres}), text);

function editaDesiderata({codi, nom, desiderata}) {
  const d = desiderata || {hores: [], lliure_dia: null, lliure_part: 'dia', sense_primera: '', sense_ultima: ''};
  const demanades = new Set(d.hores.map(([dia, num]) => `${dia}-${num}`));
  const graella = el('table', {className: 'quadricula'},
    el('tr', {}, el('th', {textContent: 'Hora'}),
      ...DIES_DESIDERATA.map((n, i) => el('th', {textContent: DIES_CURTS[i], title: n}))),
    ...desiderates.franges.map(f => el('tr', {}, el('th', {textContent: f.inici}),
      ...DIES_DESIDERATA.map((n, dia) => el('td', {}, el('input', {type: 'checkbox', name: `h-${dia}-${f.num}`,
        checked: demanades.has(`${dia}-${f.num}`), ariaLabel: `${n} ${f.inici}`}))))));
  const tria = (name, etiqueta, opcions, valor) => {
    const select = el('select', {name}, ...opcions.map(opcio));
    select.value = valor;
    return el('label', {}, etiqueta, select);
  };
  const obliga = (name, checked) => casella(name, checked, 'Obligatori: s\'ha de complir sempre');
  const bloc = (titol, ...fills) => el('fieldset', {}, el('legend', {textContent: titol}), ...fills);

  dialeg({
    titol: `Desiderata de ${nom ? `${codi} (${nom})` : codi}`,
    camps: [{node: el('div', {className: 'desiderata'},
      bloc(`Hores que vol lliures (com a màxim ${desiderates.limit})`, graella, obliga('obliga_hores', d.obliga_hores)),
      el('div', {},
        bloc('Un dia o mitja jornada lliure',
          tria('lliure_dia', 'Dia', [['', 'Cap'], ...DIES_DESIDERATA.map((n, i) => [i, n])], d.lliure_dia ?? ''),
          tria('lliure_part', 'Quina part', PARTS, d.lliure_part || 'dia'),
          obliga('obliga_lliure', d.obliga_lliure)),
        bloc('Entrar tard o plegar aviat',
          tria('sense_primera', 'Sense la primera hora', VORES, d.sense_primera),
          tria('sense_ultima', 'Sense l\'última hora', VORES, d.sense_ultima),
          obliga('obliga_vores', d.obliga_vores))))}],
    fes: valors => canviaDesiderata('/api/desiderates/desa', {
      ...valors, codi,
      hores: Object.keys(valors).filter(k => k.startsWith('h-')).map(k => k.split('-').slice(1).map(Number)),
    }, `S'ha desat la desiderata de ${codi}.`),
  });
}

function esborraDesiderata({codi}) {
  dialeg({
    titol: `Esborrar la desiderata de ${codi}?`,
    text: 'Abans es desa una còpia de seguretat.',
    boto: 'Esborra',
    perill: true,
    fes: () => canviaDesiderata('/api/desiderates/esborra', {codi}, `S'ha esborrat la desiderata de ${codi}.`),
  });
}

$('limit-desiderates').onchange = () => canviaDesiderata('/api/desiderates/limit',
  {limit: $('limit-desiderates').value}, 'S\'ha desat el límit.')
  .then(avisa, error => avisa(error.message, true));
$('cerca-desiderates').oninput = () => pintaDesiderates();
$('importa-desiderates').onclick = () => $('fitxer-desiderates').click();
$('fitxer-desiderates').onchange = async e => {
  const fitxer = e.target.files[0];
  if (!fitxer) return;
  $('importa-desiderates').disabled = true;
  avisa('Important…');
  try {
    const r = await envia('/api/desiderates/importa', fitxer);
    await llegeixDesiderates();
    avisa(`Importació feta. Desiderates carregades: ${r.importades}.`);
  } catch (error) {
    avisa(error.message, true);
  } finally {
    e.target.value = '';
    $('importa-desiderates').disabled = false;
  }
};
