// El pas 3: les desiderates del professorat. Fa servir les funcions d'app.js i taules.js.
const DIES_DESIDERATA = [t`Dilluns`, t`Dimarts`, t`Dimecres`, t`Dijous`, t`Divendres`];
const DIES_CURTS = [t`Dl`, t`Dt`, t`Dc`, t`Dj`, t`Dv`];
const PARTS = [['dia', t`Tot el dia`], ['mati', t`Matí`], ['tarda', t`Tarda`]];
const VORES = [['', t`No`], ['mati', t`Matí`], ['tarda', t`Tarda`]];

let desiderates;

async function llegeixDesiderates() {
  desiderates = await demana(adreca('/api/desiderates'));
  pintaDesiderates();
}

const horaDe = num => desiderates.franges.find(f => f.num === num)?.inici;

// El que demana un docent, en poques paraules per a cada columna.
function resum(d) {
  if (!d) return ['', '', '', ''];
  const marca = (text, obliga) => (text && obliga ? t`${text} (obligatori)` : text);
  const hores = d.hores.map(([dia, num]) => `${DIES_CURTS[dia]} ${horaDe(num) || '?'}`).join(', ');
  const lliure = d.lliure_dia === null ? ''
    : DIES_DESIDERATA[d.lliure_dia] + (d.lliure_part === 'dia' ? '' : ` ${Object.fromEntries(PARTS)[d.lliure_part].toLowerCase()}`);
  const vores = [[t`primera`, d.sense_primera], [t`última`, d.sense_ultima]]
    .filter(([, torn]) => torn).map(([nom, torn]) => `${nom} (${Object.fromEntries(VORES)[torn].toLowerCase()})`);
  return [marca(hores, d.obliga_hores), marca(lliure, d.obliga_lliure),
    marca(vores.length ? t`Sense ${vores.join(t` ni `)}` : '', d.obliga_vores)];
}

function compliment({desiderata, incompleix}) {
  if (!desiderata) return '';
  if (!incompleix) return el('span', {className: 'apagat', textContent: t`Sense horari`});
  if (!incompleix.length) return el('span', {className: 'estat be', textContent: t`Tot complert`});
  // En vermell, el que era obligatori; en taronja, la resta. Com a «Retoca».
  const etiqueta = (obligatori, className) => {
    const seves = incompleix.filter(([, o]) => o === obligatori).map(([text]) => (obligatori ? t`${text} (obligatori)` : text));
    return seves.length ? [el('span', {className: `estat ${className}`, textContent: t`No: ${seves.join(', ')}`}), ' '] : [];
  };
  return el('span', {}, ...etiqueta(true, 'sobra'), ...etiqueta(false, 'falta'));
}

function pintaDesiderates() {
  $('limit-desiderates').value = desiderates.limit;
  const amb = desiderates.docents.filter(d => d.desiderata).length;
  $('recompte-docents').textContent = t`${amb} de ${desiderates.docents.length} docents han demanat alguna cosa.`;
  pintaTaula('desiderates', {
    capcalera: $('capcalera-desiderates'), cos: $('files-desiderates'), buit: $('buit-desiderates'),
    recompte: $('recompte-desiderates'), cercador: $('cerca-desiderates'),
    baixa: {boto: $('descarrega-desiderates'), llista: 'desiderates'},
    columnes: [t`Codi`, t`Nom`, t`Hores lliures`, t`Dia o tarda lliure`, t`Entrada i sortida`, t`Compliment`]
      .map(titol => ({titol, tria: false})),
    files: desiderates.docents.map(d => {
      const [hores, lliure, vores] = resum(d.desiderata);
      return {
        clau: d.codi,
        cerca: `${d.codi} ${d.nom} ${d.departament}`,
        caselles: [d.codi, d.nom, hores, lliure, vores, compliment(d)],
        botons: [
          botoIcona('Edita', () => editaDesiderata(d)),
          ...d.desiderata ? [botoIcona('Esborra', () => esborraDesiderata(d))] : [],
        ],
      };
    }),
    senseFiles: t`Encara no hi ha professorat. Afegeix-lo al pas «Dades».`,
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
    el('tr', {}, el('th', {textContent: t`Hora`}),
      ...DIES_DESIDERATA.map((n, i) => el('th', {textContent: DIES_CURTS[i], title: n}))),
    ...desiderates.franges.map(f => el('tr', {}, el('th', {textContent: f.inici}),
      ...DIES_DESIDERATA.map((n, dia) => el('td', {}, el('input', {type: 'checkbox', name: `h-${dia}-${f.num}`,
        checked: demanades.has(`${dia}-${f.num}`), ariaLabel: `${n} ${f.inici}`}))))));
  const tria = (name, etiqueta, opcions, valor) => {
    const select = el('select', {name}, ...opcions.map(opcio));
    select.value = valor;
    return el('label', {}, etiqueta, select);
  };
  const obliga = (name, checked) => casella(name, checked, t`Obligatori: s'ha de complir sempre`);
  const bloc = (titol, ...fills) => el('fieldset', {}, el('legend', {textContent: titol}), ...fills);

  dialeg({
    titol: t`Desiderata de ${nom ? `${codi} (${nom})` : codi}`,
    camps: [{node: el('div', {className: 'desiderata'},
      bloc(t`Hores que vol lliures (com a màxim ${desiderates.limit})`, graella, obliga('obliga_hores', d.obliga_hores)),
      el('div', {},
        bloc(t`Un dia o mitja jornada lliure`,
          tria('lliure_dia', t`Dia`, [['', t`Cap`], ...DIES_DESIDERATA.map((n, i) => [i, n])], d.lliure_dia ?? ''),
          tria('lliure_part', t`Quina part`, PARTS, d.lliure_part || 'dia'),
          obliga('obliga_lliure', d.obliga_lliure)),
        bloc(t`Entrar tard o plegar aviat`,
          tria('sense_primera', t`Sense la primera hora`, VORES, d.sense_primera),
          tria('sense_ultima', t`Sense l'última hora`, VORES, d.sense_ultima),
          obliga('obliga_vores', d.obliga_vores))))}],
    fes: valors => canviaDesiderata('/api/desiderates/desa', {
      ...valors, codi,
      hores: Object.keys(valors).filter(k => k.startsWith('h-')).map(k => k.split('-').slice(1).map(Number)),
    }, t`S'ha desat la desiderata de ${codi}.`),
  });
}

function esborraDesiderata({codi}) {
  dialeg({
    titol: t`Esborrar la desiderata de ${codi}?`,
    text: t`Abans es desa una còpia de seguretat.`,
    boto: t`Esborra`,
    perill: true,
    fes: () => canviaDesiderata('/api/desiderates/esborra', {codi}, t`S'ha esborrat la desiderata de ${codi}.`),
  });
}

$('limit-desiderates').onchange = () => canviaDesiderata('/api/desiderates/limit',
  {limit: $('limit-desiderates').value}, t`S'ha desat el límit.`)
  .then(avisa, error => avisa(error.message, true));
$('cerca-desiderates').oninput = () => pintaDesiderates();
$('importa-desiderates').onclick = () => $('fitxer-desiderates').click();
$('fitxer-desiderates').onchange = async e => {
  const fitxer = e.target.files[0];
  if (!fitxer) return;
  $('importa-desiderates').disabled = true;
  avisa(t`Important…`);
  try {
    const r = await envia('/api/desiderates/importa', fitxer);
    await llegeixDesiderates();
    avisa(t`Importació feta. Desiderates carregades: ${r.importades}.`);
  } catch (error) {
    avisa(error.message, true);
  } finally {
    e.target.value = '';
    $('importa-desiderates').disabled = false;
  }
};
