// La pantalla «Exporta»: el fitxer d'horaris per a iEduca.
function campIeduca(tipus, valor, etiqueta, dades) {
  const camp = el('input', {type: tipus, value: valor, autocomplete: 'off', ariaLabel: etiqueta});
  camp.onchange = async () => {
    try {
      await envia('/api/ieduca', JSON.stringify({...dades, valor: camp.value}));
      await llegeixExporta();
    } catch (error) {
      avisa(error.message, true);
    }
  };
  return el('td', {}, camp);
}

async function llegeixExporta() {
  const e = await demana(adreca('/api/ieduca'));
  const hiHa = e.blocs.length > 0;
  $('resum-ieduca').textContent = hiHa
    ? t`El fitxer tindrà ${e.files} files: ${e.classes} de classe i ${e.files - e.classes} sense grup.
      Blocs: ${e.blocs.join(', ')}.`
    : t`Encara no hi ha cap horari generat. Ves a «Genera».`;
  $('avisos-ieduca').replaceChildren(...e.avisos.map(a => el('li', {textContent: a})));
  $('descarrega-ieduca').hidden = !hiHa;
  $('descarrega-ieduca').href = adreca('/exporta-ieduca');
  $('codis-ieduca').hidden = !e.codis.length;
  $('files-ieduca').replaceChildren(...e.codis.map(c => el('tr', {},
    el('td', {textContent: c.nom}), el('td', {textContent: c.classe}), el('td', {textContent: c.hores}),
    campIeduca('text', c.codi, t`Codi a iEduca de ${c.nom}`, {que: c.que}))));
  $('dates-ieduca').hidden = !e.trimestres.length;
  $('trimestres-ieduca').replaceChildren(...e.trimestres.map(x => el('tr', {},
    el('td', {textContent: t`${TRIMESTRES[x.num]} trimestre`}),
    campIeduca('date', x.inici, t`Inici del trimestre ${x.num}`, {data: 'inici', trimestre: x.num}),
    campIeduca('date', x.fi, t`Final del trimestre ${x.num}`, {data: 'fi', trimestre: x.num}))));
}
