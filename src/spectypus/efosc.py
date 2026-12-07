"""Read saved EFOSpec science exports without importing or running its reducer."""
from __future__ import annotations

from datetime import datetime, timezone
from fnmatch import fnmatchcase
from pathlib import Path

from .io import file_hash, read_json
from .phases import number

FLUX_UNIT = 'erg s^-1 cm^-2 Angstrom^-1'
UNIT_SOURCE = 'EFOSpec native_raw_calibration_daily_standards ASCII export: Angstrom'


def typing_metadata(manifest: Path, expected_hash: str) -> dict:
    """Optional, revision-bound metadata produced by EFOSpec; no HTML scraping."""
    path = manifest.parent / 'typing-metadata.json'
    if not path.exists():
        return {}
    metadata = read_json(path)
    if (metadata.get('schema') != 'efospec-typing-metadata/1'
            or metadata.get('reduction_manifest_sha256') != expected_hash
            or file_hash(manifest) != expected_hash or metadata.get('night') != read_json(manifest).get('night')):
        raise ValueError('EFOSpec typing metadata belongs to a different reduction')
    result = {}
    for item in metadata['spectra']:
        spectrum = (manifest.parent / item['path']).resolve()
        if not spectrum.is_relative_to(manifest.parent.resolve()) or file_hash(spectrum) != item['source_sha256']:
            raise ValueError('EFOSpec typing metadata spectrum hash/path mismatch')
        if str(spectrum) in result:
            raise ValueError('Repeated EFOSpec typing metadata spectrum')
        fields = {k: item[k] for k in ('object_id', 'tns_name', 'discovery_mjd', 'discovery_source',
                                     'discovery_survey', 'instrument', 'spectrum_url') if k in item}
        if item.get('host_status') == 'accepted':
            if not item.get('host_name') or not item.get('host_source'):
                raise ValueError('Accepted host needs a name and sourced cross-match')
            fields.update({k: item[k] for k in ('host_name', 'host_redshift', 'host_source', 'host_status',
                          'host_redshift_kind', 'host_redshift_uncertainty', 'host_redshift_method',
                          'host_reference_frame') if k in item})
        adopted = number(item.get('adopted_redshift'))
        if isinstance(item.get('adopted_redshift'), bool) or (item.get('adopted_redshift') not in (None, '') and (adopted is None or adopted < 0)):
            raise ValueError('Adopted redshift must be finite and nonnegative')
        if adopted is not None:
            kind = item.get('adopted_redshift_kind')
            if (kind not in {'host_catalogue', 'host_lines', 'narrow_lines', 'transient_spectral'}
                    or item.get('redshift_status') != 'accepted' or not item.get('adopted_redshift_source')):
                raise ValueError('Adopted redshift needs accepted status, kind and provenance')
            if kind in {'host_catalogue', 'host_lines'} and (item.get('host_status') != 'accepted' or
                                           number(item.get('host_redshift')) != adopted):
                raise ValueError('Adopted host redshift disagrees with accepted host cross-match')
            fields.update(redshift=adopted, redshift_source=item['adopted_redshift_source'], redshift_kind=kind)
            fields.update({k: v for k, v in item.items() if k.startswith('adopted_redshift') or k == 'redshift_status'})
            for suffix in ('uncertainty', 'reference_frame', 'method'):
                value = item.get('adopted_redshift_' + suffix)
                if suffix == 'uncertainty' and value is not None and (isinstance(value, bool) or number(value) is None or number(value) < 0):
                    raise ValueError('Adopted redshift uncertainty must be finite and nonnegative')
                if value is not None:
                    fields['redshift_' + suffix] = value
            if kind == 'narrow_lines':
                fields.update(narrow_line_redshift=adopted, narrow_line_redshift_source=item['adopted_redshift_source'])
        fields['efosc_typing_metadata'] = {'path': str(path), 'sha256': file_hash(path), 'record': item}
        result[str(spectrum)] = fields
    return result


def _nightly_exports(folder, revision, night, pattern):
    snapshot = read_json(revision/'report-products.json')
    if snapshot.get('parent_sha256') != file_hash(revision/'reduction/run.json'):
        raise ValueError('EFOSpec displayed selection parent changed')
    rows, seen = [], set()
    for group in snapshot['groups']:
        source = (folder/group['folder']).resolve()
        if not source.is_relative_to(folder.resolve()):
            raise ValueError('EFOSpec retained reduction outside nightly root')
        manifest = source/'run.json'
        if file_hash(manifest) != group['manifest_sha256']:
            raise ValueError('EFOSpec retained reduction manifest changed')
        run = read_json(manifest)
        if run.get('night') != night:
            raise ValueError('EFOSpec retained reduction belongs to another night')
        selected = set(group.get('results', []))
        eligible = [r for r in run.get('results', []) if r.get('raw') in selected
                    and r.get('role') == 'science']
        if not eligible:
            continue
        for record in eligible:
            raw = record['raw']
            if raw in seen:
                raise ValueError('Duplicate raw exposure in EFOSpec displayed selection')
            seen.add(raw)
            if not record.get('raw_sha256') or file_hash(Path(raw)) != record['raw_sha256']:
                raise ValueError('EFOSpec selected raw exposure changed')
            product = Path(record['product'])
            product = product if product.is_absolute() else source/product
            for path in (product, product.with_suffix('.asci')):
                if not path.resolve().is_relative_to(source):
                    raise ValueError('EFOSpec selected product outside its reduction')
                expected = group.get('product_sha256', {}).get(str(path))
                if not expected or file_hash(path) != expected:
                    raise ValueError('EFOSpec selected spectrum changed or lacks checksum')
        rows.extend(science_exports(source, pattern, _selected_raws=selected))
    if not rows:
        raise ValueError('no exported EFOSpec science spectra match this selection')
    if len({r['spectrum_id'] for r in rows}) != len(rows):
        raise ValueError('duplicate spectrum identities in EFOSpec displayed selection')
    return sorted(rows, key=lambda row: row['spectrum_id'])


def science_exports(folder: Path, pattern: str | None = None, *, _selected_raws=None) -> list[dict] | None:
    """Recognize a nightly root, processing revision, reduction or products folder.

    Nightly roots use the hash-verified displayed selection across revisions.
    Direct revision paths select only that revision; raw folders are not outputs.
    """
    pointer = folder / "nightly" / "current.json"
    if pointer.is_file():
        selection = read_json(pointer)
        revision = (pointer.parent / selection["revision"]).resolve()
        night = folder.parent.name if folder.name in {"efospec", "efosc"} else folder.name
        if revision.parent != pointer.parent.resolve() or selection.get("night") != night:
            raise ValueError("invalid EFOSpec nightly revision pointer")
        manifest = revision / "reduction" / "run.json"
        if not manifest.is_file():
            raise ValueError(f"selected EFOSpec revision has no reduction manifest: {manifest}")
        if (revision/"report-products.json").is_file():
            return _nightly_exports(folder, revision, night, pattern)
    else:
        candidates = [folder / "run.json", folder / "reduction" / "run.json"]
        if folder.name == "products":
            candidates.insert(0, folder.parent / "run.json")
        manifest = next((p for p in candidates if p.is_file()), None)
        if manifest is None:
            return None
    run = read_json(manifest)
    if run.get("schema_version") != 1 or run.get("method") != "native_raw_calibration_daily_standards":
        raise ValueError(f"unsupported EFOSpec reduction manifest: {manifest}")
    if pointer.is_file() and run.get("night") != selection["night"]:
        raise ValueError("EFOSpec run and nightly pointer disagree on observing date")
    source_hash = file_hash(manifest)
    annotations = typing_metadata(manifest, source_hash)
    rows = []
    for record in run["results"]:
        if _selected_raws is not None and record.get("raw") not in _selected_raws:
            continue
        if record.get("role") != "science":
            continue
        if record.get("status") == "PROVISIONAL" or record.get("wavelength_validated") is False:
            raise ValueError("unvalidated provisional EFOSpec wavelengths require a separately reviewed input")
        product = Path(record["product"]).expanduser()
        if not product.is_absolute():
            product = manifest.parent / product
        path = product.with_suffix(".asci").resolve()
        if not path.is_relative_to(manifest.parent.resolve()):
            raise ValueError(f"EFOSpec product is outside its reduction: {path}")
        if pattern is not None and not fnmatchcase(path.name, pattern):
            continue
        if not path.is_file():
            raise ValueError(f"missing EFOSpec ASCII counterpart: {path}")
        if record.get("reference_frame") != "topocentric" or record.get("output_wavelength_medium") != "air":
            raise ValueError("unsupported EFOSpec wavelength convention; explicit reviewed manifest required")
        name = str(record.get("object", "")).strip()
        if not name:
            raise ValueError(f"EFOSpec science product lacks object identity: {path}")
        row = {"spectrum_id": path.name, "object_id": name, "path": str(path),
               "wavelength_frame": "observer", "wavelength_unit": "angstrom", "batch": run["night"],
               "object_id_source": "EFOSpec run object", "frame_source": "EFOSpec run reference_frame=topocentric",
               "unit_source": UNIT_SOURCE,
               "flux_unit": FLUX_UNIT, "flux_unit_source": 'EFOSpec native_raw_calibration_daily_standards export contract',
               "wavelength_medium": "air", "reduction_status": record.get("status", ""),
               "reduction_execution_status": run.get("execution_status", ""),
               "efosc_manifest": str(manifest), "efosc_manifest_sha256": source_hash}
        if record.get("date_obs"):
            stamp = datetime.fromisoformat(record["date_obs"].replace("Z", "+00:00"))
            stamp = stamp.replace(tzinfo=timezone.utc) if stamp.tzinfo is None else stamp
            row["mjd"] = stamp.timestamp() / 86400 + 40587
        metadata = annotations.get(str(path), {})
        if metadata and metadata['object_id'] != name:
            raise ValueError('EFOSpec typing metadata object identity mismatch')
        row.update(metadata)
        rows.append(row)
    if not rows and _selected_raws is None:
        raise ValueError("no exported EFOSpec science spectra match this selection")
    if len({r["spectrum_id"] for r in rows}) != len(rows):
        raise ValueError("duplicate spectrum identities in EFOSpec science exports")
    return sorted(rows, key=lambda row: row["spectrum_id"])
