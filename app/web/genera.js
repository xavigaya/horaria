// El pas 4: generar l'horari d'un bloc i veure'l per grup, docent i aula. Fa servir les funcions d'app.js.
const VISTES_HORARI = {grup: t`Per grup`, docent: t`Per docent`, aula: t`Per aula`, guardia: t`Guàrdies`};
const DIES_SETMANA = [t`Dilluns`, t`Dimarts`, t`Dimecres`, t`Dijous`, t`Divendres`];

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
  $('genera').textContent = generant ? t`Generant…` : generat ? t`Torna a generar` : t`Genera l'horari`;
  $('genera').dataset.icona = generat ? 'regenera' : 'genera';
  for (const [regla, valor] of Object.entries(generacio.regles)) {
    const tria = $(`regla-${regla}`);
    if (valor !== null && ![...tria.options].some(o => o.value === String(valor))) tria.append(opcio([valor, valor]));
    tria.value = valor ?? '';
  }
  $('travessa').checked = generacio.travessa;
  pintaSenseGrup();
  pintaMateries();
  $('estat-genera').textContent = !disponible
    ? t`No trobo el motor d'horaris FET en aquest ordinador. S'ha d'instal·lar (paquet «fet»).`
    : generat ? t`Generat el ${generat.quan}.${generat.canviat ? t` Atenció: les dades han canviat des de llavors.` : ''}`
      + (generacio.incompleixen ? t` Peticions de desiderates sense complir: ${generacio.incompleixen} (mira «Desiderates»).` : '')
    : t`Aquest bloc encara no té horari.`;
  $('avisos-genera').replaceChildren(...generacio.avisos.map(textContent => el('li', {textContent})));
  $('resultat').hidden = !generat;
  if (generat) await pintaGraella();
}

async function pintaGraella() {
  $('vistes-horari').replaceChildren(...Object.entries(VISTES_HORARI).map(([clau, titol]) => el('button', {
    className: clau === vistaHorari ? 'activa' : '',
    onclick: () => { vistaHorari = clau; pintaGraella().catch(error => avisa(error.message, true)); },
  }, titol, clau === 'guardia' ? '' : el('span', {className: 'compte', textContent: generacio.codis[clau].length}))));

  const nom = c => (vistaHorari === 'docent' && generacio.noms[c] ? `${c} (${generacio.noms[c]})` : c);
  const parelles = vistaHorari === 'grup' ? perNom('grups', generacio.codis.grup)
    : generacio.codis[vistaHorari].map(c => [c, nom(c)]);
  const codis = parelles.map(([codi]) => codi);
  const triat = codis.includes($('codi-horari').value) ? $('codi-horari').value : codis[0] || '';
  $('codi-horari').replaceChildren(...parelles.map(opcio));
  $('codi-horari').value = triat;
  for (const id of ['baixa-graella', 'baixa-graelles', 'imprimeix-graella', 'imprimeix-graelles']) $(id).disabled = !triat;
  // De guàrdies només n'hi ha una graella: no cal triar res.
  $('codi-horari').hidden = $('baixa-graelles').hidden = $('imprimeix-graelles').hidden = vistaHorari === 'guardia';
  if (!triat) {
    $('graella').replaceChildren(el('tr', {}, el('td', {colSpan: 6, className: 'buit',
      textContent: {aula: t`Cap classe té aula. Posa-la al pas «Càrrega».`,
        guardia: t`No es demanen guàrdies en aquest bloc.`}[vistaHorari] || t`No hi ha res.`})));
    return;
  }
  const {files} = await demana(adreca('/api/graella', {bloc: $('bloc').value, vista: vistaHorari, codi: triat}));
  // A les guàrdies hi ha llistes de noms que s'han de veure senceres.
  $('graella').closest('table').classList.toggle('retalla', vistaHorari !== 'guardia');
  $('graella').replaceChildren(...filesGraella(files));
}

// Les files d'una graella, sense les hores buides dels extrems.
function filesGraella(files) {
  return retallaHores(files).map(({franja, caselles}) => {
    const hora = el('td', {textContent: `${franja.inici}–${franja.final}`});
    if (franja.tipus !== 'classe') {
      return el('tr', {className: 'esbarjo'}, hora, el('td', {colSpan: 5, textContent: t`Esbarjo`}));
    }
    return el('tr', {}, hora, ...caselles.map(casella => el('td', {}, ...casella.map(([que, on]) =>
      el('div', {className: 'classe', title: `${que}\n${on}`},
        liniaClasse('span', que), liniaClasse('small', on))))));
  });
}

// Imprimir (o desar en PDF, des de la mateixa finestra del navegador): un full per cada horari.
async function imprimeix(codis) {
  const bloc = $('bloc').value;
  const vista = vistaHorari;
  const noms = Object.fromEntries([...$('codi-horari').options].map(o => [o.value, o.textContent]));
  const titol = codi => (vista === 'guardia' ? t`Guàrdies` : `${{grup: t`Grup`, docent: t`Docent`, aula: t`Aula`}[vista]} ${noms[codi]}`);
  const peu = [$('horari-institut').textContent, $('horari-curs').textContent, bloc].join(' · ');
  const fulls = [];
  for (const codi of codis) {
    const {files} = await demana(adreca('/api/graella', {bloc, vista, codi}));
    fulls.push(el('section', {}, el('h2', {textContent: titol(codi)}), el('p', {textContent: peu}),
      el('table', {className: 'graella'},
        el('thead', {}, el('tr', {}, ...[t`Hora`, ...DIES_SETMANA].map(textContent => el('th', {textContent})))),
        el('tbody', {}, ...filesGraella(files)))));
  }
  $('impressio').replaceChildren(...fulls);
  window.print();
}

window.addEventListener('afterprint', () => $('impressio').replaceChildren());
const imprimeixAmbAvis = codis => imprimeix(codis).catch(error => avisa(error.message, true));
$('imprimeix-graella').onclick = () => imprimeixAmbAvis([$('codi-horari').value]);
$('imprimeix-graelles').onclick = () => imprimeixAmbAvis([...$('codi-horari').options].map(o => o.value));

// Una línia d'una classe. Si porta una llista de noms, s'ha de veure sencera, un a sota l'altre.
const liniaClasse = (nom, text) => el(nom, {textContent: text, className: text.includes('\n') ? 'llista' : ''});

// S'ensenya el matí sencer o la tarda sencera, o el dia sencer si hi ha feina a totes dues bandes.
// `cal` diu quines hores compten encara que no hi hagi classe.
const INICI_TARDA = '15:00';  // el mateix que a carrega.py

function retallaHores(files, cal = () => false) {
  const plena = ({franja, caselles}) => franja.tipus === 'classe' && (caselles.some(c => c.length) || cal(franja));
  const tarda = ({franja}) => franja.inici >= INICI_TARDA;
  const parts = new Set(files.filter(plena).map(tarda));
  if (parts.size !== 1) return files;
  const delTorn = f => f.franja.tipus === 'classe' && parts.has(tarda(f));
  // Els esbarjos d'entremig hi van; el que separa el matí de la tarda, no.
  return files.slice(files.findIndex(delTorn), files.findLastIndex(delTorn) + 1);
}

const desaRegles = () => desa('/api/regles', {forats: $('regla-forats').value, minim: $('regla-minim').value});
$('regla-forats').onchange = $('regla-minim').onchange = desaRegles;

// Guàrdies i reunions de departament
function pintaSenseGrup() {
  const {guardies, departaments, reunions, franges, generat} = generacio;
  $('guardia-docents').value = guardies.docents;
  $('guardia-maxim').value = guardies.maxim;
  $('estat-guardies').textContent = !generat || !guardies.docents ? ''
    : guardies.falten ? t`Falten docents de guàrdia a ${guardies.falten} hores. Mira-ho a la pestanya «Guàrdies», o puja el màxim per docent.`
    : t`Totes les hores tenen els docents de guàrdia demanats.`;
  if (generacio.carrecs_sense_lloc) {
    $('estat-guardies').textContent += t` No s'han pogut col·locar ${generacio.carrecs_sense_lloc} hores de càrrec.`;
  }
  $('reunions').replaceChildren(...departaments.map(departament => {
    const reunio = reunions.find(r => r.departament === departament);
    const dia = el('select', {ariaLabel: t`Dia de la reunió de ${departament}`},
      opcio(['', t`Sense reunió`]), ...DIES_SETMANA.map((nom, i) => opcio([i, nom])));
    const hora = el('select', {ariaLabel: t`Hora de la reunió de ${departament}`},
      opcio(['', t`Tria l'hora`]), ...franges.map(f => opcio([f.num, `${f.inici}–${f.final}`])));
    dia.value = reunio?.dia ?? '';
    hora.value = reunio?.franja ?? '';
    // Es desa quan hi ha dia i hora, o quan es treu el dia.
    dia.onchange = hora.onchange = () => {
      if (dia.value === '' || hora.value !== '') desa('/api/reunio', {departament, dia: dia.value, franja: hora.value});
    };
    return el('div', {className: 'reunio'}, el('span', {textContent: departament}), dia, hora);
  }));
  if (!departaments.length) {
    $('reunions').append(el('p', {className: 'nota', textContent: t`Posa el departament al professorat, al pas «Dades».`}));
  }
  pintaReunionsFixes();
}

// Claustre, equip directiu i les altres reunions que es fan cada setmana
function pintaReunionsFixes() {
  const {reunions_fixes: fixes, reunions, franges} = generacio;
  const total = fixes.length + reunions.length;
  $('reunions-titol').textContent = t`Reunions${total ? ` (${total})` : ''}`;
  $('reunions-fixes').replaceChildren(...fixes.map(r => {
    const inici = franges.find(f => f.num === r.franja)?.inici;
    const qui = r.tots ? t`Tot el professorat` : t`${r.docents.length} docents`;
    return el('div', {className: 'reunio'},
      el('span', {textContent: r.nom}),
      `${DIES_SETMANA[r.dia]} ${inici}${r.durada > 1 ? ` (${r.durada} h)` : ''} · ${qui}`,
      botoIcona('Edita', () => formulariReunio(r)),
      botoIcona('Esborra', () => esborraReunio(r)));
  }));
}

// La llista del professorat amb caselles i un cercador per codi, nom o departament.
function triaDocents(triats) {
  const files = dades.professorat.map(p => {
    const text = [p.codi, p.nom, p.departament].filter(Boolean).join(' · ');
    return {cerca: senseAccents(text), fila: el('label', {className: 'marca-opcio'},
      el('input', {type: 'checkbox', name: `d-${p.codi}`, checked: triats.includes(p.codi)}), text)};
  });
  const cercador = el('input', {type: 'search', placeholder: t`Cerca un docent…`, ariaLabel: t`Cerca un docent`,
    autocomplete: 'off'});
  cercador.oninput = () => files.forEach(f => { f.fila.hidden = !f.cerca.includes(senseAccents(cercador.value.trim())); });
  cercador.onkeydown = e => { if (e.key === 'Enter') e.preventDefault(); };
  return el('div', {className: 'tria-docents'}, cercador, el('div', {}, ...files.map(f => f.fila)));
}

function formulariReunio(r = {}) {
  const {franges} = generacio;
  const tots = el('label', {className: 'marca-opcio tots'},
    el('input', {type: 'checkbox', name: 'tots', checked: !!r.tots}), t`Tot el professorat`);
  const llista = triaDocents(r.tots ? [] : r.docents || []);
  llista.hidden = !!r.tots;
  tots.firstChild.onchange = e => { llista.hidden = e.target.checked; };
  dialeg({
    titol: r.id ? t`Edita «${r.nom}»` : t`Nova reunió setmanal`,
    camps: [
      {nom: 'nom', etiqueta: t`Nom`, valor: r.nom,
        suggeriments: [t`Claustre`, t`Equip directiu`, t`Coordinació pedagògica`, t`Equip docent`].map(n => [n, ''])},
      {nom: 'dia', etiqueta: t`Dia`, valor: r.dia, opcions: DIES_SETMANA.map((nom, i) => [i, nom])},
      {nom: 'franja', etiqueta: t`Comença a les`, valor: r.franja, opcions: franges.map(f => [f.num, f.inici])},
      {nom: 'durada', etiqueta: t`Hores que dura`, valor: r.durada, opcions: [1, 2, 3, 4].map(n => [n, n])},
      {node: tots},
      {node: llista},
    ],
    fes: async valors => {
      const docents = Object.keys(valors).filter(k => k.startsWith('d-')).map(k => k.slice(2));
      await envia('/api/reunio-fixa/desa', JSON.stringify({...valors, id: r.id, tots: !!valors.tots, docents}));
      await llegeixGenera();
      return t`S'ha desat «${valors.nom.trim()}».`;
    },
  });
}

function esborraReunio(r) {
  dialeg({
    titol: t`Esborrar la reunió «${r.nom}»?`,
    text: t`Abans es desa una còpia de seguretat.`,
    boto: t`Esborra`,
    perill: true,
    fes: async () => {
      await envia('/api/reunio-fixa/esborra', JSON.stringify({id: r.id}));
      await llegeixGenera();
      return t`S'ha esborrat «${r.nom}».`;
    },
  });
}

$('nova-reunio').onclick = () => formulariReunio();

// Matèries que només es poden fer a certes hores
let materiaTriada = '';

function pintaMateries() {
  const {materies, vetades, franges} = generacio;
  const limitades = materies.filter(m => vetades[m]).length;
  $('materies-titol').textContent = t`Matèries a certes hores${limitades ? t` (${limitades} amb límits)` : ''}`;
  const parelles = perNom('materies', materies);
  materiaTriada = materies.includes(materiaTriada) ? materiaTriada : parelles[0]?.[0] || '';
  const tria = $('materia-tria');
  tria.replaceChildren(...parelles.map(([m, nom]) => opcio([m, vetades[m] ? t`${nom} (amb límits)` : nom])));
  tria.value = materiaTriada;
  tria.hidden = !materies.length;
  if (!materies.length) {
    $('materia-graella').replaceChildren(el('tr', {}, el('td', {className: 'nota',
      textContent: t`Aquest bloc no té cap assignació. Posa-n'hi al pas «Càrrega».`})));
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
    el('tr', {}, el('th', {textContent: t`Hora`}), ...DIES_SETMANA.map(textContent => el('th', {textContent}))), ...files);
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
$('guardia-docents').onchange = $('guardia-maxim').onchange = () => desa('/api/guardies',
  {bloc: $('bloc').value, docents: $('guardia-docents').value, maxim: $('guardia-maxim').value});

async function generaHorari(tots) {
  const bloc = $('bloc').value;
  const obert = horari;
  generant = true;
  $('genera').disabled = $('genera-tot').disabled = true;
  $('genera').textContent = t`Generant…`;
  $('error-genera').textContent = '';
  $('estat-genera').textContent = t`Col·locant les classes. Pot trigar uns minuts, sobretot amb desiderates.`;
  let problema = '';
  try {
    const r = await envia('/api/genera', JSON.stringify({bloc, tots, sense_forats: $('sense-forats').checked}));
    avisa(t`Horari generat en ${r.segons || t`menys d'1`} s${tots ? `: ${r.blocs.join(', ')}` : ''}.`
      + (r.repetides ? t` No hi cabia tot respectant les «Hores al dia»: mira els problemes a «Retoca».` : ''));
  } catch (error) {
    problema = error.message;
  }
  generant = false;
  if (horari !== obert) return;
  await llegeixGenera().catch(error => avisa(error.message, true));
  $('error-genera').textContent = problema;
  // Si el motiu ja sortia com a avís, ara només es deixa com a error.
  const linies = problema.split('\n');
  for (const avis of [...$('avisos-genera').children]) if (linies.includes(avis.textContent)) avis.remove();
}
// Tornar a generar esborra els retocs fets a mà: abans es demana.
function demanaGenerar(tots) {
  const retocats = generacio.retocats.filter(b => tots || b === $('bloc').value);
  if (!retocats.length) return generaHorari(tots);
  dialeg({
    titol: t`Es perdran els retocs`,
    text: t`Has retocat a mà l'horari de ${retocats.join(', ')}. Si el tornes a generar, els canvis es perden.
      Abans es desa una còpia de seguretat.`,
    boto: t`Torna a generar`,
    perill: true,
    fes: async () => { generaHorari(tots); return t`Generant…`; },
  });
}
$('genera').onclick = () => demanaGenerar(false);
$('genera-tot').onclick = () => demanaGenerar(true);

$('codi-horari').onchange = () => pintaGraella().catch(error => avisa(error.message, true));

const baixaGraella = codi => baixaFitxer(adreca('/exporta-horari', {bloc: $('bloc').value, vista: vistaHorari, codi}));
$('baixa-graella').onclick = () => baixaGraella($('codi-horari').value);
$('baixa-graelles').onclick = () => baixaGraella('');
