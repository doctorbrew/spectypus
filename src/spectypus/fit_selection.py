"""Read EFOSpec's object choices before staging, lookups or engine work.

This contract is intentionally independent of the EFOSpec installation. Choices
belong to one nightly root, not to a reduction hash or a final classification log.
"""
import hashlib
import json
from pathlib import Path
import re

from .io import read_json

SCHEMA = 'efospec-spectypus-selection/1'
FILENAME = 'spectypus-selection.json'


def load_selection(root):
    root = Path(root).resolve()
    path = root / FILENAME
    if not path.exists():
        return None
    raw = path.read_bytes()
    data = json.loads(raw)
    pointer = read_json(root / 'nightly/current.json')
    if (not isinstance(data, dict) or data.get('schema') != SCHEMA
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
            included.append(row)
    audit = {'selections': [receipt for receipt in selections.values() if receipt is not None],
             'skipped': skipped}
    return included, audit
