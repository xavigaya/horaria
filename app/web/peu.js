// La línia de baix de tot: la versió, la llicència i, quan cal, el recordatori de desar una còpia fora de l'ordinador.
let quantA = {versio: '', motor: '', sistema: ''};

async function pintaPeu() {
  quantA = await demana('/api/quant-a');
  $('peu-versio').textContent = $('quant-a-titol').textContent = `Horaria ${quantA.versio}`;
  $('peu-motor').textContent = quantA.motor ? t`Motor FET ${quantA.motor}` : t`Sense el motor FET`;
  $('quant-a-motor').textContent = quantA.motor || t`no s'ha trobat`;
  $('quant-a-sistema').textContent = quantA.sistema;
}

// Només és un recordatori: si no es pot saber, no es diu res.
async function pintaRecordatori() {
  const actual = horaris.find(h => h.id === horari);
  const {cal, dies} = actual ? await demana(adreca('/api/copia-fora')).catch(() => ({})) : {};
  $('recordatori').hidden = !cal;
  $('recordatori').textContent = !cal ? '' : dies === null ? t`Encara no has desat cap còpia fora d'aquest ordinador`
    : t`Fa ${dies} dies que no deses una còpia fora d'aquest ordinador`;
}

// El manual és a GitHub en tots els idiomes: MANUAL.md en català, MANUAL.es.md en castellà…
if (IDIOMA !== 'ca') $('peu-manual').href = $('peu-manual').href.replace('MANUAL.md', `MANUAL.${IDIOMA}.md`);

$('peu-versio').onclick = () => $('quant-a').showModal();
$('tanca-quant-a').onclick = () => $('quant-a').close();
// En descarregar-ho tot, el recordatori ja no fa falta: es torna a mirar quan el fitxer ha tingut temps d'arribar.
for (const id of ['descarrega-copia', 'descarrega-tot']) {
  $(id).addEventListener('click', () => setTimeout(pintaRecordatori, 2000));
}
$('recordatori').onclick = () => mostra('copies');
$('copia-quant-a').onclick = async () => {
  const text = `Horaria ${quantA.versio} · FET ${quantA.motor || '-'} · ${quantA.sistema} · ${IDIOMA}`;
  try {
    await navigator.clipboard.writeText(text);
    $('copiat').textContent = t`Copiat.`;
  } catch {  // el navegador no ho permet: es mostra perquè es pugui copiar a mà
    $('copiat').textContent = text;
  }
};
pintaPeu().catch(error => avisa(error.message, true));
