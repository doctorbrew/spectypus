"""Read EFOSpec's object choices before staging, lookups or engine work.

This contract is intentionally independent of the EFOSpec installation. Choices
belong to one nightly root, not to a reduction hash or a final classification log.
"""
import hashlib
import json
import math
from pathlib import Path
import re

from .io import file_hash, read_json
from .fit_redshift import reviewed_fields, validate_redshift

SCHEMA = 'efospec-spectypus-selection/1'
REDSHIFT_SCHEMA = 'efospec-spectypus-selection/2'
FILENAME = 'spectypus-selection.json'


def load_selection(root):
    root = Path(root).resolve()
    path = root / FILENAME
    if not path.exists():
        return None
    raw = path.read_bytes()
    data = json.loads(raw)
    pointer = read_json(root / 'nightly/current.json')
    if (not isinstance(data, dict) or not isinstance(data.get('schema'), str)
            or data['schema'] not in {SCHEMA, REDSHIFT_SCHEMA}
            or data.get('night') != pointer.get('night')
            or data.get('root_id') != hashlib.sha256(str(root).encode()).hexdigest()
            or not isinstance(data.get('revision'), str)
            or not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', data['revision'])
            or not isinstance(data.get('objects'), list)):
        raise ValueError('Invalid or wrong-night Spectypus fit selection')
    seen = set()
    for row in data['objects']:
        if not isinstance(row, dict):
            raise ValueError('Invalid Spectypus fit selection object')
        name = row.get('object_id')
        if (not isinstance(name, str) or not name or name != name.strip() or name in seen
                or type(row.get('fit')) is not bool or not isinstance(row.get('reason', ''), str)):
            raise ValueError('Invalid or repeated Spectypus fit selection object')
        seen.add(name)
        if row.get('fixed_redshift') is not None:
            if data['schema'] != REDSHIFT_SCHEMA:
                raise ValueError('Redshift inputs require Spectypus selection schema 2')
            validate_redshift(row['fixed_redshift'])
    return {'path': str(path), 'sha256': hashlib.sha256(raw).hexdigest(), 'document': data}


def apply_selections(rows):
    """Return selected rows and an audit, preserving unchanged fit identities.

With a saved selection, unlisted objects are skipped until explicitly selected.
Without one, the existing fit-all behavior remains. Never infer object aliases.
"""
    selections = {}
    included, skipped = [], []
    for row in rows:
        manifest = row.get('efosc_manifest')
        root = next((p for p in Path(manifest).resolve().parents
                     if (p / 'nightly/current.json').is_file()), None) if manifest else None
        if root is not None and root not in selections:
            selections[root] = load_selection(root)
        receipt = selections.get(root)
        data = receipt['document'] if receipt else None
        choice = next((r for r in data['objects'] if r['object_id'] == row['object_id']), None) if data else None
        if data and (choice is None or not choice['fit']):
            skipped.append({'spectrum_id': row['spectrum_id'], 'object_id': row['object_id'],
                            'reason': (choice.get('reason') or 'Skipped by reviewer') if choice else 'Not selected for fitting',
                            'selection_path': str(root / FILENAME)})
        else:
            review = choice.get('fixed_redshift') if choice else None
            if review and review['kind'] == 'user_input':
                # This is an explicitly chosen fit parameter, not adoption of a
                # measured redshift. It may be reused across reductions.
                previous = list(row.get('overridden_redshifts', []))
                if row.get('redshift') not in (None, ''):
                    previous.append({'value': row['redshift'], 'source': row.get('redshift_source', 'manifest')})
                row = {**row, **reviewed_fields(review), 'reviewed_redshift': review,
                       'overridden_redshifts': previous}
            elif review:
                binding = next((b for b in review['spectra']
                                if (root / b['path']).resolve() == Path(row['path']).resolve()
                                and (root / b['manifest']).resolve() == Path(manifest).resolve()), None)
                if (not binding or file_hash(Path(row['path'])) != binding['source_sha256']
                        or file_hash(Path(manifest)) != binding['manifest_sha256']
                        or not Path(row['path']).resolve().is_relative_to(root)
                        or not Path(manifest).resolve().is_relative_to(root)):
                    raise ValueError(f"Redshift review is stale for {row['object_id']}; load and save fitting choices in the updated nightly HTML to reuse it as a chosen input")
                if row.get('redshift') not in (None, '') and not math.isclose(float(row['redshift']), review['value'], rel_tol=0, abs_tol=1e-10):
                    raise ValueError(f"Confirmed HTML redshift conflicts with existing metadata/targets for {row['object_id']}; reconcile the redshift inputs")
                row = {**row, **reviewed_fields(review), 'reviewed_redshift': review}
            included.append(row)
    audit = {'selections': [receipt for receipt in selections.values() if receipt is not None],
             'skipped': skipped}
    return included, audit
