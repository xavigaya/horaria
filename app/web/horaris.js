// La tria de l'institut i el curs. Fa servir les funcions d'app.js i carrega.js.
let horaris = [];
let malmesos = [];  // els que no es poden llegir però tenen còpies: només se'n poden obrir les còpies

const nomHorari = h => h.institut ? `${h.institut} · ${h.curs}` : t`Horari sense nom`;

// El curs que normalment es prepara: a partir del setembre, el següent al que ha començat.
function cursProper(avui = new Date()) {
  const any = avui.getFullYear() + (avui.getMonth() >= 8 ? 1 : 0);
  return `${any}-${any + 1}`;
}

async function demanaHoraris() {
  const tots = await demana('/api/horaris');
  horaris = tots.filter(h => !h.malmes);
  malmesos = tots.filter(h => h.malmes);
  const actual = tots.find(h => h.id === horari && h.institut);
  if (!actual) horari = '';
  $('horari-institut').textContent = actual ? actual.institut : t`Cap horari obert`;
  $('horari-curs').textContent = actual ? t`Curs ${actual.curs}` : '';
  // Sense institut i curs no es pot fer res més.
  for (const boto of document.querySelectorAll('.pas[data-vista]:not([data-vista=registre])')) {
    boto.disabled = !actual || (actual.malmes && boto.dataset.vista !== 'copies');
  }
  $('fes-copia').hidden = $('descarrega-copia').hidden = !!actual?.malmes;
  $('descarrega-tot').hidden = !actual || !!actual.malmes;
  if (actual) $('descarrega-tot').href = adreca('/exporta', {llista: 'tot'});
}

// La pantalla per on es comença: d'un horari malmès, només se'n poden veure les còpies.
const vistaInicial = () => !horari ? 'horaris' : malmesos.some(h => h.id === horari) ? 'copies' : 'dades';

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
  await mostra(vistaInicial());
}

async function pintaHoraris() {
  await demanaHoraris();
  $('horaris').replaceChildren(...horaris.map(h => el('tr', {},
    el('td', {}, h.institut || el('span', {className: 'apagat', textContent: t`Sense nom`})),
    el('td', {textContent: h.curs}),
    el('td', {textContent: t`Docents: ${h.docents} · Grups: ${h.grups} · Assignacions: ${h.assignacions}`}),
    el('td', {},
      ambIcona('edita', el('button', {textContent: h.institut ? t`Canvia el nom` : t`Posa-hi nom`, className: 'discret',
        onclick: () => anomena(h)})),
      h.institut ? ambIcona('obre', el('button', {textContent: h.id === horari ? t`Obert` : t`Obre`,
        onclick: () => obreHorari(h.id)})) : '',
    ),
  )), ...malmesos.map(h => el('tr', {},
    el('td', {textContent: h.institut}),
    el('td', {textContent: h.curs}),
    el('td', {}, el('span', {className: 'estat sobra', textContent: t`Malmès`}), ' ', t`Es pot recuperar una còpia de seguretat.`),
    el('td', {}, ambIcona('copies', el('button', {textContent: t`Mira les còpies`, onclick: () => obreHorari(h.id)}))),
  )));
  $('sense-horaris').hidden = horaris.length + malmesos.length > 0;

  const formulari = $('nou-horari');
  $('llista-instituts').replaceChildren(
    ...[...new Set(horaris.map(h => h.institut).filter(Boolean))].map(n => opcio([n, ''])));
  if (!formulari.elements.institut.value) formulari.elements.institut.value = horaris[0]?.institut || '';
  if (!formulari.elements.curs.value) formulari.elements.curs.value = cursProper();
  $('origen').replaceChildren(...[
    ['', t`De zero`],
    ...horaris.map(h => [h.id, t`Una còpia de: ${nomHorari(h)}`]),
    ['fitxer', t`Un fitxer descarregat d'Horaria`],
  ].map(opcio));
  mostraCampsNou();
  $('idioma').value = IDIOMA;
  $('carpeta-horaris').textContent = (await demana('/api/qui')).carpeta;
}

function mostraCampsNou() {
  const origen = $('origen').value;
  $('camp-fitxer').hidden = origen !== 'fitxer';
  $('camp-copia').hidden = !origen;
}

function anomena(h) {
  dialeg({
    titol: h.institut ? t`Canvia el nom` : t`De quin institut i curs són aquestes dades?`,
    camps: [
      {nom: 'institut', etiqueta: t`Institut`, valor: h.institut},
      {nom: 'curs', etiqueta: t`Curs`, valor: h.curs || cursProper()},
    ],
    fes: async valors => {
      await envia('/api/horari/anomena', JSON.stringify({...valors, id: h.id}));
      await pintaHoraris();
      return t`S'ha desat.`;
    },
  });
}

$('origen').onchange = mostraCampsNou;

// En canviar d'idioma es torna a carregar la pàgina, i tot surt ja traduït.
$('idioma').replaceChildren(...Object.entries(IDIOMES).map(opcio));
$('idioma').onchange = async () => {
  try {
    await envia('/api/idioma', JSON.stringify({idioma: $('idioma').value}));
    location.reload();
  } catch (error) {
    $('idioma').value = IDIOMA;
    avisa(error.message, true);
  }
};

// Importa un horari sencer. El nom és al fitxer .db; si no n'hi ha o ja existeix, es demana.
async function importaHorari(fitxer, nom = {}) {
  const r = await envia('/api/horari/importa', fitxer, {sencer: 1, fitxer: fitxer.name, ...nom});
  if (r.cal_nom) return r;
  await obreHorari(r.id);
  return {missatge: r.generat ? t`S'ha importat, amb l'horari generat.` : t`S'ha importat. No porta cap horari generat.`};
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
      titol: t`De quin institut i curs és aquest horari?`,
      text: r.institut ? t`${r.cal_nom} Posa-hi un altre nom o un altre curs.` : t`El fitxer no ho diu.`,
      camps: [
        {nom: 'institut', etiqueta: t`Institut`, valor: r.institut},
        // L'Excel no porta el curs a dins, però sí al nom amb què es descarrega.
        {nom: 'curs', etiqueta: t`Curs`, valor: r.curs || /\d{4}-\d{4}/.exec(fitxer.name)?.[0] || cursProper()},
      ],
      boto: t`Importa`,
      fes: async nom => {
        if (!nom.institut.trim()) throw new Error(t`Escriu el nom de l'institut.`);
        if (!nom.curs.trim()) throw new Error(t`Escriu el curs.`);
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
      if (!fitxer) throw new Error(t`Tria el fitxer.`);
      nou = await envia('/api/horari/importa', fitxer, valors);
    } else {
      nou = await envia('/api/horari/nou', JSON.stringify({...valors, origen}));
    }
    e.target.reset();
    await obreHorari(nou.id);
    avisa(t`S'ha creat l'horari.`);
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
    await mostra(vistaInicial());
  } catch (error) {
    avisa(error.message, true);
  }
})();
