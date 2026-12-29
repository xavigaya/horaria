// El pas 2: assignacions, quadre d'hores i franges. Fa servir les funcions d'app.js.
const PESTANYES_FEINA = {
  assignacions: {titol: t`Assignacions`, explicacio: t`Les assignacions dels grups del bloc triat.`},
  carrecs: {titol: t`Càrrecs`, explicacio: t`Tutoria, coordinacions, biblioteca… El programa posa aquestes hores en hores lliures de l'horari.`},
  grups: {titol: t`Hores per grup`, explicacio: t`Els grups del bloc triat. Les files que van alhora compten una vegada.`},
  docents: {titol: t`Hores per docent`, explicacio: t`Tot el professorat, sumant tots els blocs.`},
  franges: {titol: t`Franges horàries`, explicacio: t`Són les mateixes per a tots els blocs, de dilluns a divendres.`},
};
// Columnes que es filtren triant d'una llista; a la resta s'hi escriu.
const PER_TRIAR_FEINA = {
  assignacions: [t`Grup`, t`Docent`, t`Hores`, t`Repartiment`, t`Alhora`, t`Aula`, t`Trimestre`],
  grups: [t`Desdoblament de`, t`Torn`, t`Horari`, t`Comença a primera`, t`Aula`, t`Assignades`, t`Previstes`, t`Caben`, t`Estat`],
  carrecs: [t`Docent`, t`Càrrec`, t`Hores`, t`Compta com`],
  docents: [t`Departament`, t`Previstes`, t`Estat`],
  franges: [t`Tipus`],
};
const TRIMESTRES = {0: '', 1: t`1r`, 2: t`2n`, 3: t`3r`};
// Les pestanyes on es pot importar: adreça, plantilla i com es diu el que s'importa.
const IMPORTACIONS = {
  assignacions: {cami: '/api/carrega/importa', plantilla: 'carrega', que: t`Assignacions`},
  carrecs: {cami: '/api/carrecs/importa', plantilla: 'carrecs', que: t`Càrrecs`},
  grups: {cami: '/api/grups-hores/importa', plantilla: 'hores-grups', que: t`Grups actualitzats`},
};
const TIPUS_CARREC = {lectiva: t`Lectiva`, permanencia: t`Permanència`, apart: t`A part`};
const TORNS = [['mati', t`Matí`], ['tarda', t`Tarda`], ['tot', t`Tot el dia`]];

let feina;
let pestanyaFeina = 'assignacions';

async function llegeixFeina() {
  feina = await demana(adreca('/api/carrega'));
  pintaFeina();
}

// Desa o esborra, torna a llegir les dades i retorna el missatge per a la persona.
async function canviaFeina(cami, cos, missatge, parametres = {}) {
  await envia(cami, JSON.stringify(cos), parametres);
  await llegeixFeina();
  return missatge;
}

function estat(assignades, previstes, disponibles = Infinity) {
  const marca = (classe, textContent) => el('span', {className: `estat ${classe}`, textContent});
  if (assignades > disponibles) return marca('sobra', t`No hi caben`);
  if (previstes === null) return el('span', {className: 'apagat', textContent: '—'});
  if (assignades < previstes) return marca('falta', t`Falten ${previstes - assignades}`);
  if (assignades > previstes) return marca('sobra', t`Sobren ${assignades - previstes}`);
  return marca('be', t`Quadra`);
}

// Les hores de permanència que ja té plenes, i de què.
function permanencia(d) {
  const detall = [[d.reunions, t`reunions`], [d.guardies, t`guàrdies`], [d.altres, t`càrrecs`]]
    .filter(([hores]) => hores).map(([hores, que]) => `${hores} ${que}`).join(', ');
  const passa = d.permanencia > d.maxim_permanencia;
  return el('span', {className: passa ? 'estat sobra' : '', title: detall},
    t`${d.permanencia} de ${d.maxim_permanencia}`);
}

const delBlocTriat = () => dades.grups.filter(g => g.bloc === $('bloc').value);

function assignacionsDelBloc() {
  const grups = new Set(delBlocTriat().map(g => g.codi));
  return feina.assignacions.filter(a => grups.has(a.grup));
}

// La llista per triar una aula; `buit` explica què passa si no se'n tria cap.
const opcionsAula = buit => [['', buit], ...dades.aules.map(a => [a.codi, [a.codi, a.nom].filter(Boolean).join(' · ')])];

// El codi d'un docent amb el nom al costat, si el té.
function qui(codi) {
  const nom = dades.professorat.find(p => p.codi === codi)?.nom;
  return nom ? `${codi} (${nom})` : codi;
}
const quins = profs => (profs ? profs.split(', ').map(qui).join(', ') : '');

// Cada taula: columnes, files (amb el text per cercar) i botons de cada fila.
function taulaFeina() {
  const boto = botoIcona;
  if (pestanyaFeina === 'assignacions') {
    const trimestres = esEso($('bloc').value);  // l'última columna, només on n'hi ha
    return {
      columnes: [t`Grup`, t`Matèria`, t`Docent`, t`Hores`, t`Repartiment`, t`Alhora`, t`Aula`,
        ...trimestres ? [t`Trimestre`] : []],
      files: assignacionsDelBloc().map(a => ({...a, nomGrup: nomDe('grups', a.grup),
        nomMateria: nomDe('materies', a.materia)}))
        .sort((x, y) => compara(x.nomGrup, y.nomGrup) || compara(x.nomMateria, y.nomMateria))
        .map(a => ({
          clau: a.id,
          cerca: [a.nomGrup, a.grup, a.nomMateria, a.materia, quins(a.profs), a.alhora, a.aula].join(' '),
          caselles: [a.nomGrup, a.nomMateria,
            quins(a.profs) || el('span', {className: 'apagat', textContent: t`Sense assignar`}),
            a.hores, a.repartiment, a.alhora, a.aula, ...trimestres ? [TRIMESTRES[a.trimestre]] : []],
          botons: [boto('Edita', () => editaAssignacio(a)), boto('Esborra', () => esborraAssignacio(a))],
        })),
      buit: t`Encara no hi ha cap assignació en aquest bloc. Importa un fitxer o fes servir «Afegeix».`,
    };
  }
  if (pestanyaFeina === 'carrecs') {
    return {
      columnes: [t`Docent`, t`Càrrec`, t`Hores`, t`Compta com`],
      files: feina.carrecs.map(c => ({
        clau: c.id,
        cerca: `${qui(c.codi)} ${c.nom}`,
        caselles: [qui(c.codi), c.nom, c.hores, TIPUS_CARREC[c.tipus]],
        botons: [boto('Edita', () => formulariCarrec(c)), boto('Esborra', () => esborraCarrec(c))],
      })),
      buit: t`Encara no hi ha cap càrrec. Importa un fitxer o fes servir «Afegeix».`,
    };
  }
  if (pestanyaFeina === 'grups') {
    return {
      columnes: [t`Grup`, t`Desdoblament de`, t`Torn`, t`Horari`, t`Comença a primera`, t`Aula`, t`Assignades`, t`Previstes`, t`Caben`, t`Estat`],
      files: feina.quadre.grups.filter(g => g.bloc === $('bloc').value)
        .sort((x, y) => compara(x.nom || x.codi, y.nom || y.codi)).map(g => ({
        clau: g.codi,
        cerca: `${g.codi} ${g.nom} ${g.origens.map(o => nomDe('grups', o)).join(' ')}`,
        caselles: [g.nom || g.codi, g.origens.map(o => nomDe('grups', o)).join(', '), Object.fromEntries(TORNS)[g.torn], `${g.inici}–${g.final}`, g.primera ? t`Sí` : t`No`,
          g.aula, g.assignades, g.previstes ?? '', g.disponibles,
          estat(g.assignades, g.previstes, g.disponibles)],
        botons: [boto('Edita', () => editaGrup(g))],
      })),
      buit: t`Aquest bloc encara no té grups. Afegeix-los al pas «Dades».`,
    };
  }
  if (pestanyaFeina === 'docents') {
    return {
      columnes: [t`Docent`, t`Nom`, t`Departament`, t`Classe`, t`Càrrecs lectius`, t`Previstes`, t`Estat`, t`Permanència`],
      files: feina.quadre.docents.map(d => ({
        clau: d.codi,
        cerca: `${d.codi} ${d.nom} ${d.departament || ''}`,
        caselles: [d.codi, d.nom, d.departament || '', d.assignades, d.lectius, d.previstes,
          estat(d.assignades + d.lectius, d.previstes), permanencia(d)],
        botons: [boto('Edita', () => editaDocent(d))],
      })),
      buit: t`Encara no hi ha professorat. Afegeix-lo al pas «Dades».`,
    };
  }
  return {
    columnes: [t`Número`, t`Inici`, t`Final`, t`Tipus`],
    files: feina.franges.map(f => ({
      clau: f.num,
      cerca: `${f.num} ${f.inici} ${f.final} ${f.tipus}`,
      caselles: [f.num, f.inici, f.final, f.tipus === 'classe' ? t`Classe` : t`Esbarjo`],
      botons: [boto('Edita', () => formulariFranja(f)), boto('Esborra', () => esborraFranja(f))],
    })),
    buit: t`No hi ha cap franja. Fes servir «Afegeix».`,
  };
}

function pintaFeina() {
  if (!feina) return;
  const comptes = {
    assignacions: assignacionsDelBloc().length,
    grups: delBlocTriat().length,
    carrecs: feina.carrecs.length,
    docents: feina.quadre.docents.length,
    franges: feina.franges.length,
  };
  $('pestanyes-feina').replaceChildren(...Object.entries(PESTANYES_FEINA).map(([clau, p]) => el('button', {
    className: clau === pestanyaFeina ? 'activa' : '',
    onclick: () => { pestanyaFeina = clau; $('cerca-feina').value = ''; pintaFeina(); },
  }, p.titol, el('span', {className: 'compte', textContent: comptes[clau]}))));

  $('explicacio-feina').textContent = PESTANYES_FEINA[pestanyaFeina].explicacio;
  $('afegeix-feina').hidden = !['assignacions', 'carrecs', 'franges'].includes(pestanyaFeina);
  const importacio = IMPORTACIONS[pestanyaFeina];
  $('importa-feina').hidden = $('plantilla-feina').hidden = !importacio;
  if (importacio) $('plantilla-feina').href = `/plantilla?taula=${importacio.plantilla}`;
  $('avisos-feina').replaceChildren(...feina.quadre.avisos.map(textContent => el('li', {textContent})));

  const taula = taulaFeina();
  const llista = {grups: 'hores-grups', docents: 'hores-docents'}[pestanyaFeina] || pestanyaFeina;
  pintaTaula(`feina-${pestanyaFeina}`, {
    capcalera: $('capcalera-feina'), cos: $('files-feina'), buit: $('buit-feina'),
    recompte: $('recompte-feina'), cercador: $('cerca-feina'),
    baixa: {boto: $('descarrega-feina'), llista},
    columnes: taula.columnes.map(titol => ({titol, tria: PER_TRIAR_FEINA[pestanyaFeina].includes(titol)})),
    files: taula.files,
    senseFiles: taula.buit,
  });
}

// --- Assignacions ---------------------------------------------------------------------------

function formulariAssignacio(titol, a = {}) {
  const grups = delBlocTriat();
  if (!grups.length) return avisa(t`Primer afegeix els grups d'aquest bloc al pas «Dades».`, true);
  const bloc = $('bloc').value;
  // Primer les matèries del bloc triat, que són les més probables.
  const nomsMateries = etiquetes('materies');
  const materies = [...dades.materies].sort((x, y) => (y.bloc === bloc) - (x.bloc === bloc)
    || compara(nomsMateries.get(x.codi), nomsMateries.get(y.codi)));
  // El que s'ha escrit → el codi. Sense mirar accents ni majúscules, només si no hi ha dubte de quina és.
  const codiDe = text => {
    const iguals = materies.filter(m => nomsMateries.get(m.codi) === text);
    const semblants = materies.filter(m => senseAccents(nomsMateries.get(m.codi)) === senseAccents(text));
    const [trobada, altra] = iguals.length ? iguals : semblants;
    return trobada && !altra ? trobada.codi : text;
  };
  const docents = dades.professorat.map(p => [p.codi, [p.nom, p.departament].filter(Boolean).join(' · ')]);
  const [docent = '', ...altres] = (a.profs || '').split(', ');
  const alhores = [...new Set(feina.assignacions.map(x => x.alhora).filter(Boolean))];
  dialeg({
    titol,
    camps: [
      {nom: 'grup', etiqueta: t`Grup`, valor: a.grup, opcions: perNom('grups', grups.map(g => g.codi))},
      {nom: 'materia', etiqueta: t`Matèria`, valor: nomsMateries.get(a.materia) ?? a.materia,
        ajuda: t`Escriu el nom i tria.`, suggeriments: materies.map(m => [nomsMateries.get(m.codi), ''])},
      {nom: 'docent', etiqueta: t`Docent`, valor: docent, suggeriments: docents,
        ajuda: t`Escriu el codi o el nom i tria. Buit si encara no se sap.`},
      {nom: 'codocents', etiqueta: t`Codocents (opcional)`, valor: altres.join(', '),
        ajuda: t`Si n'hi ha més d'un, separa'ls amb comes.`},
      {nom: 'hores', etiqueta: t`Hores setmanals`, valor: a.hores},
      {nom: 'repartiment', etiqueta: t`Repartiment (opcional)`, valor: a.repartiment,
        ajuda: t`Per exemple 2+1. Buit: totes d'una hora.`},
      {nom: 'alhora', etiqueta: t`Alhora (opcional)`, valor: a.alhora, suggeriments: alhores.map(e => [e, '']),
        ajuda: t`Les files amb la mateixa etiqueta van a la mateixa hora.`},
      ...esEso(bloc) || a.trimestre ? [{nom: 'trimestre', etiqueta: t`Trimestre`,
        valor: a.trimestre || '', opcions: [['', t`Tot el curs`], ['1', t`1r`], ['2', t`2n`], ['3', t`3r`]],
        ajuda: t`Per relleus entre trimestres (o entre grups), posa la mateixa etiqueta «Alhora» a totes les files.`}]
        : [],
      {nom: 'aula', etiqueta: t`Aula (opcional)`, valor: a.aula, opcions: opcionsAula(t`La del grup`),
        ajuda: t`Les files «Alhora» que parteixen el grup no agafen la seva: tria-la aquí.`},
    ],
    fes: ({docent, codocents, materia, ...valors}) => canviaFeina('/api/carrega/desa',
      {...valors, materia: codiDe(materia.trim()), id: a.id, profs: [docent, codocents].filter(t => t.trim()).join(', ')},
      t`S'ha desat l'assignació.`),
  });
}

const editaAssignacio = a => formulariAssignacio(t`Edita l'assignació`, a);

function esborraAssignacio(a) {
  dialeg({
    titol: t`Esborrar l'assignació?`,
    text: t`${nomDe('materies', a.materia)} amb el grup ${nomDe('grups', a.grup)} (${quins(a.profs) || t`sense assignar`})${
      a.trimestre ? t`, ${TRIMESTRES[a.trimestre]} trimestre` : ''}.`,
    boto: t`Esborra`,
    perill: true,
    fes: () => canviaFeina('/api/carrega/esborra', {id: a.id}, t`S'ha esborrat l'assignació.`),
  });
}

// --- Càrrecs ---------------------------------------------------------------------------------

function formulariCarrec(c = {}) {
  if (!dades.professorat.length) return avisa(t`Primer afegeix el professorat al pas «Dades».`, true);
  const noms = [...new Set([t`Tutoria`, t`Cap de departament`, t`Coordinació`, t`Direcció`, t`Atenció a l'alumnat`,
    t`Biblioteca`, t`Guàrdia TIC`, ...feina.carrecs.map(x => x.nom)])];
  dialeg({
    titol: c.id ? t`Edita el càrrec` : t`Afegeix un càrrec`,
    camps: [
      {nom: 'codi', etiqueta: t`Docent`, valor: c.codi, ajuda: t`Escriu el codi o el nom i tria.`,
        suggeriments: dades.professorat.map(p => [p.codi, [p.nom, p.departament].filter(Boolean).join(' · ')])},
      {nom: 'nom', etiqueta: t`Càrrec`, valor: c.nom, suggeriments: noms.map(n => [n, ''])},
      {nom: 'hores', etiqueta: t`Hores setmanals`, valor: c.hores},
      {nom: 'tipus', etiqueta: t`Compta com`, valor: c.tipus, opcions: Object.entries(TIPUS_CARREC),
        ajuda: t`Lectiva: resta de les 18 de classe. Permanència: dins les 6. A part: no resta d'enlloc.`},
    ],
    fes: valors => canviaFeina('/api/carrecs/desa', {...valors, id: c.id}, t`S'ha desat el càrrec.`),
  });
}

function esborraCarrec(c) {
  dialeg({
    titol: t`Esborrar el càrrec?`,
    text: `${c.nom} · ${qui(c.codi)}`,
    boto: t`Esborra`,
    perill: true,
    fes: () => canviaFeina('/api/carrecs/esborra', {id: c.id}, t`S'ha esborrat el càrrec.`),
  });
}

// --- Previsions i franges -------------------------------------------------------------------

function editaGrup(g) {
  // D'on surten els alumnes: dues llistes per triar, o més si ja en té més.
  const origens = Array.from({length: Math.max(2, g.origens.length)}, (_, i) => `origen${i}`);
  const possibles = perNom('grups', delBlocTriat().map(x => x.codi)
    .filter(c => c !== g.codi && !feina.quadre.grups.find(x => x.codi === c)?.origens.length));
  const classes = feina.franges.filter(f => f.tipus === 'classe');
  dialeg({
    titol: t`Grup «${g.nom || g.codi}»`,
    camps: [
      {nom: 'torn', etiqueta: t`Torn`, valor: g.torn, opcions: TORNS},
      {nom: 'primera', etiqueta: t`Comença cada dia a la primera hora`, valor: g.primera ? '1' : '0',
        opcions: [['1', t`Sí`], ['0', t`No, pot començar més tard`]]},
      {nom: 'desde', etiqueta: t`No fa classe abans de les`, valor: g.desde,
        opcions: [['', t`La primera hora del torn`], ...classes.map(f => [f.num, f.inici])]},
      {nom: 'fins', etiqueta: t`No fa classe després de les`, valor: g.fins,
        opcions: [['', t`L'última hora del torn`], ...classes.map(f => [f.num, f.final])]},
      {nom: 'hores', etiqueta: t`Hores setmanals previstes (opcional)`, valor: g.previstes},
      {nom: 'aula', etiqueta: t`Aula del grup (opcional)`, valor: g.aula, opcions: opcionsAula(t`Cap`),
        ajuda: t`On fa les classes si no se'n diu una altra.`},
      ...origens.map((nom, i) => ({nom, etiqueta: i ? t`i també de (opcional)` : t`Desdoblament de (opcional)`,
        valor: g.origens[i], opcions: [['', t`Cap`], ...possibles],
        ajuda: i ? t`Si té alumnes de més d'un grup.` : t`El grup sencer d'on surten els alumnes. Mai tindran classe a la mateixa hora.`})),
    ],
    fes: valors => canviaFeina('/api/previsio', {...valors, tipus: 'grup', codi: g.codi,
      origens: origens.map(nom => valors[nom]).filter(Boolean).join(', ')}, t`S'ha desat.`),
  });
}

function editaDocent(d) {
  dialeg({
    titol: t`Docent ${qui(d.codi)}`,
    camps: [{nom: 'hores', etiqueta: t`Hores lectives previstes`, valor: d.previstes,
      ajuda: t`Jornada completa: 18. Dos terços: 12. Mitja: 9. Les reduccions per càrrec no es resten aquí:
        posa-les a «Càrrecs».`}],
    fes: valors => canviaFeina('/api/previsio', {...valors, tipus: 'docent', codi: d.codi}, t`S'ha desat.`),
  });
}

function formulariFranja(f) {
  dialeg({
    titol: f ? t`Franja ${f.num}` : t`Afegeix una franja`,
    camps: [
      {nom: 'num', etiqueta: t`Número (el d'iEduca)`, valor: f?.num, fix: !!f},
      {nom: 'inici', etiqueta: t`Inici`, valor: f?.inici, ajuda: t`Per exemple 08:40.`},
      {nom: 'final', etiqueta: t`Final`, valor: f?.final},
      {nom: 'tipus', etiqueta: t`Tipus`, valor: f?.tipus, opcions: [['classe', t`Classe`], ['esbarjo', t`Esbarjo`]]},
    ],
    fes: valors => canviaFeina('/api/franja/desa', valors, t`S'ha desat la franja.`, {mode: f ? 'edita' : 'nova'}),
  });
}

function esborraFranja(f) {
  const usos = feina.usos_franja[f.num];
  const avis = usos ? t`Atenció, s'hi fa servir:` + `\n${usos.map(u => `· ${u}`).join('\n')}\n`
    + t`Deixarà de comptar, però no s'esborra: torna si crees una altra franja amb el número ${f.num}.` + '\n\n' : '';
  dialeg({
    titol: t`Esborrar la franja ${f.num}?`,
    text: avis + t`${f.inici}–${f.final}. Abans es desa una còpia de seguretat.`,
    boto: t`Esborra`,
    perill: true,
    fes: () => canviaFeina('/api/franja/esborra', {num: f.num}, t`S'ha esborrat la franja.`),
  });
}

$('cerca-feina').oninput = () => pintaFeina();
$('afegeix-feina').onclick = () => {
  if (pestanyaFeina === 'franges') return formulariFranja();
  if (pestanyaFeina === 'carrecs') return formulariCarrec();
  formulariAssignacio(t`Afegeix una assignació`);
};
$('importa-feina').onclick = () => $('fitxer-feina').click();

$('fitxer-feina').onchange = async e => {
  const fitxer = e.target.files[0];
  if (!fitxer) return;
  $('importa-feina').disabled = true;
  try {
    const {cami, que} = IMPORTACIONS[pestanyaFeina];
    const r = await envia(cami, fitxer);
    await llegeixFeina();
    const saltades = r.saltada ? t` Files sense grup: ${r.saltada}.` : '';
    const substituits = r.substituides === undefined ? '' : t` Substituïts: ${r.substituides}.`;
    avisa(t`Importació feta. ${que}: ${r.importades}.${substituits}${saltades}`);
  } catch (error) {
    // La llista d'errors pot ser llarga: es mostra en una finestra que no desapareix sola.
    dialeg({titol: t`No s'ha pogut importar`, text: error.message, boto: t`D'acord`, fes: async () => ''});
  } finally {
    e.target.value = '';
    $('importa-feina').disabled = false;
  }
};
