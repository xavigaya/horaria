// La tria de l'institut i el curs. Fa servir les funcions d'app.js i carrega.js.
let horaris = [];

const nomHorari = h => h.institut ? `${h.institut} · ${h.curs}` : 'Horari sense nom';

// El curs que normalment es prepara: a partir del setembre, el següent al que ha començat.
function cursProper(avui = new Date()) {
  const any = avui.getFullYear() + (avui.getMonth() >= 8 ? 1 : 0);
  return `${any}-${any + 1}`;
}

async function demanaHoraris() {
  horaris = await demana('/api/horaris');
  const actual = horaris.find(h => h.id === horari && h.institut);
  if (!actual) horari = '';
  $('horari-institut').textContent = actual ? actual.institut : 'Cap horari obert';
  $('horari-curs').textContent = actual ? `Curs ${actual.curs}` : '';
  // Sense institut i curs no es pot fer res més.
  for (const boto of document.querySelectorAll('.pas[data-vista]:not([data-vista=registre])')) boto.disabled = !actual;
  $('descarrega-tot').hidden = !actual;
  if (actual) $('descarrega-tot').href = adreca('/exporta', {llista: 'tot'});
}

async function obreHorari(id) {
  horari = id;
  sessionStorage.setItem('horari', id);
  dades = feina = undefined;
  oblidaVistes();
  pestanya = 'professorat';
  pestanyaFeina = 'assignacions';
  $('cerca').value = $('cerca-feina').value = '';
  $('bloc').replaceChildren();
  await demanaHoraris();
  await mostra('dades');
}

async function pintaHoraris() {
  await demanaHoraris();
  $('horaris').replaceChildren(...horaris.map(h => el('tr', {},
    el('td', {}, h.institut || el('span', {className: 'apagat', textContent: 'Sense nom'})),
    el('td', {textContent: h.curs}),
    el('td', {textContent: `Docents: ${h.docents} · Grups: ${h.grups} · Assignacions: ${h.assignacions}`}),
    el('td', {},
      ambIcona('edita', el('button', {textContent: h.institut ? 'Canvia el nom' : 'Posa-hi nom', className: 'discret',
        onclick: () => anomena(h)})),
      h.institut ? ambIcona('obre', el('button', {textContent: h.id === horari ? 'Obert' : 'Obre',
        onclick: () => obreHorari(h.id)})) : '',
    ),
  )));
  $('sense-horaris').hidden = horaris.length > 0;

  const formulari = $('nou-horari');
  $('llista-instituts').replaceChildren(
    ...[...new Set(horaris.map(h => h.institut).filter(Boolean))].map(n => opcio([n, ''])));
  if (!formulari.elements.institut.value) formulari.elements.institut.value = horaris[0]?.institut || '';
  if (!formulari.elements.curs.value) formulari.elements.curs.value = cursProper();
  $('origen').replaceChildren(...[
    ['', 'De zero'],
    ...horaris.map(h => [h.id, `Una còpia de: ${nomHorari(h)}`]),
    ['fitxer', 'Un fitxer descarregat d\'Horaria'],
  ].map(opcio));
  mostraCampsNou();
  $('carpeta-horaris').textContent = (await demana('/api/qui')).carpeta;
}

function mostraCampsNou() {
  const origen = $('origen').value;
  $('camp-fitxer').hidden = origen !== 'fitxer';
  $('camp-copia').hidden = !origen;
}

function anomena(h) {
  dialeg({
    titol: h.institut ? 'Canvia el nom' : 'De quin institut i curs són aquestes dades?',
    camps: [
      {nom: 'institut', etiqueta: 'Institut', valor: h.institut},
      {nom: 'curs', etiqueta: 'Curs', valor: h.curs || cursProper()},
    ],
    fes: async valors => {
      await envia('/api/horari/anomena', JSON.stringify({...valors, id: h.id}));
      await pintaHoraris();
      return 'S\'ha desat.';
    },
  });
}

$('origen').onchange = mostraCampsNou;

// Importa un horari sencer. El nom és al fitxer .db; si no n'hi ha o ja existeix, es demana.
async function importaHorari(fitxer, nom = {}) {
  const r = await envia('/api/horari/importa', fitxer, {sencer: 1, fitxer: fitxer.name, ...nom});
  if (r.cal_nom) return r;
  await obreHorari(r.id);
  return {missatge: r.generat ? 'S\'ha importat, amb l\'horari generat.' : 'S\'ha importat. No porta cap horari generat.'};
}

$('importa-horari').onclick = () => $('fitxer-horari').click();
$('fitxer-horari').onchange = async e => {
  const fitxer = e.target.files[0];
  e.target.value = '';  // per poder tornar a triar el mateix
  if (!fitxer) return;
  $('error-importa').textContent = '';
  $('importa-horari').disabled = true;
  try {
    const r = await importaHorari(fitxer);
    if (!r.cal_nom) return avisa(r.missatge);
    dialeg({
      titol: 'De quin institut i curs és aquest horari?',
      text: r.institut ? `${r.cal_nom} Posa-hi un altre nom o un altre curs.` : 'El fitxer no ho diu.',
      camps: [
        {nom: 'institut', etiqueta: 'Institut', valor: r.institut},
        // L'Excel no porta el curs a dins, però sí al nom amb què es descarrega.
        {nom: 'curs', etiqueta: 'Curs', valor: r.curs || /\d{4}-\d{4}/.exec(fitxer.name)?.[0] || cursProper()},
      ],
      boto: 'Importa',
      fes: async nom => {
        if (!nom.institut.trim()) throw new Error('Escriu el nom de l\'institut.');
        if (!nom.curs.trim()) throw new Error('Escriu el curs.');
        const altre = await importaHorari(fitxer, nom);
        if (altre.cal_nom) throw new Error(altre.cal_nom);
        return altre.missatge;
      },
    });
  } catch (error) {
    $('error-importa').textContent = error.message;
  } finally {
    $('importa-horari').disabled = false;
  }
};

$('nou-horari').onsubmit = async e => {
  e.preventDefault();
  const boto = e.target.querySelector('button.principal');
  const {origen, ...valors} = Object.fromEntries(new FormData(e.target));
  $('error-horari').textContent = '';
  boto.disabled = true;
  try {
    let nou;
    if (origen === 'fitxer') {
      const fitxer = $('fitxer-curs').files[0];
      if (!fitxer) throw new Error('Tria el fitxer.');
      nou = await envia('/api/horari/importa', fitxer, valors);
    } else {
      nou = await envia('/api/horari/nou', JSON.stringify({...valors, origen}));
    }
    e.target.reset();
    await obreHorari(nou.id);
    avisa('S\'ha creat l\'horari.');
  } catch (error) {
    $('error-horari').textContent = error.message;
  } finally {
    boto.disabled = false;
  }
};

// En obrir el programa: si ja s'havia triat un horari en aquesta pestanya, s'hi torna.
(async () => {
  try {
    await demanaHoraris();
    await mostra(horari ? 'dades' : 'horaris');
  } catch (error) {
    avisa(error.message, true);
  }
})();
