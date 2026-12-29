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

// L'avís de versió nova només hi és si s'ha activat. Si no es pot saber, no es diu res.
function pintaNova({avisa, nova}) {
  $('avisa-nova').checked = avisa;
  $('peu-nova').hidden = !nova;
  $('peu-nova').textContent = nova ? t`Hi ha la versió ${nova}` : '';
}
let avisTocat = false;  // si es canvia abans que arribi la primera resposta, aquella ja no val
$('avisa-nova').onchange = async () => {
  avisTocat = true;
  const casella = $('avisa-nova');
  casella.disabled = true;
  $('resposta-nova').textContent = casella.checked ? t`Ho estic mirant…` : '';
  try {
    const estat = await envia('/api/novetats', JSON.stringify({avisa: casella.checked}));
    pintaNova(estat);
    $('resposta-nova').textContent = !estat.avisa ? '' : estat.nova ? t`Hi ha la versió ${estat.nova}. L'enllaç és a baix de tot.`
      : estat.comprovat ? t`Ja tens l'última versió.` : t`Ara no s'ha pogut mirar. Es tornarà a provar.`;
  } catch (error) {
    casella.checked = !casella.checked;
    $('resposta-nova').textContent = error.message;
  }
  casella.disabled = false;
};
demana('/api/novetats').then(estat => { if (!avisTocat) pintaNova(estat); }).catch(() => {});
pintaPeu().catch(error => avisa(error.message, true));
