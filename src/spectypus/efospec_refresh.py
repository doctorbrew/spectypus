"""Notify an explicitly registered local EFOSpec log; never publish or refit."""
import json
from pathlib import Path
import subprocess


def refresh_local_logs(plan, output):
    roots = set()
    for source in plan.get('spectra', []):
        manifest = source.get('efosc_manifest')
        if not manifest:
            continue
        for parent in Path(manifest).resolve().parents:
            if (parent/'classifications/refresh.json').is_file():
                roots.add(parent)
                break
    if not roots:
        return {'status': 'not_connected'}
    if len(roots) != 1:
        return {'status': 'unavailable', 'reason': 'Refresh requires one observing night at a time.'}
    root = next(iter(roots))
    try:
        registration = json.loads((root/'classifications/refresh.json').read_text())
        if registration.get('schema') != 'efospec-local-refresh/1':
            raise ValueError('unsupported local refresh registration')
        # The initial EFOSpec report registers its own scientific environment.
        # No shell, arbitrary command string, classifier rerun or network action.
        result = subprocess.run([registration['python'], '-m', 'efospec.spectypus_sync',
                                 '--root', str(root), '--campaign', str(Path(output).resolve())],
                                capture_output=True, text=True, timeout=120)
        if result.returncode:
            raise ValueError(result.stderr.strip()[-2000:] or 'EFOSpec refresh failed')
        return json.loads(result.stdout)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        return {'status': 'unavailable', 'reason': str(exc)}
