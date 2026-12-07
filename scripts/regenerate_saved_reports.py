#!/usr/bin/env python3
"""Re-render frozen atlas/nightly evidence; never run classifiers or refresh TNS.

Run from the Spectypus checkout in its spectypus environment. Repeating the same
command resumes an atlas only while its renderer/request contract is unchanged.
"""
from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'src'))
from spectypus.io import file_hash, read_json, write_json
from spectypus.reporting.grids import legend_labels


def verify_labels(request, product):
    if product.get('status') != 'ready':
        raise ValueError(f'Plot unavailable: {product.get("reason")}')
    candidates = {m['candidate']['rank']: m['candidate'] for m in request['matches']}
    for panel in product['panels']:
        if panel['status'] == 'rendered':
            expected = list(legend_labels(request, candidates[panel['rank']]))
            if panel['legend_labels'] != expected:
                raise ValueError('Rendered labels disagree with the current presentation contract')


def refresh_nightly(root, audit):
    """Keep frozen display metadata and reviewer identity; roll back pages on failure."""
    from spectypus.pipeline import summarize_output
    from spectypus.reporting import plots, report
    from spectypus.reporting.products import validate_jpg
    audit.mkdir(parents=True, exist_ok=True)
    baseline = audit / 'before'
    if not baseline.exists():
        baseline.mkdir()
        for p in root.iterdir():
            if p.is_file() and p.name != '.writer.lock':
                shutil.copy2(p, baseline / p.name)
        protected = {str(p.relative_to(root)): file_hash(p) for p in root.rglob('*')
                     if p.is_file() and len(p.relative_to(root).parts) > 1
                     and '.plot-cache' not in p.parts}
        write_json(audit / 'protected.json', protected)
    old = read_json(baseline / 'classification-report-evidence.json')
    if read_json(root / 'plan.json')['plan_id'] != old['plan_id']:
        raise ValueError('Nightly plan changed; use a new audit directory')
    protected = read_json(audit / 'protected.json')
    def check_protected():
        for name, sha in protected.items():
            if file_hash(root / name) != sha:
                raise ValueError(f'Protected nightly evidence changed: {name}')
    check_protected()
    frozen_sources = {r['source']['spectrum_id']: r['source'] for r in old['records']}
    def sources(output, rows):
        if {r['spectrum_id'] for r in rows} != set(frozen_sources):
            raise ValueError('Nightly spectrum inventory changed')
        return [dict(frozen_sources[r['spectrum_id']]) for r in rows]
    original_run = plots.subprocess.run
    def cached_only(command, *args, **kwargs):
        if 'prepare' in command:
            raise ValueError('Frozen preparation cache missing: refusing preprocessing')
        return original_run(command, *args, **kwargs)
    # Preserve the current pages too when resuming from an older frozen baseline.
    current = {p.name: p.read_bytes() for p in root.iterdir()
               if p.is_file() and p.name != '.writer.lock'}
    try:
        with patch.object(report, 'display_sources', sources), patch.object(plots.subprocess, 'run', cached_only):
            result = summarize_output(root)
        new = read_json(root / 'classification-report-evidence.json')
        if new['report_identity'] != old['report_identity'] or new['counts'] != old['counts']:
            raise ValueError('Nightly reviewer identity or fit states changed')
        panels = figures = 0
        for row in new['records']:
            before = next(r for r in old['records'] if r['source']['spectrum_id'] == row['source']['spectrum_id'])
            for run in row['runs']:
                prev = next(r for r in before['runs'] if r['execution_id'] == run['execution_id'])
                if run['matches'] != prev['matches']:
                    raise ValueError('Native candidates changed')
                if prev.get('figure', {}).get('status') != 'ready':
                    continue
                figure = run['figure']
                if figure.get('status') != 'ready' or figure.get('browser_export', {}).get('status') != 'ready':
                    raise ValueError('Nightly plot or offline export map unavailable')
                folder = Path(figure['directory'])
                request = json.loads(gzip.decompress((folder / 'request.json.gz').read_bytes()))
                prior = json.loads(gzip.decompress((Path(prev['figure']['directory']) / 'request.json.gz').read_bytes()))
                if request != prior:
                    raise ValueError('Frozen numerical request changed')
                verify_labels(request, figure)
                validate_jpg(folder / figure['jpg'])
                figures += 1
                panels += sum(p['status'] == 'rendered' for p in figure['panels'])
        check_protected()
        write_json(audit / 'validation.json', {'status': 'passed', 'figures': figures,
                   'panels': panels, 'protected_files': len(protected), 'result': result,
                   'reviewer_identity_unchanged': True, 'classifier_runs': 0, 'preprocessing_replays': 0})
    except BaseException:
        for name, data in current.items():
            (root / name).write_bytes(data)
        raise
    print(f'Nightly report verified: {root / "index.html"}', flush=True)


def refresh_atlas(source, output, workers):
    from build_spectral_browser import build, prepare_browser
    from validate_spectral_browser import validate
    if output == source or output.is_relative_to(source):
        raise ValueError('Use a separate new atlas revision, outside the source export')
    before = read_json(source / 'checksums.json')
    if not output.exists():
        prepare_browser(source, output)
        summary = source / 'classification-summary.json'
        if summary.exists():
            if file_hash(summary) != before.get(summary.name):
                raise ValueError('Reviewed summary failed integrity verification')
            shutil.copy2(summary, output / summary.name)
    frozen = read_json(output / 'browser-snapshot.json')
    if frozen.get('presentation_source', {}).get('directory') != str(source):
        raise ValueError('Resume source differs from the frozen source')
    build(SimpleNamespace(output=output, resume=True, workers=workers))
    validation = validate(output)
    after = read_json(output / 'checksums.json')
    for name, sha in before.items():
        if file_hash(source / name) != sha:
            raise ValueError(f'Previous atlas changed: {name}')
        if name.startswith('data/') and after.get(name) != sha:
            raise ValueError(f'Numerical request changed: {name}')
    if read_json(source / 'browser-snapshot.json')['snapshots'] != frozen['snapshots']:
        raise ValueError('Scientific snapshots changed')
    products = read_json(output / 'figure-results.json')
    for path, stem in frozen['jobs']:
        request = json.loads(gzip.decompress(Path(path).read_bytes()))
        verify_labels(request, products[Path(stem).name])
    write_json(output.parent / (output.name + '-validation.json'), {
        'status': 'passed', 'browser_validation': validation,
        'labels_verified': True, 'scientific_snapshots_unchanged': True,
        'classifier_runs': 0, 'preprocessing_replays': 0})
    print(f'Atlas verified: {output / "index.html"}', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--atlas-source', type=Path)
    parser.add_argument('--atlas-output', type=Path)
    parser.add_argument('--nightly-output', type=Path)
    parser.add_argument('--nightly-audit', type=Path)
    parser.add_argument('--workers', type=int, choices=range(1, 9), default=4)
    parser.add_argument('--check-only', action='store_true', help='Check paths/runtime without rendering or writing reports')
    args = parser.parse_args()
    if bool(args.atlas_source) != bool(args.atlas_output):
        parser.error('--atlas-source and --atlas-output are required together')
    if not args.atlas_source and not args.nightly_output:
        parser.error('Select an atlas, a nightly report, or both')
    for executable in ('latex', 'dvipng'):
        if not shutil.which(executable):
            parser.error(f'{executable} is not on PATH')
    import spectypus.plot_style  # Require the canonical plotting dependencies.
    for path, name in [(args.atlas_source, 'checksums.json'), (args.nightly_output, 'classification-report-evidence.json')]:
        if path:
            read_json(path.resolve() / name)
    print(f'Runtime: {sys.executable}\nSpectypus checkout: {REPO}', flush=True)
    if args.check_only:
        print('Input paths and plotting runtime available; no reports changed.')
        return
    if args.nightly_output:
        root = args.nightly_output.resolve()
        audit = args.nightly_audit.resolve() if args.nightly_audit else root.parent / (root.name + '-compact-label-audit')
        if audit == root or audit.is_relative_to(root):
            parser.error('Keep the nightly audit outside the report')
        refresh_nightly(root, audit)
    if args.atlas_source:
        refresh_atlas(args.atlas_source.resolve(), args.atlas_output.resolve(), args.workers)


if __name__ == '__main__':
    main()
