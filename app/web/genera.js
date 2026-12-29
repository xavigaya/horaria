// El pas 4: generar l'horari d'un bloc i veure'l per grup, docent i aula. Fa servir les funcions d'app.js.
const VISTES_HORARI = {grup: t`Per grup`, docent: t`Per docent`, aula: t`Per aula`, guardia: t`Guàrdies`};
const DIES_SETMANA = [t`Dilluns`, t`Dimarts`, t`Dimecres`, t`Dijous`, t`Divendres`];

let generacio;  // l'estat del bloc triat
let vistaHorari = 'grup';
const generants = new Set();  // els horaris que s'estan generant ara
let opcionsDe = '';  // de quin horari i bloc són les caselles marcades
let peticio = 0;  // per descartar respostes d'una tria anterior

async function llegeixGenera() {
  const aquesta = ++peticio;
  const bloc = $('bloc').value;
  aparcaPropostes();
  const resposta = await demana(adreca('/api/genera', {bloc}));
  if (aquesta !== peticio) return;
  generacio = resposta;
  $('error-genera').textContent = '';
  const {generat, disponible} = generacio;
  const generant = generants.has(horari);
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
      + (generacio.fixades ? t` Hores de classe fixades: ${generacio.fixades}.` : '')
      + (generacio.incompleixen ? t` Peticions de desiderates sense complir: ${generacio.incompleixen} (mira «Desiderates»).` : '')
    : t`Aquest bloc encara no té horari.`;
  if (generant) $('estat-genera').textContent = t`Generant…`;
  $('atura').hidden = $('temps-genera').hidden = !generant;
  pintaComprovacio();
  pintaCanvis();
  llegeixPropostes(aquesta).catch(error => avisa(error.message, true));
  $('avisos-genera').replaceChildren(...generacio.avisos.map(textContent => el('li', {textContent})));
  $('resultat').hidden = !generat;
  if (generat) await pintaGraella();
  if (!generant) await reprenSeguiment(horari, bloc);
}

// El que convé mirar abans de generar, amb un enllaç cap a la pestanya on s'arregla.
function pintaComprovacio() {
  const punts = generacio.comprovacio;
  $('comprovacio').classList.toggle('pendent', punts.length > 0);
  $('comprovacio-titol').textContent = punts.length ? t`Comprovació abans de generar: per mirar, ${punts.length}`
    : t`Comprovació abans de generar: tot quadra`;
  $('comprovacio-llista').replaceChildren(...punts.map(p => el('li', {},
    el('button', {textContent: `${p.titol} (${p.detalls.length})`, onclick: () => {
      pestanyaFeina = p.pestanya;
      mostra('carrega');
    }}), el('div', {textContent: p.detalls.slice(0, 12).join('; ')
      + (p.detalls.length > 12 ? t`… i ${p.detalls.length - 12} més` : '')}))));
}

// Els horaris per triar, amb el millor de cada columna destacat. El primer pot ser el que ja hi havia.
const COLUMNES_PROPOSTA = ['incompleixen', 'buides', 'guardies', 'problemes'];
let propostesDe = '';
// Mentre se'n llegeixen d'altres o es genera, de les que es veuen no se'n pot posar cap: poden ser d'un altre bloc.
function aparcaPropostes() {
  const de = `${horari} ${$('bloc').value}`;
  if (de !== propostesDe) $('propostes').hidden = true;
  propostesDe = de;
  for (const boto of $('files-propostes').querySelectorAll('button')) boto.disabled = true;
}
async function llegeixPropostes(aquesta) {  // a part: calcular com queda cada una pot trigar una mica
  const propostes = await demana(adreca('/api/propostes', {bloc: $('bloc').value}));
  if (aquesta === peticio) pintaPropostes(propostes);
}
function pintaPropostes(propostes) {
  $('propostes').hidden = !propostes;
  if (!propostes) return;
  const {files, blocs, valides, clau} = propostes;
  $('propostes-titol').textContent = t`Propostes d'horari (${files.length})`;
  $('propostes-nota').textContent = valides
    ? t`De: ${blocs.join(', ')}. A tot arreu, com menys, millor. Posa'n una i mira-la; després en pots posar una altra.`
    : t`Les dades han canviat des que es van fer les propostes. Torna-les a generar.`;
  // Un horari al qual falten blocs o classes té menys de tot, però no és millor: no es compara.
  const compara = f => !f.falten.length && !f.antiga;
  const senceres = files.filter(compara);
  const millor = Object.fromEntries(COLUMNES_PROPOSTA.map(c => [c, Math.min(...senceres.map(f => f[c]))]));
  const generant = generants.has(horari);
  $('files-propostes').replaceChildren(...files.map((f, i) => el('tr', {className: f.en_us ? 'en-us' : ''},
    el('td', {textContent: f.abans ? t`La que hi havia (${f.quan})` : t`Proposta ${i + (files[0].abans ? 0 : 1)}`},
      f.falten.length ? el('div', {className: 'nota', textContent: t`No es pot comparar: hi falta ${f.falten.join(', ')}`})
        : f.antiga ? el('div', {className: 'nota', textContent: t`No es pot comparar: es va fer amb unes altres dades`}) : ''),
    ...COLUMNES_PROPOSTA.map(c => el('td', {className: compara(f) && f[c] === millor[c] ? 'millor' : '', textContent: f[c]})),
    el('td', {}, f.en_us ? el('span', {className: 'estat be', textContent: t`És l'horari d'ara`})
      : el('button', {textContent: t`Posa aquesta`, disabled: !valides || generant, onclick: () => demanaPosar(f, clau)})))));
}

function demanaPosar({id, es_perd}, clau) {
  const {sense, retocats} = es_perd;
  if (!sense.length && !retocats.length) return posaProposta(id, clau).then(text => avisa(text), error => avisa(error.message, true));
  dialeg({
    titol: t`Posar aquesta proposta?`,
    text: [retocats.length ? t`Has retocat a mà l'horari de ${retocats.join(', ')}, i els retocs no són a cap proposta. Es desa una còpia de seguretat.` : '',
      sense.length ? t` Aquests blocs es quedaran sense horari, perquè abans no en tenien: ${sense.join(', ')}.`.trim() : ''].filter(Boolean).join(' '),
    boto: t`Posa aquesta`,
    perill: true,
    fes: () => posaProposta(id, clau),
  });
}
async function posaProposta(id, clau) {
  for (const boto of $('files-propostes').querySelectorAll('button')) boto.disabled = true;
  try {
    const {anterior} = await envia('/api/proposta', JSON.stringify({id, clau}));
    opcionsDe = '';
    if (!anterior) return t`Proposta posada.`;
    return t`Proposta posada. L'horari que hi havia no es perd: hi pots tornar des de «Canvis respecte de l'horari anterior».`;
  } finally {
    await llegeixGenera().catch(error => avisa(error.message, true));
  }
}

// Què ha canviat des de l'horari d'abans de l'última generació.
function pintaCanvis() {
  const {canvis} = generacio;
  $('canvis').hidden = !canvis;
  if (!canvis) return;
  const {files, quan, grups, docents} = canvis;
  $('canvis-titol').textContent = files.length ? t`Canvis respecte de l'horari anterior (${files.length})`
    : t`Cap canvi respecte de l'horari anterior`;
  $('canvis-nota').textContent = t`Es compara amb l'horari generat el ${quan}.`
    + (files.length ? t` Afecta ${grups} grups i ${docents} docents.` : '') + t` Les guàrdies i els càrrecs no hi surten.`;
  $('cerca-canvis').hidden = !files.length;
  $('canvis').querySelector('.desplaca').hidden = !files.length;
  const cerca = senseAccents($('cerca-canvis').value.trim());
  $('files-canvis').replaceChildren(...files.map(f => [f.grup, f.materia, f.docents, f.abans.join('\n') || '—', f.ara.join('\n') || '—'])
    .filter(caselles => senseAccents(caselles.join(' ')).includes(cerca))
    .map(caselles => el('tr', {}, ...caselles.map(textContent => el('td', {textContent})))));
}
$('cerca-canvis').oninput = pintaCanvis;
$('torna-anterior').onclick = () => {
  const {quan, blocs, sense, clau} = generacio.canvis;
  dialeg({
    titol: t`Tornar a l'horari anterior?`,
    text: t`Torna l'horari generat el ${quan}, de: ${blocs.join(', ')}. L'horari d'ara passa a ser l'anterior:
      si canvies d'idea, hi pots tornar igual.`
      + (sense.length ? t` Aquests blocs es quedaran sense horari, perquè abans no en tenien: ${sense.join(', ')}.` : ''),
    boto: t`Torna a l'horari anterior`,
    fes: async () => {
      await envia('/api/anterior', JSON.stringify({clau}));
      opcionsDe = '';  // la casella de les hores lliures ha de ser la d'aquell horari
      await llegeixGenera();
      return t`Tornes a tenir l'horari anterior.`;
    },
  });
};

const temps = s => (s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${s % 60} s`);

// Mentre un horari es genera, diu cada segon què fa i quant fa que hi és. Si es canvia d'horari, no hi pinta res.
async function segueix(ident, represa = false) {
  while (generants.has(ident)) {
    const r = await demana(`/api/generant?h=${encodeURIComponent(ident)}`).catch(() => null);
    if (r && !r.generant && represa) return;  // si s'ha engegat des d'aquí, la resposta ja dirà quan acaba
    if (r?.generant && horari === ident && generants.has(ident)) {
      if (r.fase && $('estat-genera').textContent !== `${r.fase}…`) $('estat-genera').textContent = `${r.fase}…`;
      $('temps-genera').textContent = temps(r.segons);
    }
    await new Promise(fet => setTimeout(fet, 1000));
  }
}

// Si la pàgina s'ha tornat a carregar mentre es generava, es reprèn on era.
async function reprenSeguiment(ident, bloc) {
  const {generant} = await demana(`/api/generant?h=${encodeURIComponent(ident)}`);
  if (!generant || generants.has(ident)) return;
  generants.add(ident);
  $('atura').disabled = false;
  segueix(ident, true).finally(() => {
    generants.delete(ident);
    if (horari === ident) llegeixGenera().catch(error => avisa(error.message, true));
  });
  if (horari === ident && $('bloc').value === bloc) await llegeixGenera();
}

$('atura').onclick = async () => {
  $('atura').disabled = true;
  try {
    const {aturada} = await envia('/api/genera/atura', '{}');
    if (!aturada) avisa(t`Ja no s'ha pogut aturar: la generació ja havia acabat.`);
  } catch (error) {
    $('atura').disabled = false;  // no s'ha pogut demanar: s'ha de poder tornar a provar
    avisa(error.message, true);
  }
};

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

async function generaHorari({tots, bloc, quantes, sense_forats, confirmats = []}) {
  const obert = horari;
  generants.add(obert);
  aparcaPropostes();
  $('genera').disabled = $('genera-tot').disabled = true;
  $('genera').textContent = t`Generant…`;
  $('error-genera').textContent = $('temps-genera').textContent = '';
  $('atura').hidden = $('atura').disabled = $('temps-genera').hidden = false;
  $('estat-genera').textContent = t`Col·locant les classes. Pot trigar uns minuts, sobretot amb desiderates.`;
  let problema = '';
  try {
    const resposta = envia('/api/genera', JSON.stringify({bloc, tots, sense_forats, quantes, confirmats}));
    segueix(obert);
    const r = await resposta;
    const fet = r.propostes ? t`Propostes fetes en ${r.segons || t`menys d'1`} s: ${r.propostes}. L'horari no canvia fins que en posis una.`
      : t`Horari generat en ${r.segons || t`menys d'1`} s${tots ? `: ${r.blocs.join(', ')}` : ''}.`;
    if (r.propostes) $('propostes').open = true;
    avisa(fet
      + (r.soltes.length ? t` Ja no són a la càrrega i s'han deixat anar: ${r.soltes.join('; ')}.` : '')
      + (r.repetides ? t` No hi cabia tot respectant les «Hores al dia»: mira els problemes a «Retoca».` : ''));
  } catch (error) {
    problema = error.message;
  }
  generants.delete(obert);
  if (horari !== obert) return;
  await llegeixGenera().catch(error => avisa(error.message, true));
  $('error-genera').textContent = problema;
  // Si el motiu ja sortia com a avís, ara només es deixa com a error.
  const linies = problema.split('\n');
  for (const avis of [...$('avisos-genera').children]) if (linies.includes(avis.textContent)) avis.remove();
}
// Tornar a generar esborra els retocs fets a mà: abans es demana.
async function demanaGenerar(tots) {
  const bloc = $('bloc').value;  // es genera el que hi havia triat en clicar, encara que canviï mentre es comprova
  const quantes = Number($('quantes-propostes').value);
  const triat = {tots, bloc, quantes, sense_forats: $('sense-forats').checked};
  const retocats = generacio.retocats.filter(b => tots || b === bloc);
  // Amb més d'una proposta no se substitueix l'horari, però sí les propostes que hi havia.
  if (quantes !== 1) {
    const obert = horari;
    const {blocs: retocsDesats, claus} = await demana(adreca('/api/propostes/retocats', tots ? {} : {bloc}));
    if (horari !== obert || generants.has(obert)) return;  // mentrestant s'ha canviat d'horari o s'ha clicat dos cops
    if (!retocsDesats.length) return generaHorari(triat);
    return dialeg({
      titol: t`Es perdran els retocs`,
      text: t`Una de les propostes que hi ha guarda els retocs fets a mà a l'horari de ${retocsDesats.join(', ')}. Si en generes de noves, es perden. Abans es desa una còpia de seguretat.`,
      boto: t`Torna a generar`,
      perill: true,
      fes: async () => { generaHorari({...triat, confirmats: claus}); return t`Generant…`; },
    });
  }
  if (!retocats.length) return generaHorari(triat);
  dialeg({
    titol: t`Es perdran els retocs`,
    text: t`Has retocat a mà l'horari de ${retocats.join(', ')}. Si el tornes a generar, els canvis es perden.
      Les classes fixades es queden on són. Abans es desa una còpia de seguretat.`,
    boto: t`Torna a generar`,
    perill: true,
    fes: async () => { generaHorari(triat); return t`Generant…`; },
  });
}
$('genera').onclick = () => demanaGenerar(false).catch(error => avisa(error.message, true));
$('genera-tot').onclick = () => demanaGenerar(true).catch(error => avisa(error.message, true));

$('codi-horari').onchange = () => pintaGraella().catch(error => avisa(error.message, true));

const baixaGraella = codi => baixaFitxer(adreca('/exporta-horari', {bloc: $('bloc').value, vista: vistaHorari, codi}));
$('baixa-graella').onclick = () => baixaGraella($('codi-horari').value);
$('baixa-graelles').onclick = () => baixaGraella('');
