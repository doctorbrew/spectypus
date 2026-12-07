(() => {
  const element = document.querySelector('#night-log-data');
  if (!element) return;
  const baseline = JSON.parse(element.textContent);
  const inputs = [...document.querySelectorAll('#night-log input[data-key]')];
  const inclusions = [...document.querySelectorAll('#night-log input[data-include]')];
  const selections = [...document.querySelectorAll('#night-log select[data-engine]')];
  const redshifts = [...document.querySelectorAll('#night-log select[data-redshift]')];
  const status = document.querySelector('#night-log-status');
  const storageKey = 'spectypus-night-log:' + baseline.identity;
  const original = inputs.map(input => input.value);
  const keys = [...new Set(inputs.map(input => input.dataset.key))];
  function collect() {
    const rows = keys.map(key => {
      const record = baseline.records.find(r => `c${r.campaign}:${r.source.spectrum_id}` === key);
      const row = {key, Name: record.source.object_id, included: inclusions.find(i => i.dataset.include === key)?.checked ?? true};
      inputs.filter(i => i.dataset.key === key).forEach(i => row[i.dataset.field] = i.value);
      const selectedZ = redshifts.find(s => s.dataset.redshift === key)?.value;
      row.redshift_evidence = (baseline.redshift_choices?.[key] || []).find(c => c.id === selectedZ && c.display === row.z) || null;
      row.plot_selections = {};
      selections.filter(s => s.dataset.key === key).forEach(s => {
        if (!s.value) return;
        const [execution_id, rank] = s.value.split(':');
        row.plot_selections[s.dataset.engine] = {execution_id, rank:Number(rank)};
      });
      return row;
    });
    return {schema:'spectypus-night-log/1', report_identity:baseline.identity,
            saved_at:new Date().toISOString(), rows, automatic_evidence:baseline.records};
  }
  function restore(log) {
    if (log.schema !== 'spectypus-night-log/1' || log.report_identity !== baseline.identity ||
        !Array.isArray(log.rows) || log.rows.length !== keys.length ||
        new Set(log.rows.map(r => r.key)).size !== keys.length ||
        !keys.every(key => log.rows.some(r => r.key === key))) throw Error('Log belongs to different spectra or fits');
    const values = inputs.map(input => {
      const row = log.rows.find(r => r.key === input.dataset.key);
      if (typeof row[input.dataset.field] !== 'string') throw Error('Invalid log field');
      return row[input.dataset.field];
    });
    const chosen = selections.map(select => {
      const row = log.rows.find(r => r.key === select.dataset.key);
      const match = row.plot_selections?.[select.dataset.engine];
      const value = match ? `${match.execution_id}:${match.rank}` : '';
      if (![...select.options].some(o => o.value === value)) throw Error('Selected match is unavailable in this report');
      return value;
    });
    const included = inclusions.map(input => {
      const value = log.rows.find(r => r.key === input.dataset.include).included;
      if (value !== undefined && typeof value !== 'boolean') throw Error('Invalid inclusion choice');
      return value !== false;
    });
    const chosenZ = redshifts.map(select => {
      const row = log.rows.find(r => r.key === select.dataset.redshift);
      if (!row.redshift_evidence) return '';
      const choice = (baseline.redshift_choices?.[row.key] || []).find(c => c.id === row.redshift_evidence.id);
      if (!choice || choice.display !== row.z ||
          Object.keys(choice).length !== Object.keys(row.redshift_evidence).length ||
          !Object.keys(choice).every(k => choice[k] === row.redshift_evidence[k])) throw Error('Redshift evidence changed or is unavailable; load the original report');
      return choice.id;
    });
    inclusions.forEach((input, index) => input.checked = included[index]);
    inputs.forEach((input, index) => input.value = values[index]);
    selections.forEach((select, index) => select.value = chosen[index]);
    redshifts.forEach((select, index) => select.value = chosenZ[index]);
    updateCount();
  }
  function updateCount() {
    document.querySelector('#night-log-count').textContent = `${inclusions.filter(i => i.checked).length} of ${keys.length} selected`;
  }
  function selectedRows() { return collect().rows.filter(row => row.included); }
  function hasSelection() {
    if (selectedRows().length) return true;
    status.textContent = 'Choose at least one source to include';
    return false;
  }
  function cache() {
    try { localStorage.setItem(storageKey, JSON.stringify(collect())); return true; }
    catch { return false; }
  }
  try {
    const cached = localStorage.getItem(storageKey);
    if (cached) { restore(JSON.parse(cached)); status.textContent = 'Browser draft restored · Save log to keep a file'; }
  } catch { inputs.forEach((input, index) => input.value = original[index]); }
  updateCount();
  inclusions.forEach(input => input.addEventListener('change', () => { updateCount(); cache(); }));
  for (const [id, checked] of [['select-all-night-log', true], ['clear-night-log', false]]) {
    document.querySelector('#' + id).addEventListener('click', () => {
      inclusions.forEach(input => input.checked = checked); updateCount(); cache();
    });
  }
  [...inputs, ...selections].forEach(input => input.addEventListener('input', () => {
    if (input.dataset.field === 'z') {
      const select = redshifts.find(s => s.dataset.redshift === input.dataset.key);
      if (select) select.value = '';
    }
    status.textContent = cache() ? 'Draft saved in browser · Save log to keep a file' : 'Unsaved changes · Save log to keep a file';
  }));
  redshifts.forEach(select => select.addEventListener('change', () => {
    const choice = (baseline.redshift_choices?.[select.dataset.redshift] || []).find(c => c.id === select.value);
    if (choice) inputs.find(i => i.dataset.key === select.dataset.redshift && i.dataset.field === 'z').value = choice.display;
    status.textContent = cache() ? 'Log redshift saved in browser · fitting inputs unchanged' : 'Unsaved changes · Save log to keep a file';
  }));
  function download(text, name, type) {
    const url = URL.createObjectURL(new Blob([text], {type}));
    const link = document.createElement('a'); link.href = url; link.download = name;
    document.body.appendChild(link); link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  }
  document.querySelector('#save-night-log').addEventListener('click', async () => {
    const text = JSON.stringify(collect(), null, 2);
    if (window.showSaveFilePicker) {
      try {
        const handle = await window.showSaveFilePicker({suggestedName:'night-log.json',
          types:[{description:'Reviewer log',accept:{'application/json':['.json']}}]});
        const writer = await handle.createWritable(); await writer.write(text); await writer.close();
        cache(); status.textContent = 'Reviewer log saved'; return;
      } catch (error) {
        if (error.name === 'AbortError') { status.textContent = 'Save cancelled · draft retained'; return; }
        if (!['SecurityError','NotAllowedError'].includes(error.name)) { status.textContent = 'Save failed: ' + error.message; return; }
      }
    }
    download(text, 'night-log.json', 'application/json'); cache(); status.textContent = 'Reviewer log download prepared';
  });
  document.querySelector('#csv-night-log').addEventListener('click', () => {
    if (!hasSelection()) return;
    const columns = ['Name','Type','z','Phase','Survey'];
    const cell = value => '"' + String(value).replaceAll('"','""') + '"';
    const rows = [columns, ...selectedRows().map(row => columns.map(c => row[c]))];
    download(rows.map(row => row.map(cell).join(',')).join('\r\n') + '\r\n', 'night-log.csv', 'text/csv');
  });
  document.querySelector('#copy-night-log').addEventListener('click', async () => {
    if (!hasSelection()) return;
    const columns = ['Name','Type','z','Phase','Survey'];
    const rows = [columns, ...selectedRows().map(row => columns.map(c => String(row[c]).replace(/\s+/g, ' ').trim()))];
    const widths = columns.map((_, i) => Math.max(...rows.map(row => row[i].length)));
    const text = rows.map(row => row.map((cell, i) => cell.padEnd(widths[i])).join('  ').trimEnd()).join('\n');
    const fallback = document.querySelector('#night-log-copy-text');
    fallback.hidden = true;
    try {
      await navigator.clipboard.writeText(text);
      status.textContent = 'Log copied as text';
    } catch {
      // Offline/file browsers may disallow the Clipboard API. Keep the exact
      // current edits available for ordinary keyboard copy if both APIs fail.
      fallback.value = text; fallback.hidden = false; fallback.focus(); fallback.select();
      let copied = false;
      try { copied = document.execCommand('copy'); } catch {}
      fallback.hidden = copied;
      if (copied) document.querySelector('#copy-night-log').focus();
      status.textContent = copied ? 'Log copied as text' : 'Text selected below · press Command+C or Ctrl+C to copy';
    }
  });
  document.querySelector('#load-night-log').addEventListener('change', async event => {
    if (!event.target.files.length) return;
    try { restore(JSON.parse(await event.target.files[0].text())); cache(); status.textContent = 'Reviewer log loaded'; }
    catch (error) { status.textContent = 'Log not loaded: ' + error.message; }
    event.target.value = '';
  });
  document.querySelector('#make-night-plots').addEventListener('click', async event => {
    if (!hasSelection()) return;
    const log = collect();
    if (!log.rows.some(row => row.included && Object.keys(row.plot_selections).length)) {
      status.textContent = 'Choose a configuration and rank for SNID-SAGE or NGSF first'; return;
    }
    const button = event.currentTarget;
    button.disabled = true; status.textContent = 'Making selected JPGs…';
    const results = document.querySelector('#night-plot-results'); results.replaceChildren();
    try {
      if (!window.SpectypusPlots) throw Error('This HTML needs its offline plot exporter');
      const result = await window.SpectypusPlots.make(log, baseline);
      result.files.forEach(file => {
        const link = document.createElement('a'); link.textContent = file.filename;
        link.href = file.url; link.download = file.filename;
        results.appendChild(link);
      });
      cache(); status.textContent = result.saved
        ? `Saved ${result.files.length} JPGs in ${result.folder}`
        : `Prepared ${result.files.length} JPG downloads · save beside index.html; if a download is missing, click its link below`;
    } catch (error) {
      status.textContent = error.name === 'AbortError' ? 'Save cancelled · selections retained' : error.message;
      cache();
    }
    finally { button.disabled = false; }
  });
})();
