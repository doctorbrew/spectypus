from __future__ import annotations

import sys
from pathlib import Path

import pytest

from spectypus.cli import main
from spectypus.io import file_hash, read_json, write_csv, write_json
from spectypus.night import installation_config


@pytest.fixture
def nightly(tmp_path, monkeypatch, config_factory, fake_engine):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SPECTYPUS_CONFIG", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path / "home"))
    config = config_factory()
    settings = read_json(config)
    settings["engines"]["ngsf"] = {"python": sys.executable, "root": str(tmp_path)}
    write_json(tmp_path / "spectypus.local.json", settings)
    # Use both adapter parsers and real attempt bookkeeping, with synthetic subprocesses.
    from spectypus.adapters import engines
    parameters = tmp_path / "parameters.json"
    write_json(parameters, {})
    monkeypatch.setattr(engines, "fingerprint", lambda name, cfg: {
        "source_sha256": "fake-v1", "bank_sha256": "bank-v1",
        **({"parameters_sha256": file_hash(parameters)} if name == "ngsf" else {})})
    sage_command = engines.build_command
    ngsf_script = tmp_path / "fake_ngsf.py"
    ngsf_script.write_text(
        "import sys\nfrom pathlib import Path\n"
        "Path(sys.argv[1]).write_text('SN,CHI2/dof2,Z,Phase,GALAXY\\nIa/SN-test/epoch,1.23,0.1,5,SB2\\n')\n")

    def command(run, config, directory):
        if run["engine"] == "snid_sage":
            return sage_command(run, config, directory)
        result = directory / "candidates.csv"
        return [sys.executable, str(ngsf_script), str(result)], directory, result

    monkeypatch.setattr(engines, "build_command", command)
    folder = tmp_path / "2026-10-28"
    folder.mkdir()
    (folder / "SN-A.txt").write_text("3000 1\n5000 2\n9000 1\n")
    (folder / "SN-B.txt").write_text("3000 2\n5000 1\n9000 2\n")
    return folder


def test_folder_alone_runs_both_engines_preserves_inputs_and_resumes(nightly):
    original = {p.name: p.read_bytes() for p in nightly.iterdir()}
    # An archived nested spectrum must not become an extra input.
    archived = nightly / "archive"
    archived.mkdir()
    (archived / "old.txt").write_text("invalid old reduction")
    assert main(["night", str(nightly)]) == 0
    output = nightly / "spectypus"
    plan = read_json(output / "plan.json")
    assert {s["object_id"] for s in plan["spectra"]} == {"SN-A", "SN-B"}
    assert all(s["redshift"] is None for s in plan["spectra"])
    assert all(s["wavelength_frame"] == "observer" and s["wavelength_unit"] == "angstrom"
               and "profile" in s["frame_source"] for s in plan["spectra"])
    assert len(plan["runs"]) == 4
    assert {(r["engine"], r["mode"]) for r in plan["runs"]} == {("snid_sage", "free"), ("ngsf", "free")}
    assert plan["config"]["save_fit_curves"] is True
    assert plan["config"]["timeout_seconds"] == 1800
    summary = read_json(output / "summary.json")
    html = (output / "index.html").read_text()
    assert '<h1>2026-10-28</h1>' in html
    assert html.count('class="fit-card"') == 4
    assert 'NGSF · free-z' in html and 'SNID-SAGE · free-z' in html
    assert 'Save log' in html and 'SB2 (unknown)' in html
    assert summary['report']['path'] == str(output / 'index.html')
    assert summary["invocation"]["executed"] == 4
    assert summary["run_counts"]["completed"] == 4
    records = {p: p.read_bytes() for p in (output / "attempts").rglob("record.json")}
    assert main(["night", str(nightly)]) == 0
    resumed = read_json(output / "summary.json")
    assert resumed["invocation"]["executed"] == 0
    assert resumed["invocation"]["reused"] == 4
    assert records == {p: p.read_bytes() for p in (output / "attempts").rglob("record.json")}
    assert plan["plan_id"] == read_json(output / "plan.json")["plan_id"]
    assert len(list((output / ".inputs").glob("*.csv"))) == 1
    assert {p.name: p.read_bytes() for p in nightly.iterdir() if p.is_file()} == original
    assert not list(output.rglob("*.pdf"))


def test_known_redshifts_and_custom_selection(nightly, tmp_path):
    (nightly / "SN-C.asci").write_text("300 1\n500 2\n900 1\n")
    targets = tmp_path / "redshifts.csv"
    write_csv(targets, [{"object_id": "SN-C", "redshift": 0, "redshift_source": "test catalogue"}],
              ["object_id", "redshift", "redshift_source"])
    output = tmp_path / "custom-results"
    assert main(["night", str(nightly), "--pattern", "*.asci", "--unit", "nm",
                 "--frame", "rest", "--targets", str(targets), "--z-min", "0.01",
                 "--z-max", "0.31", "--z-step", "0.05", "--timeout", "20", "--output", str(output), "--plan-only"]) == 0
    plan = read_json(output / "plan.json")
    assert len(plan["spectra"]) == 1
    spectrum = plan["spectra"][0]
    assert spectrum["redshift"] == 0 and spectrum["redshift_source"] == "test catalogue"
    assert spectrum["staging"]["wavelength_scale"] == 10
    assert len(plan["runs"]) == 4
    assert {r["mode"] for r in plan["runs"]} == {"fixed", "free"}
    assert plan["config"]["free_redshift"] == {"min": 0.01, "max": 0.31, "step": 0.05}
    assert plan["config"]["timeout_seconds"] == 20
    assert not (output / "attempts").exists()
    html = (output / "index.html").read_text()
    assert '<h1>2026-10-28</h1>' in html
    assert html.count('class="fit-card"') == 4
    assert 'pending' in html


def test_changed_selection_and_input_keep_previous_evidence(nightly):
    args = ["night", str(nightly)]
    assert main(args) == 0
    output = nightly / "spectypus"
    records = {p: p.read_bytes() for p in (output / "attempts").rglob("record.json")}
    previous = read_json(output / "plan.json")
    (nightly / "SN-B.txt").write_text("3000 4\n5000 8\n9000 3\n")
    (nightly / "SN-C.txt").write_text("3000 2\n5000 9\n9000 6\n")
    assert main(args) == 0
    summary = read_json(output / "summary.json")
    assert summary["invocation"]["executed"] == 4
    assert summary["invocation"]["reused"] == 2
    assert all(p.read_bytes() == content for p, content in records.items())
    assert (output / "plans" / f"{previous['plan_id']}.json").exists()
    assert Path(previous["manifest"]).is_file()
    assert len(list((output / ".inputs").glob("*.csv"))) == 2


def test_max_runs_and_fixed_mode(nightly):
    assert main(["night", str(nightly), "--max-runs", "1"]) == 0
    output = nightly / "spectypus"
    assert read_json(output / "summary.json")["invocation"]["executed"] == 1
    assert main(["night", str(nightly), "--mode", "fixed"]) == 1
    plan = read_json(output / "plan.json")
    assert all(r["blocked_reason"] == "fixed mode requires a known redshift" for r in plan["runs"])


@pytest.mark.parametrize("options", [["--pattern", "*.missing"], ["--pattern", "**/*.txt"],
                                  ["--z-step", "0"], ["--z-max", "nan"], ["--max-runs", "0"],
                                  ["--timeout", "0"], ["--timeout", "nan"]])
def test_invalid_options_make_no_output(nightly, options):
    assert main(["night", str(nightly), *options]) == 2
    assert not (nightly / "spectypus").exists()


def test_malformed_spectrum_is_blocked_without_modification(nightly):
    bad = nightly / "SN-A.txt"
    bad.write_text("3000 nan\n5000 1\n9000 2\n")
    assert main(["night", str(nightly), "--nonfinite", "reject"]) == 1
    plan = read_json(nightly / "spectypus" / "plan.json")
    assert "nonfinite" in next(s for s in plan["spectra"] if s["object_id"] == "SN-A")["blocked_reason"]
    assert "nan" in bad.read_text()


def test_configuration_selection_and_missing_setup(nightly, tmp_path, monkeypatch, capsys):
    local = tmp_path / "spectypus.local.json"
    user = Path.home() / ".config/spectypus/config.json"
    write_json(user, read_json(local))
    assert installation_config() == local
    assert installation_config(user) == user
    monkeypatch.setenv("SPECTYPUS_CONFIG", str(user))
    assert installation_config() == user
    assert installation_config(local) == local
    monkeypatch.setenv("SPECTYPUS_CONFIG", str(tmp_path / "missing.json"))
    assert main(["night", str(nightly)]) == 2
    assert "One-time setup" in capsys.readouterr().err
    assert not (nightly / "spectypus").exists()
    monkeypatch.delenv("SPECTYPUS_CONFIG")
    local.unlink()
    assert installation_config() == user
    assert main(["night", str(nightly), "--plan-only"]) == 0


def test_auto_manifest_tampering_is_not_silently_overwritten(nightly):
    assert main(["night", str(nightly), "--plan-only"]) == 0
    manifest = next((nightly / "spectypus/.inputs").glob("*.csv"))
    manifest.write_text("modified evidence")
    assert main(["night", str(nightly)]) == 2
    assert manifest.read_text() == "modified evidence"


def test_colliding_filename_labels_and_input_output_overlap_are_rejected(nightly):
    (nightly / "SN-A.asci").write_text("3000 2\n5000 3\n9000 4\n")
    assert main(["night", str(nightly), "--pattern", "*"]) == 2
    assert main(["night", str(nightly), "--output", str(nightly)]) == 2
    assert not (nightly / "spectypus").exists()


def test_default_accepts_asci_and_masks_only_the_affected_spectrum(nightly):
    path = nightly / 'SN-A.txt'
    path.unlink()
    path = nightly / 'SN-A.asci'
    path.write_text('3000 nan\n4000 -1\n5000 nan\n6000 3\n9000 2\n')
    before = path.read_bytes()
    assert main(['night', str(nightly)]) == 0
    output = nightly / 'spectypus'
    plan = read_json(output / 'plan.json')
    affected = next(s for s in plan['spectra'] if s['object_id'] == 'SN-A')
    assert [s['line'] for s in affected['staging']['excluded_samples']] == [1, 3]
    for run in plan['runs']:
        assert bool(run.get('input_mask_windows')) == (run['object_id'] == 'SN-A')
    assert path.read_bytes() == before
    assert main(['night', str(nightly)]) == 0
    assert read_json(output / 'summary.json')['invocation']['reused'] == 4


def make_efosc_output(folder):
    reduction = folder / 'nightly' / 'revision-1' / 'reduction'
    products = reduction / 'products'
    products.mkdir(parents=True)
    science = products / 'tSN2026test_001_f.asci'
    science.write_text('3000 nan\n4000 1\n5000 2\n9000 3\n')
    standard = products / 'tstandard_f.asci'
    standard.write_text('3000 3\n5000 2\n9000 1\n')
    rows = [{'role': role, 'object': name, 'product': str(p.with_suffix('.fits')),
             'reference_frame': 'topocentric', 'output_wavelength_medium': 'air',
             'status': 'EXPERIMENTAL', 'date_obs': '2026-10-29T01:00:00'}
            for role, name, p in [('science', 'SN2026test', science), ('standard_candidate', 'L745a', standard)]]
    write_json(reduction / 'run.json', {'schema_version': 1, 'method': 'native_raw_calibration_daily_standards',
               'night': folder.name, 'execution_status': 'partial', 'results': rows})
    write_json(folder / 'nightly/current.json', {'night': folder.name, 'revision': 'revision-1'})
    return reduction


@pytest.mark.parametrize('location', ['night', 'revision', 'reduction', 'products'])
def test_efosc_science_selection_metadata_and_no_archive_scan(nightly, location):
    reduction = make_efosc_output(nightly)
    inputs = {'night': nightly, 'revision': reduction.parent, 'reduction': reduction,
              'products': reduction / 'products'}[location]
    assert main(['night', str(inputs), '--plan-only']) == 0
    plan = read_json(inputs / 'spectypus/plan.json')
    assert len(plan['spectra']) == 1
    row = plan['spectra'][0]
    assert row['object_id'] == 'SN2026test' and row['batch'] == nightly.name
    assert float(row['mjd']) == pytest.approx(61342 + 1/24)
    assert row['wavelength_medium'] == 'air' and row['reduction_status'] == 'EXPERIMENTAL'
    assert row['efosc_manifest_sha256'] == file_hash(reduction / 'run.json')
    assert row['staging']['samples'] == 3 and not row['blocked_reason']
    assert not (inputs / 'spectypus/attempts').exists()


def test_efosc_convention_conflict_and_stale_product_fail_before_fitting(nightly):
    reduction = make_efosc_output(nightly)
    assert main(['night', str(nightly), '--unit', 'nm']) == 2
    (reduction / 'products/tSN2026test_001_f.asci').unlink()
    assert main(['night', str(nightly)]) == 2
    assert not (nightly / 'spectypus').exists()


def test_efosc_invalid_pointer_never_falls_back_to_flat_files(nightly):
    make_efosc_output(nightly)
    write_json(nightly / 'nightly/current.json', {'night': nightly.name, 'revision': '../../elsewhere'})
    assert main(['night', str(nightly)]) == 2
    assert not (nightly / 'spectypus').exists()


def test_efosc_reviewed_host_metadata_supplies_fixed_z_and_rejects_stale_revision(nightly):
    reduction = make_efosc_output(nightly)
    spectrum = reduction / 'products/tSN2026test_001_f.asci'
    metadata = {'schema': 'efospec-typing-metadata/1', 'night': nightly.name,
                'reduction_manifest_sha256': file_hash(reduction / 'run.json'), 'spectra': [{
                    'object_id': 'SN2026test', 'path': 'products/' + spectrum.name, 'source_sha256': file_hash(spectrum),
                    'host_name': 'UGC 123', 'host_redshift': .03456, 'host_status': 'accepted',
                    'host_source': 'reviewed NED cross-match', 'adopted_redshift': .03456,
                    'adopted_redshift_kind': 'host_catalogue', 'redshift_status': 'accepted',
                    'adopted_redshift_source': 'reviewed NED cross-match'}]}
    write_json(reduction / 'typing-metadata.json', metadata)
    assert main(['night', str(nightly), '--plan-only']) == 0
    output = nightly / 'spectypus'
    plan = read_json(output / 'plan.json')
    assert plan['spectra'][0]['redshift'] == .03456
    assert {(r['engine'], r['mode']) for r in plan['runs']} == {
        ('ngsf', 'free'), ('ngsf', 'fixed'), ('snid_sage', 'free'), ('snid_sage', 'fixed')}
    assert 'UGC 123 (z=0.035)' in (output / 'index.html').read_text()
    from spectypus.reporting.metadata import display_sources
    metadata['spectra'][0].update(host_redshift=.04, adopted_redshift=.04)
    write_json(reduction / 'typing-metadata.json', metadata)
    shown = display_sources(output, plan['spectra'])[0]
    assert shown['host_redshift'] == .04 and shown['redshift'] == .03456
    assert read_json(output / 'plan.json') == plan
    metadata['reduction_manifest_sha256'] = 'stale'
    write_json(reduction / 'typing-metadata.json', metadata)
    assert main(['night', str(nightly), '--plan-only']) == 2
    assert read_json(output / 'plan.json') == plan


def test_efosc_candidate_host_is_not_adopted(nightly):
    from spectypus.efosc import typing_metadata
    reduction = make_efosc_output(nightly)
    source = reduction / 'products/tSN2026test_001_f.asci'
    metadata = {'schema': 'efospec-typing-metadata/1', 'night': nightly.name,
                'reduction_manifest_sha256': file_hash(reduction / 'run.json'), 'spectra': [{
                    'object_id': 'SN2026test', 'path': 'products/' + source.name, 'source_sha256': file_hash(source),
                    'host_name': 'nearby galaxy', 'host_redshift': .1, 'host_status': 'candidate'}]}
    write_json(reduction / 'typing-metadata.json', metadata)
    fields = typing_metadata(reduction / 'run.json', metadata['reduction_manifest_sha256'])[str(source)]
    assert 'redshift' not in fields and 'host_redshift' not in fields and 'host_name' not in fields
    metadata['spectra'][0].update(adopted_redshift=.1, redshift_status='accepted',
                                  adopted_redshift_kind='host_catalogue', adopted_redshift_source='candidate only')
    write_json(reduction / 'typing-metadata.json', metadata)
    with pytest.raises(ValueError, match='disagrees'):
        typing_metadata(reduction / 'run.json', metadata['reduction_manifest_sha256'])


def test_efospec_root_combines_only_displayed_science_and_checks_hashes(tmp_path):
    from spectypus.efosc import science_exports
    root=tmp_path/'2026-12-03'/'efospec'
    current=root/'nightly/new/reduction';previous=root/'nightly/old/reduction'
    groups=[]
    for folder,name in [(current,'ATnew'),(previous,'ATold')]:
        (folder/'products').mkdir(parents=True)
        raw=folder/'raw.fits';raw.write_bytes(name.encode())
        product=folder/'products'/f'{name}.fits';product.write_bytes(b'fits')
        product.with_suffix('.asci').write_text('4000 1\n5000 2\n')
        row=dict(raw=str(raw),raw_sha256=file_hash(raw),role='science',object=name,
                 product=str(product),reference_frame='topocentric',output_wavelength_medium='air')
        # An older success outside the saved selection must not be resurrected.
        excluded=dict(row,raw=str(folder/'unselected.fits'),object='do-not-use',product='missing.fits')
        write_json(folder/'run.json',dict(schema_version=1,night='2026-12-03',
            method='native_raw_calibration_daily_standards',results=[row,excluded]))
        groups.append(dict(folder=str(folder.relative_to(root)),manifest_sha256=file_hash(folder/'run.json'),
            results=[str(raw)],product_sha256={str(p):file_hash(p) for p in (product,product.with_suffix('.asci'))}))
    write_json(root/'nightly/current.json',dict(night='2026-12-03',revision='new'))
    write_json(current.parent/'report-products.json',dict(parent_sha256=file_hash(current/'run.json'),groups=groups))
    assert [r['object_id'] for r in science_exports(root)]==['ATnew','ATold']
    assert [r['object_id'] for r in science_exports(root,'ATold*')]==['ATold']
    product=previous/'products/ATold.asci';product.write_text('changed')
    with pytest.raises(ValueError,match='spectrum changed'):
        science_exports(root)


def save_fit_selection(root, objects, revision='review-1'):
    import hashlib
    document = dict(schema='efospec-spectypus-selection/1', night=root.name,
                    root_id=hashlib.sha256(str(root.resolve()).encode()).hexdigest(),
                    revision=revision, objects=objects)
    write_json(root/'spectypus-selection.json', document)
    return document


def test_saved_skip_prevents_staging_lookups_and_engine_work_even_for_direct_revision(nightly, monkeypatch):
    reduction = make_efosc_output(nightly)
    document = save_fit_selection(nightly, [dict(object_id='SN2026test', fit=False, reason='private')])
    from spectypus import pipeline
    from spectypus.reporting import metadata
    def forbidden(*args, **kwargs):
        raise AssertionError('Skipped object must not reach scientific staging, lookups or engines')
    monkeypatch.setattr(pipeline.engines, 'fingerprint', forbidden)
    monkeypatch.setattr(pipeline, 'execute_one', forbidden)
    monkeypatch.setattr(metadata, 'fetch_tns', forbidden)
    from spectypus import manifest
    monkeypatch.setattr(manifest, 'spectrum_data', forbidden)
    assert main(['night', str(reduction)]) == 0
    output = reduction/'spectypus'
    plan = read_json(output/'plan.json')
    assert plan['spectra'] == [] and plan['runs'] == []
    assert plan['fit_selection']['selections'][0]['document'] == document
    assert plan['fit_selection']['skipped'][0]['reason'] == 'private'
    assert read_json(output/'summary.json')['invocation']['executed'] == 0
    assert not (output/'attempts').exists()
    assert '1 spectra skipped by saved fitting choices.' in (output/'index.html').read_text()
    assert '<h1>2026-10-28</h1>' in (output/'index.html').read_text()
    assert main(['summarize', '--output', str(output)]) == 0
    assert read_json(output/'summary.json')['fit_selection'] == plan['fit_selection']


def test_selection_changes_reuse_unchanged_fits_and_skip_new_objects(nightly, monkeypatch):
    reduction = make_efosc_output(nightly)
    assert main(['night', str(nightly)]) == 0
    output = nightly/'spectypus'
    previous = {p: p.read_bytes() for p in (output/'attempts').rglob('record.json')}
    # Opt in to the already fitted object. The selection receipt must not change
    # its scientific fit identity or cause a refit.
    save_fit_selection(nightly, [dict(object_id='SN2026test', fit=True)])
    assert main(['night', str(nightly)]) == 0
    assert read_json(output/'summary.json')['invocation']['reused'] == 2
    run = read_json(reduction/'run.json')
    new = reduction/'products/new.asci'
    new.write_text('4000 1\n5000 2\n9000 1\n')
    run['results'].append({**run['results'][0], 'object': 'ATnew', 'product': str(new.with_suffix('.fits'))})
    write_json(reduction/'run.json', run)
    assert main(['night', str(nightly), '--plan-only']) == 0
    plan = read_json(output/'plan.json')
    assert [s['object_id'] for s in plan['spectra']] == ['SN2026test']
    assert plan['fit_selection']['skipped'][0]['object_id'] == 'ATnew'
    assert all(p.read_bytes() == value for p, value in previous.items())


def test_object_skip_survives_new_reduction_and_blocks_changed_spectrum(nightly):
    import shutil
    old = make_efosc_output(nightly)
    save_fit_selection(nightly, [dict(object_id='SN2026test', fit=False, reason='private')])
    new = old.parent.parent/'revision-2/reduction'
    shutil.copytree(old, new)
    run = read_json(new/'run.json')
    for row in run['results']:
        row['product'] = str(new/'products'/Path(row['product']).name)
    new.joinpath('products/tSN2026test_001_f.asci').write_text('4000 9\n5000 8\n9000 3\n')
    write_json(new/'run.json', run)
    write_json(nightly/'nightly/current.json', dict(night=nightly.name, revision='revision-2'))
    assert main(['night', str(nightly), '--plan-only']) == 0
    plan = read_json(nightly/'spectypus/plan.json')
    assert not plan['runs']
    assert plan['fit_selection']['skipped'][0]['object_id'] == 'SN2026test'


@pytest.mark.parametrize('bad', ['night', 'root', 'boolean', 'duplicate', 'schema'])
def test_invalid_fit_selection_fails_before_any_plan_or_attempt(nightly, bad):
    make_efosc_output(nightly)
    document = save_fit_selection(nightly, [dict(object_id='SN2026test', fit=False)])
    if bad == 'night': document['night'] = '2026-10-29'
    if bad == 'root': document['root_id'] = 'wrong'
    if bad == 'boolean': document['objects'][0]['fit'] = 'false'
    if bad == 'duplicate': document['objects'] *= 2
    if bad == 'schema': document['schema'] = 'unknown'
    write_json(nightly/'spectypus-selection.json', document)
    assert main(['night', str(nightly)]) == 2
    assert not (nightly/'spectypus/plan.json').exists()
    assert not (nightly/'spectypus/attempts').exists()


def confirmed_redshift(root, reduction, *, value=.02345, kind='narrow_lines'):
    spectrum = reduction/'products/tSN2026test_001_f.asci'
    review = dict(value=value, kind=kind, source='Reviewed measurement record', confirmed=True,
                  reviewer='Test observer', reviewed_at='2026-12-09T12:00:00Z',
                  spectra=[dict(path=spectrum.relative_to(root).as_posix(), source_sha256=file_hash(spectrum),
                                manifest=(reduction/'run.json').relative_to(root).as_posix(),
                                manifest_sha256=file_hash(reduction/'run.json'))])
    if kind in {'host_catalogue', 'host_lines'}:
        review.update(host_name='Test host', host_confirmed=True)
    return review


def save_redshift_selection(root, review, *, fit=True):
    data = save_fit_selection(root, [dict(object_id='SN2026test', fit=fit, fixed_redshift=review)])
    data['schema'] = 'efospec-spectypus-selection/2'
    write_json(root/'spectypus-selection.json', data)
    return data


@pytest.mark.parametrize('kind,value', [('narrow_lines', 0), ('host_lines', .023456789),
                                      ('host_catalogue', .023456789), ('transient_spectral', .2)])
def test_html_confirmed_redshift_supplies_fixed_only_fits_and_sourced_report(nightly, kind, value):
    from spectypus.reporting.metadata import display_sources
    from spectypus.reporting.redshifts import supplied_redshift
    reduction = make_efosc_output(nightly)
    review = confirmed_redshift(nightly, reduction, value=value, kind=kind)
    review.update(uncertainty=.0001, reference_frame='heliocentric', method='Recorded method')
    save_redshift_selection(nightly, review)
    assert main(['night', str(nightly), '--mode', 'auto', '--plan-only']) == 0
    output = nightly/'spectypus'
    plan = read_json(output/'plan.json')
    assert len(plan['runs']) == 2 and {r['mode'] for r in plan['runs']} == {'fixed'}
    source = plan['spectra'][0]
    assert source['redshift'] == value and source['reviewed_redshift'] == review
    assert source['redshift_kind'] == kind and source['redshift_uncertainty'] == .0001
    displayed = display_sources(output, [source])[0]
    evidence = supplied_redshift(displayed)
    assert evidence['value'] == value and evidence['source'] == review['source']
    if kind.startswith('host_'):
        assert displayed['host_name'] == 'Test host' and displayed['host_redshift'] == value
    else:
        assert not displayed.get('host_redshift')
    # Choices elsewhere in the saved document do not invalidate this fit input.
    before = [r['execution_id'] for r in plan['runs']]
    data = read_json(nightly/'spectypus-selection.json')
    data['revision'] = 'next-review'
    data['objects'].append(dict(object_id='Other', fit=False, reason='private'))
    write_json(nightly/'spectypus-selection.json', data)
    assert main(['night', str(nightly), '--mode', 'auto', '--plan-only']) == 0
    assert before == [r['execution_id'] for r in read_json(output/'plan.json')['runs']]


@pytest.mark.parametrize('change', [dict(value=True), dict(value=-.01), dict(value='0.03'),
    dict(confirmed=False), dict(source=''), dict(reviewer=''), dict(reviewed_at='2026-12-09'),
    dict(kind='host_catalogue'), dict(kind=[]), dict(spectra=[]), dict(uncertainty=-1)])
def test_invalid_or_unconfirmed_html_redshift_never_runs(nightly, change):
    reduction = make_efosc_output(nightly)
    review = confirmed_redshift(nightly, reduction)
    review.update(change)
    save_redshift_selection(nightly, review)
    assert main(['night', str(nightly)]) == 2
    assert not (nightly/'spectypus/attempts').exists()


@pytest.mark.parametrize('changed_file', ['spectrum', 'manifest'])
def test_changed_reduction_requires_redshift_reconfirmation_but_keeps_skips(nightly, changed_file):
    reduction = make_efosc_output(nightly)
    review = confirmed_redshift(nightly, reduction)
    save_redshift_selection(nightly, review)
    path = reduction/('products/tSN2026test_001_f.asci' if changed_file == 'spectrum' else 'run.json')
    path.write_text(path.read_text()+'\n')
    assert main(['night', str(nightly), '--mode', 'auto']) == 2
    assert not (nightly/'spectypus/attempts').exists()
    # A skipped object has no redshift input to validate against changed science.
    save_redshift_selection(nightly, review, fit=False)
    assert main(['night', str(nightly), '--mode', 'auto']) == 0
    assert not read_json(nightly/'spectypus/plan.json')['runs']


def test_confirmed_html_redshift_conflict_with_targets_requires_reconciliation(nightly):
    reduction = make_efosc_output(nightly)
    save_redshift_selection(nightly, confirmed_redshift(nightly, reduction))
    targets = nightly/'targets.csv'
    write_csv(targets, [dict(object_id='SN2026test', redshift=.1, redshift_source='Other reference')],
              ['object_id', 'redshift', 'redshift_source'])
    assert main(['night', str(nightly), '--targets', str(targets)]) == 2
    assert not (nightly/'spectypus/attempts').exists()


def test_user_chosen_z_needs_no_measurement_review_and_overrides_targets(nightly):
    reduction = make_efosc_output(nightly)
    save_redshift_selection(nightly, dict(value=.035, kind='user_input'))
    targets = nightly/'targets.csv'
    write_csv(targets, [dict(object_id='SN2026test', redshift=.1, redshift_source='Other reference')],
              ['object_id', 'redshift', 'redshift_source'])
    assert main(['night', str(nightly), '--targets', str(targets), '--mode', 'auto', '--plan-only']) == 0
    plan = read_json(nightly/'spectypus/plan.json')
    assert {r['mode'] for r in plan['runs']} == {'fixed'}
    assert all(r['redshift'] == .035 for r in plan['runs'])
    assert plan['spectra'][0]['overridden_redshifts'][-1]['value'] == .1
    from spectypus.reporting.redshifts import supplied_redshift
    evidence = supplied_redshift(plan['spectra'][0])
    assert evidence['kind'] == 'user_input' and 'chosen input' in evidence['display']
    assert not plan['spectra'][0].get('host_redshift')
    # The chosen parameter survives updated science without becoming a measurement.
    source = reduction/'products/tSN2026test_001_f.asci'
    source.write_text(source.read_text()+'\n')
    manifest = reduction/'run.json'
    manifest.write_text(manifest.read_text()+'\n')
    assert main(['night', str(nightly), '--targets', str(targets), '--mode', 'auto', '--plan-only']) == 0
    refreshed = read_json(nightly/'spectypus/plan.json')
    assert {r['mode'] for r in refreshed['runs']} == {'fixed'}
    assert all(r['redshift'] == .035 for r in refreshed['runs'])
