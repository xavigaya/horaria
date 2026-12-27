// El pas 2: assignacions, quadre d'hores i franges. Fa servir les funcions d'app.js.
const PESTANYES_FEINA = {
  assignacions: {titol: 'Assignacions', explicacio: 'Les assignacions dels grups del bloc triat.'},
  carrecs: {titol: 'Càrrecs', explicacio: 'Tutoria, coordinacions, biblioteca… El programa posa aquestes hores en hores lliures de l\'horari.'},
  grups: {titol: 'Hores per grup', explicacio: 'Els grups del bloc triat. Les files que van alhora compten una vegada.'},
  docents: {titol: 'Hores per docent', explicacio: 'Tot el professorat, sumant tots els blocs.'},
  franges: {titol: 'Franges horàries', explicacio: 'Són les mateixes per a tots els blocs, de dilluns a divendres.'},
};
// Columnes que es filtren triant d'una llista; a la resta s'hi escriu.
const PER_TRIAR_FEINA = {
  assignacions: ['Grup', 'Docent', 'Hores', 'Repartiment', 'Alhora', 'Aula', 'Trimestre'],
  grups: ['Desdoblament de', 'Torn', 'Horari', 'Comença a primera', 'Aula', 'Assignades', 'Previstes', 'Caben', 'Estat'],
  carrecs: ['Docent', 'Càrrec', 'Hores', 'Compta com'],
  docents: ['Departament', 'Previstes', 'Estat'],
  franges: ['Tipus'],
};
// Les matèries trimestrals només es fan en aquest bloc.
const BLOC_TRIMESTRES = 'ESO i Batxillerat';
const TRIMESTRES = {0: '', 1: '1r', 2: '2n', 3: '3r'};
// Les pestanyes on es pot importar: adreça, plantilla i com es diu el que s'importa.
const IMPORTACIONS = {
  assignacions: {cami: '/api/carrega/importa', plantilla: 'carrega', que: 'Assignacions'},
  carrecs: {cami: '/api/carrecs/importa', plantilla: 'carrecs', que: 'Càrrecs'},
  grups: {cami: '/api/grups-hores/importa', plantilla: 'hores-grups', que: 'Grups actualitzats'},
};
const TIPUS_CARREC = {lectiva: 'Lectiva', permanencia: 'Permanència', apart: 'A part'};
const TORNS = [['mati', 'Matí'], ['tarda', 'Tarda'], ['tot', 'Tot el dia']];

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
  if (assignades > disponibles) return marca('sobra', 'No hi caben');
  if (previstes === null) return el('span', {className: 'apagat', textContent: '—'});
  if (assignades < previstes) return marca('falta', `Falten ${previstes - assignades}`);
  if (assignades > previstes) return marca('sobra', `Sobren ${assignades - previstes}`);
  return marca('be', 'Quadra');
}

// Les hores de permanència que ja té plenes, i de què.
function permanencia(d) {
  const detall = [[d.reunions, 'reunions'], [d.guardies, 'guàrdies'], [d.altres, 'càrrecs']]
    .filter(([hores]) => hores).map(([hores, que]) => `${hores} ${que}`).join(', ');
  const passa = d.permanencia > d.maxim_permanencia;
  return el('span', {className: passa ? 'estat sobra' : '', title: detall},
    `${d.permanencia} de ${d.maxim_permanencia}`);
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
    const trimestres = $('bloc').value === BLOC_TRIMESTRES;  // l'última columna, només on n'hi ha
    return {
      columnes: ['Grup', 'Matèria', 'Docent', 'Hores', 'Repartiment', 'Alhora', 'Aula',
        ...trimestres ? ['Trimestre'] : []],
      files: assignacionsDelBloc().map(a => ({...a, nomGrup: nomDe('grups', a.grup),
        nomMateria: nomDe('materies', a.materia)}))
        .sort((x, y) => compara(x.nomGrup, y.nomGrup) || compara(x.nomMateria, y.nomMateria))
        .map(a => ({
          clau: a.id,
          cerca: [a.nomGrup, a.grup, a.nomMateria, a.materia, quins(a.profs), a.alhora, a.aula].join(' '),
          caselles: [a.nomGrup, a.nomMateria,
            quins(a.profs) || el('span', {className: 'apagat', textContent: 'Sense assignar'}),
            a.hores, a.repartiment, a.alhora, a.aula, ...trimestres ? [TRIMESTRES[a.trimestre]] : []],
          botons: [boto('Edita', () => editaAssignacio(a)), boto('Esborra', () => esborraAssignacio(a))],
        })),
      buit: 'Encara no hi ha cap assignació en aquest bloc. Importa un fitxer o fes servir «Afegeix».',
    };
  }
  if (pestanyaFeina === 'carrecs') {
    return {
      columnes: ['Docent', 'Càrrec', 'Hores', 'Compta com'],
      files: feina.carrecs.map(c => ({
        clau: c.id,
        cerca: `${qui(c.codi)} ${c.nom}`,
        caselles: [qui(c.codi), c.nom, c.hores, TIPUS_CARREC[c.tipus]],
        botons: [boto('Edita', () => formulariCarrec(c)), boto('Esborra', () => esborraCarrec(c))],
      })),
      buit: 'Encara no hi ha cap càrrec. Importa un fitxer o fes servir «Afegeix».',
    };
  }
  if (pestanyaFeina === 'grups') {
    return {
      columnes: ['Grup', 'Desdoblament de', 'Torn', 'Horari', 'Comença a primera', 'Aula', 'Assignades', 'Previstes', 'Caben', 'Estat'],
      files: feina.quadre.grups.filter(g => g.bloc === $('bloc').value)
        .sort((x, y) => compara(x.nom || x.codi, y.nom || y.codi)).map(g => ({
        clau: g.codi,
        cerca: `${g.codi} ${g.nom} ${g.origens.map(o => nomDe('grups', o)).join(' ')}`,
        caselles: [g.nom || g.codi, g.origens.map(o => nomDe('grups', o)).join(', '), Object.fromEntries(TORNS)[g.torn], `${g.inici}–${g.final}`, g.primera ? 'Sí' : 'No',
          g.aula, g.assignades, g.previstes ?? '', g.disponibles,
          estat(g.assignades, g.previstes, g.disponibles)],
        botons: [boto('Edita', () => editaGrup(g))],
      })),
      buit: 'Aquest bloc encara no té grups. Afegeix-los al pas «Dades».',
    };
  }
  if (pestanyaFeina === 'docents') {
    return {
      columnes: ['Docent', 'Nom', 'Departament', 'Classe', 'Càrrecs lectius', 'Previstes', 'Estat', 'Permanència'],
      files: feina.quadre.docents.map(d => ({
        clau: d.codi,
        cerca: `${d.codi} ${d.nom} ${d.departament || ''}`,
        caselles: [d.codi, d.nom, d.departament || '', d.assignades, d.lectius, d.previstes,
          estat(d.assignades + d.lectius, d.previstes), permanencia(d)],
        botons: [boto('Edita', () => editaDocent(d))],
      })),
      buit: 'Encara no hi ha professorat. Afegeix-lo al pas «Dades».',
    };
  }
  return {
    columnes: ['Número', 'Inici', 'Final', 'Tipus'],
    files: feina.franges.map(f => ({
      clau: f.num,
      cerca: `${f.num} ${f.inici} ${f.final} ${f.tipus}`,
      caselles: [f.num, f.inici, f.final, f.tipus === 'classe' ? 'Classe' : 'Esbarjo'],
      botons: [boto('Edita', () => formulariFranja(f)), boto('Esborra', () => esborraFranja(f))],
    })),
    buit: 'No hi ha cap franja. Fes servir «Afegeix».',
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
  if (!grups.length) return avisa('Primer afegeix els grups d\'aquest bloc al pas «Dades».', true);
  const bloc = $('bloc').value;
  // Primer les matèries del bloc triat, que són les més probables.
  const nomsMateries = etiquetes('materies');
  const materies = [...dades.materies].sort((x, y) => (y.bloc === bloc) - (x.bloc === bloc)
    || compara(nomsMateries.get(x.codi), nomsMateries.get(y.codi)));
  const codiDe = new Map(materies.map(m => [senseAccents(nomsMateries.get(m.codi)), m.codi]));
  const docents = dades.professorat.map(p => [p.codi, [p.nom, p.departament].filter(Boolean).join(' · ')]);
  const [docent = '', ...altres] = (a.profs || '').split(', ');
  const alhores = [...new Set(feina.assignacions.map(x => x.alhora).filter(Boolean))];
  dialeg({
    titol,
    camps: [
      {nom: 'grup', etiqueta: 'Grup', valor: a.grup, opcions: perNom('grups', grups.map(g => g.codi))},
      {nom: 'materia', etiqueta: 'Matèria', valor: nomsMateries.get(a.materia) ?? a.materia,
        ajuda: 'Escriu el nom i tria.', suggeriments: materies.map(m => [nomsMateries.get(m.codi), ''])},
      {nom: 'docent', etiqueta: 'Docent', valor: docent, suggeriments: docents,
        ajuda: 'Escriu el codi o el nom i tria. Buit si encara no se sap.'},
      {nom: 'codocents', etiqueta: 'Codocents (opcional)', valor: altres.join(', '),
        ajuda: 'Si n\'hi ha més d\'un, separa\'ls amb comes.'},
      {nom: 'hores', etiqueta: 'Hores setmanals', valor: a.hores},
      {nom: 'repartiment', etiqueta: 'Repartiment (opcional)', valor: a.repartiment,
        ajuda: 'Per exemple 2+1. Buit: totes d\'una hora.'},
      {nom: 'alhora', etiqueta: 'Alhora (opcional)', valor: a.alhora, suggeriments: alhores.map(e => [e, '']),
        ajuda: 'Les files amb la mateixa etiqueta van a la mateixa hora.'},
      ...bloc === BLOC_TRIMESTRES || a.trimestre ? [{nom: 'trimestre', etiqueta: 'Trimestre',
        valor: a.trimestre || '', opcions: [['', 'Tot el curs'], ['1', '1r'], ['2', '2n'], ['3', '3r']],
        ajuda: 'Per relleus entre trimestres (o entre grups), posa la mateixa etiqueta «Alhora» a totes les files.'}]
        : [],
      {nom: 'aula', etiqueta: 'Aula (opcional)', valor: a.aula, opcions: opcionsAula('La del grup'),
        ajuda: 'Les files «Alhora» que parteixen el grup no agafen la seva: tria-la aquí.'},
    ],
    fes: ({docent, codocents, materia, ...valors}) => canviaFeina('/api/carrega/desa',
      {...valors, materia: codiDe.get(senseAccents(materia.trim())) ?? materia, id: a.id, profs: [docent, codocents].filter(t => t.trim()).join(', ')},
      'S\'ha desat l\'assignació.'),
  });
}

const editaAssignacio = a => formulariAssignacio('Edita l\'assignació', a);

function esborraAssignacio(a) {
  dialeg({
    titol: 'Esborrar l\'assignació?',
    text: `${nomDe('materies', a.materia)} amb el grup ${nomDe('grups', a.grup)} (${quins(a.profs) || 'sense assignar'})`
      + `${a.trimestre ? `, ${TRIMESTRES[a.trimestre]} trimestre` : ''}.`,
    boto: 'Esborra',
    perill: true,
    fes: () => canviaFeina('/api/carrega/esborra', {id: a.id}, 'S\'ha esborrat l\'assignació.'),
  });
}

// --- Càrrecs ---------------------------------------------------------------------------------

function formulariCarrec(c = {}) {
  if (!dades.professorat.length) return avisa('Primer afegeix el professorat al pas «Dades».', true);
  const noms = [...new Set(['Tutoria', 'Cap de departament', 'Coordinació', 'Direcció', 'Atenció a l\'alumnat',
    'Biblioteca', 'Guàrdia TIC', ...feina.carrecs.map(x => x.nom)])];
  dialeg({
    titol: c.id ? 'Edita el càrrec' : 'Afegeix un càrrec',
    camps: [
      {nom: 'codi', etiqueta: 'Docent', valor: c.codi, ajuda: 'Escriu el codi o el nom i tria.',
        suggeriments: dades.professorat.map(p => [p.codi, [p.nom, p.departament].filter(Boolean).join(' · ')])},
      {nom: 'nom', etiqueta: 'Càrrec', valor: c.nom, suggeriments: noms.map(n => [n, ''])},
      {nom: 'hores', etiqueta: 'Hores setmanals', valor: c.hores},
      {nom: 'tipus', etiqueta: 'Compta com', valor: c.tipus, opcions: Object.entries(TIPUS_CARREC),
        ajuda: 'Lectiva: resta de les 18 de classe. Permanència: dins les 6. A part: no resta d\'enlloc.'},
    ],
    fes: valors => canviaFeina('/api/carrecs/desa', {...valors, id: c.id}, 'S\'ha desat el càrrec.'),
  });
}

function esborraCarrec(c) {
  dialeg({
    titol: 'Esborrar el càrrec?',
    text: `${c.nom} de ${qui(c.codi)}.`,
    boto: 'Esborra',
    perill: true,
    fes: () => canviaFeina('/api/carrecs/esborra', {id: c.id}, 'S\'ha esborrat el càrrec.'),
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
    titol: `Grup «${g.nom || g.codi}»`,
    camps: [
      {nom: 'torn', etiqueta: 'Torn', valor: g.torn, opcions: TORNS},
      {nom: 'primera', etiqueta: 'Comença cada dia a la primera hora', valor: g.primera ? '1' : '0',
        opcions: [['1', 'Sí'], ['0', 'No, pot començar més tard']]},
      {nom: 'desde', etiqueta: 'No fa classe abans de les', valor: g.desde,
        opcions: [['', 'La primera hora del torn'], ...classes.map(f => [f.num, f.inici])]},
      {nom: 'fins', etiqueta: 'No fa classe després de les', valor: g.fins,
        opcions: [['', 'L\'última hora del torn'], ...classes.map(f => [f.num, f.final])]},
      {nom: 'hores', etiqueta: 'Hores setmanals previstes (opcional)', valor: g.previstes},
      {nom: 'aula', etiqueta: 'Aula del grup (opcional)', valor: g.aula, opcions: opcionsAula('Cap'),
        ajuda: 'On fa les classes si no se\'n diu una altra.'},
      ...origens.map((nom, i) => ({nom, etiqueta: i ? 'i també de (opcional)' : 'Desdoblament de (opcional)',
        valor: g.origens[i], opcions: [['', 'Cap'], ...possibles],
        ajuda: i ? 'Si té alumnes de més d\'un grup.' : 'El grup sencer d\'on surten els alumnes. Mai tindran classe a la mateixa hora.'})),
    ],
    fes: valors => canviaFeina('/api/previsio', {...valors, tipus: 'grup', codi: g.codi,
      origens: origens.map(nom => valors[nom]).filter(Boolean).join(', ')}, 'S\'ha desat.'),
  });
}

function editaDocent(d) {
  dialeg({
    titol: `Docent ${qui(d.codi)}`,
    camps: [{nom: 'hores', etiqueta: 'Hores lectives previstes', valor: d.previstes,
      ajuda: 'Jornada completa: 18. Dos terços: 12. Mitja: 9. Les reduccions per càrrec no es resten aquí: '
        + 'posa-les a «Càrrecs».'}],
    fes: valors => canviaFeina('/api/previsio', {...valors, tipus: 'docent', codi: d.codi}, 'S\'ha desat.'),
  });
}

function formulariFranja(f) {
  dialeg({
    titol: f ? `Franja ${f.num}` : 'Afegeix una franja',
    camps: [
      {nom: 'num', etiqueta: 'Número (el d\'iEduca)', valor: f?.num, fix: !!f},
      {nom: 'inici', etiqueta: 'Inici', valor: f?.inici, ajuda: 'Per exemple 08:40.'},
      {nom: 'final', etiqueta: 'Final', valor: f?.final},
      {nom: 'tipus', etiqueta: 'Tipus', valor: f?.tipus, opcions: [['classe', 'Classe'], ['esbarjo', 'Esbarjo']]},
    ],
    fes: valors => canviaFeina('/api/franja/desa', valors, 'S\'ha desat la franja.', {mode: f ? 'edita' : 'nova'}),
  });
}

function esborraFranja(f) {
  dialeg({
    titol: `Esborrar la franja ${f.num}?`,
    text: `${f.inici}–${f.final}. Abans es desa una còpia de seguretat.`,
    boto: 'Esborra',
    perill: true,
    fes: () => canviaFeina('/api/franja/esborra', {num: f.num}, 'S\'ha esborrat la franja.'),
  });
}

$('cerca-feina').oninput = () => pintaFeina();
$('afegeix-feina').onclick = () => {
  if (pestanyaFeina === 'franges') return formulariFranja();
  if (pestanyaFeina === 'carrecs') return formulariCarrec();
  formulariAssignacio('Afegeix una assignació');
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
    const saltades = r.saltada ? ` Files sense grup: ${r.saltada}.` : '';
    const substituits = r.substituides === undefined ? '' : ` Substituïts: ${r.substituides}.`;
    avisa(`Importació feta. ${que}: ${r.importades}.${substituits}${saltades}`);
  } catch (error) {
    // La llista d'errors pot ser llarga: es mostra en una finestra que no desapareix sola.
    dialeg({titol: 'No s\'ha pogut importar', text: error.message, boto: 'D\'acord', fes: async () => ''});
  } finally {
    e.target.value = '';
    $('importa-feina').disabled = false;
  }
};
