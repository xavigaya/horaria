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
    ? `El fitxer tindrà ${e.files} files: ${e.classes} de classe i ${e.files - e.classes} sense grup. `
      + `Blocs: ${e.blocs.join(', ')}.`
    : 'Encara no hi ha cap horari generat. Ves a «Genera».';
  $('avisos-ieduca').replaceChildren(...e.avisos.map(a => el('li', {textContent: a})));
  $('descarrega-ieduca').hidden = !hiHa;
  $('descarrega-ieduca').href = adreca('/exporta-ieduca');
  $('codis-ieduca').hidden = !e.codis.length;
  $('files-ieduca').replaceChildren(...e.codis.map(c => el('tr', {},
    el('td', {textContent: c.que}), el('td', {textContent: c.classe}), el('td', {textContent: c.hores}),
    campIeduca('text', c.codi, `Codi a iEduca de ${c.que}`, {que: c.que}))));
  $('dates-ieduca').hidden = !e.trimestres.length;
  $('trimestres-ieduca').replaceChildren(...e.trimestres.map(t => el('tr', {},
    el('td', {textContent: `${t.num}r trimestre`.replace('2r', '2n')}),
    campIeduca('date', t.inici, `Inici del trimestre ${t.num}`, {data: 'inici', trimestre: t.num}),
    campIeduca('date', t.fi, `Final del trimestre ${t.num}`, {data: 'fi', trimestre: t.num}))));
}
