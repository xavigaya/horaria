// El pas 4: generar l'horari d'un bloc i veure'l per grup, docent i aula. Fa servir les funcions d'app.js.
const VISTES_HORARI = {grup: 'Per grup', docent: 'Per docent', aula: 'Per aula'};

let generacio;  // l'estat del bloc triat
let vistaHorari = 'grup';
let generant = false;
let opcionsDe = '';  // de quin horari i bloc són les caselles marcades
let peticio = 0;  // per descartar respostes d'una tria anterior

async function llegeixGenera() {
  const aquesta = ++peticio;
  const bloc = $('bloc').value;
  const resposta = await demana(adreca('/api/genera', {bloc}));
  if (aquesta !== peticio) return;
  generacio = resposta;
  $('error-genera').textContent = '';
  const {generat, disponible} = generacio;
  // En canviar de bloc es posa la seva casella; si no, es respecta el que s'hi hagi marcat.
  if (opcionsDe !== `${horari}|${bloc}`) {
    opcionsDe = `${horari}|${bloc}`;
    $('sense-forats').checked = generat ? generat.sense_forats : true;
  }
  $('genera').disabled = $('genera-tot').disabled = generant || !disponible;
  $('genera').textContent = generant ? 'Generant…' : generat ? 'Torna a generar' : 'Genera l\'horari';
  for (const [regla, valor] of Object.entries(generacio.regles)) {
    const tria = $(`regla-${regla}`);
    if (valor !== null && ![...tria.options].some(o => o.value === String(valor))) tria.append(opcio([valor, valor]));
    tria.value = valor ?? '';
  }
  $('estat-genera').textContent = !disponible
    ? 'No trobo el motor d\'horaris FET en aquest ordinador. S\'ha d\'instal·lar (paquet «fet»).'
    : generat ? `Generat el ${generat.quan}.${generat.canviat ? ' Atenció: les dades han canviat des de llavors.' : ''}`
    : 'Aquest bloc encara no té horari.';
  $('avisos-genera').replaceChildren(...generacio.avisos.map(textContent => el('li', {textContent})));
  $('resultat').hidden = !generat;
  if (generat) await pintaGraella();
}

async function pintaGraella() {
  $('vistes-horari').replaceChildren(...Object.entries(VISTES_HORARI).map(([clau, titol]) => el('button', {
    className: clau === vistaHorari ? 'activa' : '',
    onclick: () => { vistaHorari = clau; pintaGraella().catch(error => avisa(error.message, true)); },
  }, titol, el('span', {className: 'compte', textContent: generacio.codis[clau].length}))));

  const codis = generacio.codis[vistaHorari];
  const triat = codis.includes($('codi-horari').value) ? $('codi-horari').value : codis[0] || '';
  $('codi-horari').replaceChildren(...codis.map(c => opcio([c, c])));
  $('codi-horari').value = triat;
  $('baixa-graella').disabled = $('baixa-graelles').disabled = !triat;
  if (!triat) {
    $('graella').replaceChildren(el('tr', {}, el('td', {colSpan: 6, className: 'buit',
      textContent: vistaHorari === 'aula' ? 'Cap classe té aula. Posa-la al pas «Càrrega».' : 'No hi ha res.'})));
    return;
  }
  const {files} = await demana(adreca('/api/graella', {bloc: $('bloc').value, vista: vistaHorari, codi: triat}));
  $('graella').replaceChildren(...files.map(({franja, caselles}) => {
    const hora = el('td', {textContent: `${franja.inici}–${franja.final}`});
    if (franja.tipus !== 'classe') {
      return el('tr', {className: 'esbarjo'}, hora, el('td', {colSpan: 5, textContent: 'Esbarjo'}));
    }
    return el('tr', {}, hora, ...caselles.map(casella => el('td', {}, ...casella.map(([que, on]) =>
      el('div', {className: 'classe'}, que, el('small', {textContent: on}))))));
  }));
}

async function desaRegles() {
  try {
    await envia('/api/regles', JSON.stringify({forats: $('regla-forats').value, minim: $('regla-minim').value}));
    await llegeixGenera();
  } catch (error) {
    avisa(error.message, true);
  }
}
$('regla-forats').onchange = $('regla-minim').onchange = desaRegles;

async function generaHorari(tots) {
  const bloc = $('bloc').value;
  const obert = horari;
  generant = true;
  $('genera').disabled = $('genera-tot').disabled = true;
  $('genera').textContent = 'Generant…';
  $('error-genera').textContent = '';
  $('estat-genera').textContent = 'Col·locant les classes. Pot trigar uns dos minuts.';
  let problema = '';
  try {
    const r = await envia('/api/genera', JSON.stringify({bloc, tots, sense_forats: $('sense-forats').checked}));
    avisa(`Horari generat en ${r.segons || 'menys d\'1'} s${tots ? `: ${r.blocs.join(', ')}` : ''}.`);
  } catch (error) {
    problema = error.message;
  }
  generant = false;
  if (horari !== obert) return;
  await llegeixGenera().catch(error => avisa(error.message, true));
  $('error-genera').textContent = problema;
  // Si el motiu ja sortia com a avís, ara només es deixa com a error.
  for (const avis of [...$('avisos-genera').children]) if (avis.textContent === problema) avis.remove();
}
$('genera').onclick = () => generaHorari(false);
$('genera-tot').onclick = () => generaHorari(true);

$('codi-horari').onchange = () => pintaGraella().catch(error => avisa(error.message, true));

const baixaGraella = codi => baixaFitxer(adreca('/exporta-horari', {bloc: $('bloc').value, vista: vistaHorari, codi}));
$('baixa-graella').onclick = () => baixaGraella($('codi-horari').value);
$('baixa-graelles').onclick = () => baixaGraella('');
