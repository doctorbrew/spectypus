import json
from types import SimpleNamespace

from spectypus.efospec_refresh import refresh_local_logs


def test_no_connection_does_not_execute(monkeypatch, tmp_path):
    def forbidden(*args, **kwargs):
        raise AssertionError('No subprocess without a registered log')
    monkeypatch.setattr('spectypus.efospec_refresh.subprocess.run', forbidden)
    assert refresh_local_logs({'spectra': []}, tmp_path)['status'] == 'not_connected'


def test_registered_local_completion_and_failure(monkeypatch, tmp_path):
    root = tmp_path/'night'
    config = root/'classifications/refresh.json'
    config.parent.mkdir(parents=True)
    config.write_text(json.dumps({'schema': 'efospec-local-refresh/1', 'python': '/chosen/python'}))
    plan = {'spectra': [{'efosc_manifest': str(root/'reduction/run.json')}]}
    calls = []
    def run(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=0, stdout='{"status":"updated"}')
    monkeypatch.setattr('spectypus.efospec_refresh.subprocess.run', run)
    assert refresh_local_logs(plan, tmp_path/'campaign')['status'] == 'updated'
    assert calls[0][:3] == ['/chosen/python', '-m', 'efospec.spectypus_sync']
    assert calls[0][3:] == ['--root', str(root), '--campaign', str(tmp_path/'campaign')]
    def broken(*args, **kwargs):
        raise OSError('missing EFOSpec environment')
    monkeypatch.setattr('spectypus.efospec_refresh.subprocess.run', broken)
    assert refresh_local_logs(plan, tmp_path)['status'] == 'unavailable'


def test_completion_hook_runs_after_saved_work_not_planning(source_factory, manifest_factory, config_factory, fake_engine, tmp_path, monkeypatch):
    from spectypus.pipeline import run_batch, summarize_output
    calls = []
    def refresh(plan, output):
        assert (output/'summary.json').is_file()
        calls.append(output)
        return {'status': 'updated'}
    monkeypatch.setattr('spectypus.efospec_refresh.refresh_local_logs', refresh)
    manifest = manifest_factory([source_factory()])
    config = config_factory()
    out = tmp_path/'campaign'
    run_batch(manifest, config, out, execute=False)
    assert not calls
    run_batch(manifest, config, out)
    assert calls == [out]
    summarize_output(out)
    assert calls == [out, out]
