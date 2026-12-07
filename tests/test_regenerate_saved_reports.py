from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts'))
import regenerate_saved_reports as refresh
from spectypus.io import read_json, write_json


def test_label_verification_distinguishes_fixed_and_free():
    candidate = {'rank': 1, 'template': 'SN2007S', 'phase_days': -4.7, 'native_class': 'Ia', 'redshift': .132}
    request = {'source': {'object_id': 'Target', 'mjd': 60002., 'discovery_mjd': 60000.},
               'mode': 'fixed', 'matches': [{'candidate': candidate}]}
    product = {'status': 'ready', 'panels': [{'status': 'rendered', 'rank': 1,
               'legend_labels': ['Target (t_disc + 2.0d)', 'SN2007S (-4.7d) - Ia']}]}
    refresh.verify_labels(request, product)
    request['mode'] = 'free'
    with pytest.raises(ValueError, match='labels disagree'):
        refresh.verify_labels(request, product)
    product['panels'][0]['legend_labels'][1] += ' at z=0.132'
    refresh.verify_labels(request, product)


def test_failed_nightly_refresh_restores_pages_and_preserves_sources(tmp_path, monkeypatch):
    from spectypus import pipeline
    from spectypus.reporting import report
    root = tmp_path / 'night'; root.mkdir()
    write_json(root / 'plan.json', {'plan_id': 'frozen'})
    original = {'plan_id': 'frozen', 'records': [{'source': {'spectrum_id': 'a', 'tns_name': '2026abc'}}]}
    write_json(root / 'classification-report-evidence.json', original)
    (root / 'index.html').write_text('original page')
    def failed(output):
        assert report.display_sources(output, [{'spectrum_id': 'a'}]) == [original['records'][0]['source']]
        (output / 'index.html').write_text('incomplete page')
        raise ValueError('render failed')
    monkeypatch.setattr(pipeline, 'summarize_output', failed)
    old_sources = report.display_sources
    with pytest.raises(ValueError, match='render failed'):
        refresh.refresh_nightly(root, tmp_path / 'audit')
    assert (root / 'index.html').read_text() == 'original page'
    assert read_json(root / 'classification-report-evidence.json') == original
    assert report.display_sources is old_sources


def test_atlas_refuses_to_overwrite_its_frozen_source(tmp_path):
    with pytest.raises(ValueError, match='separate new atlas revision'):
        refresh.refresh_atlas(tmp_path, tmp_path, 1)
