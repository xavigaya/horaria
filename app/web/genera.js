// El pas 4: generar l'horari d'un bloc i veure'l per grup, docent i aula. Fa servir les funcions d'app.js.
const VISTES_HORARI = {grup: 'Per grup', docent: 'Per docent', aula: 'Per aula', guardia: 'Guàrdies'};
const DIES_SETMANA = ['Dilluns', 'Dimarts', 'Dimecres', 'Dijous', 'Divendres'];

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
  $('travessa').checked = generacio.travessa;
  pintaSenseGrup();
  pintaMateries();
  $('estat-genera').textContent = !disponible
    ? 'No trobo el motor d\'horaris FET en aquest ordinador. S\'ha d\'instal·lar (paquet «fet»).'
    : generat ? `Generat el ${generat.quan}.${generat.canviat ? ' Atenció: les dades han canviat des de llavors.' : ''}`
      + (generacio.incompleixen ? ` Peticions de desiderates sense complir: ${generacio.incompleixen} (mira «Desiderates»).` : '')
    : 'Aquest bloc encara no té horari.';
  $('avisos-genera').replaceChildren(...generacio.avisos.map(textContent => el('li', {textContent})));
  $('resultat').hidden = !generat;
  if (generat) await pintaGraella();
}

async function pintaGraella() {
  $('vistes-horari').replaceChildren(...Object.entries(VISTES_HORARI).map(([clau, titol]) => el('button', {
    className: clau === vistaHorari ? 'activa' : '',
    onclick: () => { vistaHorari = clau; pintaGraella().catch(error => avisa(error.message, true)); },
  }, titol, clau === 'guardia' ? '' : el('span', {className: 'compte', textContent: generacio.codis[clau].length}))));

  const codis = generacio.codis[vistaHorari];
  const triat = codis.includes($('codi-horari').value) ? $('codi-horari').value : codis[0] || '';
  const nom = c => (vistaHorari === 'docent' && generacio.noms[c] ? `${c} (${generacio.noms[c]})` : c);
  $('codi-horari').replaceChildren(...codis.map(c => opcio([c, nom(c)])));
  $('codi-horari').value = triat;
  $('baixa-graella').disabled = $('baixa-graelles').disabled = !triat;
  // De guàrdies només n'hi ha una graella: no cal triar res.
  $('codi-horari').hidden = $('baixa-graelles').hidden = vistaHorari === 'guardia';
  if (!triat) {
    $('graella').replaceChildren(el('tr', {}, el('td', {colSpan: 6, className: 'buit',
      textContent: {aula: 'Cap classe té aula. Posa-la al pas «Càrrega».',
        guardia: 'No es demanen guàrdies en aquest bloc.'}[vistaHorari] || 'No hi ha res.'})));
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

const desaRegles = () => desa('/api/regles', {forats: $('regla-forats').value, minim: $('regla-minim').value});
$('regla-forats').onchange = $('regla-minim').onchange = desaRegles;

// Guàrdies i reunions de departament
function pintaSenseGrup() {
  const {guardies, departaments, reunions, franges, generat} = generacio;
  $('guardia-docents').value = guardies.docents;
  $('guardia-maxim').value = guardies.maxim;
  $('estat-guardies').textContent = !generat || !guardies.docents ? ''
    : guardies.falten ? `Falten docents de guàrdia a ${guardies.falten} hores. Mira-ho a la pestanya «Guàrdies», o puja el màxim per docent.`
    : 'Totes les hores tenen els docents de guàrdia demanats.';
  $('reunions').replaceChildren(...departaments.map(departament => {
    const reunio = reunions.find(r => r.departament === departament);
    const dia = el('select', {ariaLabel: `Dia de la reunió de ${departament}`},
      opcio(['', 'Sense reunió']), ...DIES_SETMANA.map((nom, i) => opcio([i, nom])));
    const hora = el('select', {ariaLabel: `Hora de la reunió de ${departament}`},
      opcio(['', 'Tria l\'hora']), ...franges.map(f => opcio([f.num, `${f.inici}–${f.final}`])));
    dia.value = reunio?.dia ?? '';
    hora.value = reunio?.franja ?? '';
    // Es desa quan hi ha dia i hora, o quan es treu el dia.
    dia.onchange = hora.onchange = () => {
      if (dia.value === '' || hora.value !== '') desa('/api/reunio', {departament, dia: dia.value, franja: hora.value});
    };
    return el('div', {className: 'reunio'}, el('span', {textContent: departament}), dia, hora);
  }));
  if (!departaments.length) {
    $('reunions').append(el('p', {className: 'nota', textContent: 'Posa el departament al professorat, al pas «Dades».'}));
  }
}

// Matèries que només es poden fer a certes hores
let materiaTriada = '';

function pintaMateries() {
  const {materies, vetades, franges} = generacio;
  const limitades = materies.filter(m => vetades[m]).length;
  $('materies-titol').textContent = `Matèries a certes hores${limitades ? ` (${limitades} amb límits)` : ''}`;
  materiaTriada = materies.includes(materiaTriada) ? materiaTriada : materies[0] || '';
  const tria = $('materia-tria');
  tria.replaceChildren(...materies.map(m => opcio([m, vetades[m] ? `${m} (amb límits)` : m])));
  tria.value = materiaTriada;
  tria.hidden = !materies.length;
  if (!materies.length) {
    $('materia-graella').replaceChildren(el('tr', {}, el('td', {className: 'nota',
      textContent: 'Aquest bloc no té cap assignació. Posa-n\'hi al pas «Càrrega».'})));
    return;
  }
  const materia = materiaTriada;
  const vet = new Set((vetades[materia] || []).map(([dia, franja]) => `${dia}-${franja}`));
  const caselles = [];  // [casella, dia, franja]
  const desaHores = () => desa('/api/materia-hores',
    {materia, vetades: caselles.filter(([c]) => !c.checked).map(([, dia, franja]) => [dia, franja])});
  const files = franges.map(f => {
    const seves = DIES_SETMANA.map((nom, dia) => {
      const casella = el('input', {type: 'checkbox', checked: !vet.has(`${dia}-${f.num}`),
        ariaLabel: `${nom} ${f.inici}`, onchange: desaHores});
      caselles.push([casella, dia, f.num]);
      return casella;
    });
    const fila = el('button', {textContent: `${f.inici}–${f.final}`, onclick: () => {
      const totes = seves.every(c => c.checked);
      seves.forEach(c => { c.checked = !totes; });
      desaHores();
    }});
    return el('tr', {}, el('th', {}, fila), ...seves.map(c => el('td', {}, c)));
  });
  $('materia-graella').replaceChildren(
    el('tr', {}, el('th', {textContent: 'Hora'}), ...DIES_SETMANA.map(textContent => el('th', {textContent}))), ...files);
}

$('materia-tria').onchange = () => { materiaTriada = $('materia-tria').value; pintaMateries(); };

async function desa(ruta, valors) {
  try {
    await envia(ruta, JSON.stringify(valors));
    await llegeixGenera();
  } catch (error) {
    avisa(error.message, true);
  }
}
$('travessa').onchange = () => desa('/api/esbarjo', {bloc: $('bloc').value, travessa: $('travessa').checked});
$('guardia-docents').onchange =$('guardia-maxim').onchange = () => desa('/api/guardies',
  {bloc: $('bloc').value, docents: $('guardia-docents').value, maxim: $('guardia-maxim').value});

async function generaHorari(tots) {
  const bloc = $('bloc').value;
  const obert = horari;
  generant = true;
  $('genera').disabled = $('genera-tot').disabled = true;
  $('genera').textContent = 'Generant…';
  $('error-genera').textContent = '';
  $('estat-genera').textContent = 'Col·locant les classes. Pot trigar uns minuts, sobretot amb desiderates.';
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
