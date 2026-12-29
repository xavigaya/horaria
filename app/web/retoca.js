// El pas 5: moure classes i hores de càrrec a mà. Fa servir les funcions d'app.js i genera.js.
let retoc;  // la graella que es veu
let triada;  // la classe triada i on pot anar
let peticioRetoc = 0;

const AJUDA_RETOC = t`Clica una classe i després l'hora on la vols. Si el grup ja hi té classe, s'intercanvien.`;
const AJUDA_CARRECS = t` Els càrrecs es mouen igual.`;

async function llegeixRetoca(codiVolgut) {
  const aquesta = ++peticioRetoc;
  const bloc = $('bloc').value;
  const vista = $('vista-retoc').value;
  triada = null;
  const estat = await demana(adreca('/api/genera', {bloc}));
  if (aquesta !== peticioRetoc) return;
  const tots = estat.generat ? estat.codis[vista] : [];
  const parelles = vista === 'grup' ? perNom('grups', tots)
    : tots.map(c => [c, estat.noms[c] ? `${c} (${estat.noms[c]})` : c]);
  const codis = parelles.map(([codi]) => codi);
  const abans = codiVolgut || $('codi-retoc').value;
  $('codi-retoc').replaceChildren(...parelles.map(opcio));
  $('codi-retoc').value = codis.includes(abans) ? abans : codis[0] || '';
  if (!codis.length) {
    retoc = {files: [], desfer: 0, fixades: 0, problemes: [], falten_guardies: 0};
    pintaRetoc();
    $('ajuda-retoc').textContent = t`Aquest bloc encara no té horari. Genera'l al pas «Genera».`;
    return;
  }
  const resposta = await demana(adreca('/api/retoca', {bloc, vista, codi: $('codi-retoc').value}));
  if (aquesta !== peticioRetoc) return;
  retoc = resposta;
  pintaRetoc();
}

function pintaRetoc() {
  $('desfes').disabled = !retoc.desfer;
  const esClasse = triada && typeof triada.ids[0] === 'number';  // els càrrecs no es fixen: ja es queden on es posen
  $('fixa').disabled = !esClasse;
  $('fixa').textContent = triada?.fixada ? t`Deixa anar la classe triada` : t`Fixa la classe triada`;
  $('fixa').dataset.icona = triada?.fixada ? 'solta' : 'fixa';
  $('fixades').hidden = !retoc.fixades;
  $('nota-fixades').textContent = t`Hores de classe fixades en aquest bloc: ${retoc.fixades}. En tornar a generar, es queden on són.`;
  $('ajuda-retoc').textContent = !triada ? AJUDA_RETOC + ($('vista-retoc').value === 'docent' ? AJUDA_CARRECS : t` Els càrrecs es mouen a «Per docent».`)
    : t`Mous ${triada.classe}${triada.durada > 1 ? ` (${triada.durada} h)` : ''}. Verd: cap problema.
      Taronja: es pot, però trenca alguna cosa. Gris: no hi pot anar. Prem Esc per deixar-ho córrer.`;
  $('detall-retoc').replaceChildren();
  pintaPendents();
  // En triar una classe apareixen les hores buides on es pot portar; les que tenen un problema, sempre.
  const problemes = problemesDeLaGraella();
  const cal = ({num}) => triada?.destins.some(d => d.franja === num && d.estat !== 'no')
    || problemes.some(p => p.caselles.some(([, f]) => f === num));
  $('graella-retoc').replaceChildren(...retallaHores(retoc.files, cal).map(({franja, caselles}) => {
    const hora = el('td', {textContent: `${franja.inici}–${franja.final}`});
    if (franja.tipus !== 'classe') {
      return el('tr', {className: 'esbarjo'}, hora, el('td', {colSpan: 5, textContent: t`Esbarjo`}));
    }
    return el('tr', {}, hora, ...caselles.map((entrades, dia) => casellaRetoc(entrades, dia, franja.num)));
  }));
}

function casellaRetoc(entrades, dia, franja) {
  const desti = triada?.destins.find(d => d.dia === dia && d.franja === franja);
  const marques = problemesDeLaGraella().filter(p => p.caselles.some(([d, f]) => d === dia && f === franja));
  const td = el('td', {}, ...entrades.map(e => {
    const mogui = e.ids.length > 0;
    const marcada = triada && e.ids.some(i => triada.ids.includes(i));
    const caixa = el(mogui ? 'button' : 'div', {className: `classe${marcada ? ' triada' : ''}${mogui ? '' : ' fixa'}${e.fixada ? ' fixada' : ''}`,
      title: [...marques.map(p => p.text), e.text, e.detall, e.fixada ? t`Classe fixada` : ''].filter(Boolean).join('\n')},
      liniaClasse('span', e.text), liniaClasse('small', e.detall));
    if (mogui) {
      caixa.onclick = event => {
        // Amb una classe triada, clicar-ne una altra d'una hora diferent és triar aquella hora.
        if (triada && !marcada && desti && desti.estat !== 'aqui') return;
        event.stopPropagation();
        if (marcada) { triada = null; pintaRetoc(); } else triaClasse(e.ids);
      };
    }
    return caixa;
  }));
  if (marques.length) {
    td.className = marques.every(p => p.lleu) ? 'problema lleu' : 'problema';  // el més greu mana
    td.title = marques.map(p => p.text).join('\n');
  }
  if (!desti || desti.estat === 'aqui') return td;
  td.classList.add('desti', desti.estat);
  td.tabIndex = desti.estat === 'no' ? -1 : 0;
  const ensenya = () => ensenyaDesti(desti);
  td.onmouseenter = td.onfocus = ensenya;
  td.onclick = () => portaA(desti);
  td.onkeydown = e => { if (e.key === 'Enter') portaA(desti); };
  return td;
}

// Els problemes que toquen el grup o el docent que s'està mirant.
function problemesDeLaGraella() {
  const qui = $('vista-retoc').value === 'docent' ? 'docents' : 'grups';
  return retoc.problemes.filter(p => p[qui].includes($('codi-retoc').value));
}

function pintaPendents() {
  const {problemes, falten_guardies: guardies} = retoc;
  $('pendents').hidden = !retoc.files.length;
  $('compte-pendents').textContent = problemes.length;
  $('nota-pendents').textContent = (problemes.length ? t`Clica un problema per veure'l a l'horari. En vermell, el que cal resoldre; en taronja, les desiderates no obligatòries.`
    : t`Cap problema: l'horari d'aquest bloc ho compleix tot.`)
    + (guardies ? t` A més, hi falten guàrdies en ${guardies} hores (detall a «Genera»).` : '');
  $('llista-pendents').replaceChildren(...problemes.map(p => el('li', {},
    el('button', {type: 'button', className: `discret${p.lleu ? ' lleu' : ''}`, textContent: p.text, onclick: () => vesAlProblema(p)}))));
}

async function vesAlProblema({vista, codi, text, lleu}) {
  $('vista-retoc').value = vista;
  try {
    await llegeixRetoca(codi);
    // La llista es plega perquè la graella quedi a la vista, i el problema triat s'ensenya a sota.
    $('pendents').open = false;
    $('detall-retoc').replaceChildren(el('ul', {className: 'avisos'}, el('li', {textContent: text, className: lleu ? '' : 'greu'})));
    document.querySelector('main').scrollTop = 0;
  } catch (error) {
    avisa(error.message, true);
  }
}

function ensenyaDesti({dia, franja, problemes, intercanvi}) {
  const fila = retoc.files.find(f => f.franja.num === franja);
  const titol = `${DIES_SETMANA[dia]} ${fila.franja.inici}`
    + (intercanvi.length ? t` · s'intercanvia amb ${intercanvi.join(', ')}` : '');
  $('detall-retoc').replaceChildren(el('p', {className: 'subtitol', textContent: titol}),
    problemes.length ? el('ul', {className: 'avisos'}, ...problemes.map(textContent => el('li', {textContent})))
      : el('p', {className: 'nota', textContent: t`Cap problema.`}));
}

async function triaClasse(ids) {
  const aquesta = ++peticioRetoc;
  try {
    const r = await envia('/api/retoca/opcions', JSON.stringify({bloc: $('bloc').value, ids}));
    if (aquesta !== peticioRetoc) return;
    triada = r;
    pintaRetoc();
  } catch (error) {
    avisa(error.message, true);
  }
}

function portaA(desti) {
  if (desti.estat === 'no') return ensenyaDesti(desti);
  const moure = async () => {
    await envia('/api/retoca/mou', JSON.stringify(
      {bloc: $('bloc').value, ids: triada.ids, dia: desti.dia, franja: desti.franja}));
    await llegeixRetoca();
    return t`S'ha mogut. Ho pots desfer.`;
  };
  if (desti.estat === 'be') return moure().then(m => avisa(m), error => avisa(error.message, true));
  dialeg({
    titol: t`Moure igualment?`,
    text: desti.problemes.map(p => `• ${p}`).join('\n'),
    boto: t`Mou igualment`,
    fes: moure,
  });
}

async function canviaFixacio(ruta, ids) {
  try {
    await envia(ruta, JSON.stringify({bloc: $('bloc').value, ids}));
    await llegeixRetoca();
    avisa(ruta === '/api/retoca/fixa' ? t`Classe fixada: en tornar a generar, es quedarà aquí.` : t`Ja no és fixa.`);
  } catch (error) {
    avisa(error.message, true);
  }
}
$('fixa').onclick = () => canviaFixacio(triada.fixada ? '/api/retoca/solta' : '/api/retoca/fixa', triada.ids);
$('solta-tot').onclick = () => dialeg({
  titol: t`Deixar anar totes les classes fixades?`,
  text: t`En tornar a generar, qualsevol classe d'aquest bloc podrà canviar d'hora.`,
  boto: t`Deixa-les anar totes`,
  fes: async () => {
    await envia('/api/retoca/solta-tot', JSON.stringify({bloc: $('bloc').value}));
    await llegeixRetoca();
    return t`Ja no hi ha cap classe fixada.`;
  },
});

const tornaARetocar = () => llegeixRetoca().catch(error => avisa(error.message, true));
$('descarrega-pendents').onclick = () => baixaFitxer(adreca('/exporta-problemes', {bloc: $('bloc').value}));
$('vista-retoc').onchange = $('codi-retoc').onchange = tornaARetocar;
$('desfes').onclick = async () => {
  try {
    await envia('/api/retoca/desfes', JSON.stringify({bloc: $('bloc').value}));
    await llegeixRetoca();
    avisa(t`S'ha desfet l'últim canvi.`);
  } catch (error) {
    avisa(error.message, true);
  }
};
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && triada && !$('vista-retoca').hidden && !$('dialeg').open) {
    triada = null;
    pintaRetoc();
  }
});
