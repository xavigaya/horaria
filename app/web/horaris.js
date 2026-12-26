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
