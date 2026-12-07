"""Redshift attribution and offline reviewer edits must not become fit inputs."""
import json
import shutil
import subprocess
from copy import deepcopy

import pytest

from spectypus.reporting.html import ASSETS
from spectypus.reporting.presentation import editable_log, summary_values
from spectypus.reporting.redshifts import redshift_choices


def examples():
    source = {'object_id': 'AT2026alet', 'spectrum_id': 'a', 'host_name': 'Reviewed galaxy',
              'host_source': 'NED record', 'host_status': 'accepted', 'host_redshift': .02756,
              'adopted_redshift': .02756, 'adopted_redshift_kind': 'host_catalogue',
              'redshift_status': 'accepted', 'adopted_redshift_source': 'NED record',
              'adopted_redshift_uncertainty': .00002, 'adopted_redshift_reference_frame': 'heliocentric'}
    run = {'execution_id': 'free', 'record_sha256': 'saved', 'engine': 'snid_sage',
           'status': 'completed', 'mode': 'free', 'matches': [
               {'rank': 1, 'qualified': True, 'redshift': .041234, 'native_class': 'Ia', 'phase_days': -2}]}
    return source, run


def test_host_input_attribution_and_native_evidence_remain_distinct():
    source, run = examples()
    before = deepcopy((source, run))
    fixed = {**run, 'mode': 'fixed', 'execution_id': 'fixed'}
    values, tips = summary_values(source, [fixed, run])
    assert values[2] == '0.02756 (host)'
    assert 'heliocentric' in tips['redshift'] and 'NED record' in tips['redshift']
    choices = redshift_choices(source, [fixed, run])
    assert [c['display'] for c in choices] == ['0.02756 (host)', '0.041 (SNID-SAGE)']
    assert choices[1]['value'] == .041234 and choices[1]['record_sha256'] == 'saved'
    assert (source, run) == before
    assert summary_values(source, [fixed])[0][2] == '0.02756 (host)'
    assert summary_values({'object_id': 'x', 'redshift': .02756}, [fixed])[0][2] == '—'


def test_narrow_line_and_host_line_labels_and_custom_type_phase():
    source, run = examples()
    source.update(adopted_redshift_kind='narrow_lines', adopted_redshift_source='line measurement')
    assert summary_values(source, [run])[0][2] == '0.02756 (narrow lines)'
    source['adopted_redshift_kind'] = 'host_lines'
    assert summary_values(source, [run])[0][2] == '0.02756 (host)'
    review = {'type': 'Ia', 'phase': 'Pre-peak', 'reference': 'Reviewer'}
    assert summary_values(source, [run], review)[0][1:4] == ['Ia', '0.02756 (host)', 'Pre-peak']


def test_offline_log_roundtrip_and_manual_override(tmp_path):
    node = shutil.which('node')
    if not node:
        pytest.skip('Node required to execute the shipped log script')
    source, run = examples()
    html = editable_log([{'campaign': 0, 'source': source, 'runs': [run]}], 'report')
    payload = html.split('<script type="application/json" id="night-log-data">')[1].split('</script>')[0]
    path = tmp_path / 'log-data.json'; path.write_text(payload)
    script = r'''
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const baseline=JSON.parse(fs.readFileSync(process.argv[2],'utf8')), elements={};
const before=JSON.stringify(baseline.records);
function el(id){return elements[id] ||= {value:'',handlers:{},textContent:'',
  addEventListener(event,fn){this.handlers[event]=fn;}};}
el('#night-log-data').textContent=JSON.stringify(baseline);
const key='c0:a', choices=baseline.redshift_choices[key];
const inputs=['Name','Type','z','Phase','Survey'].map((field,i)=>({...el(field),dataset:{key,field},
  value:['AT2026alet','SN (II?)','0.02756 (host)','Post-peak?','GOTO'][i]}));
const selector={...el('redshift'),dataset:{redshift:key},value:choices[0].id};
const include={...el('include'),dataset:{include:key},checked:true};
let saved, cached;
const context={console,setTimeout,localStorage:{getItem:()=>null,setItem:(key,value)=>{cached=value;}},
  window:{showSaveFilePicker:async()=>({createWritable:async()=>({write:async text=>{saved=text;},close:async()=>{}})})},
  document:{querySelector:el,querySelectorAll:s=>s.includes('[data-redshift]')?[selector]:
    s.includes('[data-include]')?[include]:s.includes('select[')?[]:inputs}};
vm.runInNewContext(fs.readFileSync(process.argv[1],'utf8'),context);
const save=()=>el('#save-night-log').handlers.click();
const load=log=>el('#load-night-log').handlers.change({target:{files:[{text:async()=>JSON.stringify(log)}]}});
(async()=>{
  await save(); const original=JSON.parse(saved);
  assert.equal(original.rows[0].redshift_evidence.value,.02756);
  assert.equal(original.rows[0].redshift_evidence.reference_frame,'heliocentric');
  selector.value=choices[1].id; selector.handlers.change();
  assert.equal(inputs[2].value,'0.041 (SNID-SAGE)');
  assert.equal(JSON.parse(cached).rows[0].redshift_evidence.value,.041234);
  inputs[2].value='0.02756(host)'; inputs[2].handlers.input();
  inputs[0].value='Edited name'; inputs[1].value='Unclear'; inputs[3].value='Rising';
  await save(); const manual=JSON.parse(saved);
  assert.equal(manual.rows[0].redshift_evidence,null);
  assert.equal(manual.rows[0].z,'0.02756(host)');
  await load(original); assert.equal(selector.value,choices[0].id);
  assert.equal(inputs[1].value,'SN (II?)'); assert.equal(inputs[3].value,'Post-peak?');
  const invalid=JSON.parse(JSON.stringify(original));invalid.rows[0].redshift_evidence.value=.4;
  invalid.rows[0].Type='must not apply';await load(invalid);
  assert.match(el('#night-log-status').textContent,/Log not loaded/);
  assert.equal(inputs[1].value,'SN (II?)');
  delete manual.rows[0].redshift_evidence;await load(manual); // Old log format remains usable.
  assert.equal(selector.value,'');assert.equal(inputs[2].value,'0.02756(host)');
  assert.equal(JSON.stringify(baseline.records),before);
})().catch(error=>{console.error(error);process.exitCode=1;});
'''
    subprocess.run([node, '-e', script, str(ASSETS/'night-log.js'), str(path)], check=True, capture_output=True, text=True)
