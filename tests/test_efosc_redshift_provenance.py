"""Reviewed metadata changes reporting without rewriting original fit inputs."""
import pytest

from spectypus.cli import main
from spectypus.io import file_hash, read_json, write_json
from spectypus.reporting.metadata import display_sources
from spectypus.reporting.presentation import summary_values
from test_night import make_efosc_output, nightly


@pytest.mark.parametrize('kind', ['host_catalogue', 'host_lines', 'narrow_lines'])
def test_sourced_redshift_handoff_and_withdrawal(nightly, kind):
    reduction = make_efosc_output(nightly)
    spectrum = reduction / 'products/tSN2026test_001_f.asci'
    item = dict(object_id='SN2026test', path='products/'+spectrum.name, source_sha256=file_hash(spectrum),
                host_name='Reviewed galaxy', host_status='accepted', host_source='Host measurement',
                host_redshift=.02756, host_redshift_kind='host_lines' if kind == 'host_lines' else 'host_catalogue',
                adopted_redshift=.02756, adopted_redshift_kind=kind, redshift_status='accepted',
                adopted_redshift_source='Measurement reference', adopted_redshift_uncertainty=.00004,
                adopted_redshift_reference_frame='heliocentric', adopted_redshift_method='Reviewed method')
    document = dict(schema='efospec-typing-metadata/1', night=nightly.name,
                    reduction_manifest_sha256=file_hash(reduction/'run.json'), spectra=[item])
    write_json(reduction/'typing-metadata.json', document)
    assert main(['night', str(nightly), '--plan-only']) == 0
    output = nightly/'spectypus'; plan = read_json(output/'plan.json')
    source = plan['spectra'][0]
    assert source['redshift'] == .02756
    assert float(source['redshift_uncertainty']) == .00004
    assert source['redshift_reference_frame'] == 'heliocentric'
    assert {(run['engine'], run['mode']) for run in plan['runs']} == {
        ('snid_sage', 'fixed'), ('snid_sage', 'free'), ('ngsf', 'fixed'), ('ngsf', 'free')}
    shown = display_sources(output, [source])[0]
    label = 'narrow lines' if kind == 'narrow_lines' else 'host'
    assert summary_values(shown, [])[0][2] == f'0.02756 ({label})'
    item.update(host_status='rejected', redshift_status='rejected', adopted_redshift=None)
    write_json(reduction/'typing-metadata.json', document)
    shown = display_sources(output, [source])[0]
    assert summary_values(shown, [])[0][2] == '—'
    assert shown['redshift'] == .02756 and shown['redshift_reference_frame'] == 'heliocentric'
    assert read_json(output/'plan.json') == plan
