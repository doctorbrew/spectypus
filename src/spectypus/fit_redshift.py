"""Validate chosen fit inputs and historical reviewed redshift records."""
from datetime import datetime
import math
from pathlib import PurePosixPath
import re

KINDS = {'narrow_lines', 'host_lines', 'host_catalogue', 'transient_spectral', 'user_input'}


def validate_redshift(value):
    def text(key):
        return isinstance(value.get(key), str) and bool(value[key].strip())

    if not isinstance(value, dict):
        raise ValueError('Redshift must be a record')
    z = value.get('value')
    if type(z) not in (int, float) or not math.isfinite(z) or z < 0:
        raise ValueError('Redshift must be a finite nonnegative number')
    manual = value.get('kind') == 'user_input'
    if manual:
        if value.get('confirmed') is True or value.get('host_confirmed') is True:
            raise ValueError('A chosen fit input is not a confirmed measurement or host association')
        for key in ('source', 'source_kind', 'reviewer', 'reviewed_at', 'host_name'):
            if value.get(key) is not None and not isinstance(value[key], str):
                raise ValueError('Optional redshift details must be text')
    else:
        if (not isinstance(value.get('kind'), str) or value['kind'] not in KINDS
                or value.get('confirmed') is not True or not text('source')
                or not text('reviewer') or not text('reviewed_at')):
            raise ValueError('Reviewed measurement needs a source, kind and explicit review')
        try:
            stamp = datetime.fromisoformat(value['reviewed_at'].replace('Z', '+00:00'))
            if stamp.utcoffset() is None:
                raise ValueError('missing timezone')
        except ValueError as exc:
            raise ValueError('Redshift review time must include a timezone') from exc
        if value['kind'] in {'host_catalogue', 'host_lines'}:
            if not text('host_name') or value.get('host_confirmed') is not True:
                raise ValueError('Host redshift needs a named, explicitly confirmed host association')
    uncertainty = value.get('uncertainty')
    if uncertainty is not None and (type(uncertainty) not in (int, float)
                                   or not math.isfinite(uncertainty) or uncertainty < 0):
        raise ValueError('Redshift uncertainty must be finite and nonnegative')
    for key in ('method', 'reference_frame'):
        if value.get(key) is not None and not isinstance(value[key], str):
            raise ValueError('Redshift method and frame must be text')
    spectra = value.get('spectra', [])
    if not isinstance(spectra, list) or (not manual and not spectra):
        raise ValueError('Redshift needs its reviewed spectrum and reduction identities')
    seen = set()
    for binding in spectra:
        if not isinstance(binding, dict):
            raise ValueError('Invalid redshift spectrum binding')
        for key in ('path', 'manifest'):
            path = binding.get(key)
            if (not isinstance(path, str) or not path or '\\' in path
                    or PurePosixPath(path).is_absolute() or '..' in PurePosixPath(path).parts):
                raise ValueError('Redshift binding paths must stay inside the nightly folder')
        for key in ('source_sha256', 'manifest_sha256'):
            if not isinstance(binding.get(key), str) or not re.fullmatch('[a-f0-9]{64}', binding[key]):
                raise ValueError('Redshift binding requires spectrum and manifest SHA256')
        identity = (binding['path'], binding['manifest'])
        if identity in seen:
            raise ValueError('Repeated redshift spectrum binding')
        seen.add(identity)
    return value


def reviewed_fields(review):
    """Fit-input fields with explicit provenance; no reference-frame conversion."""
    fields = dict(redshift=review['value'], redshift_kind=review['kind'],
                  redshift_source=review.get('source') or 'User-specified fit input')
    for key in ('uncertainty', 'method', 'reference_frame'):
        fields['redshift_' + key] = review.get(key)
    if review['kind'] in {'host_catalogue', 'host_lines'}:
        fields.update(host_name=review['host_name'], host_redshift=review['value'],
                      host_source=review['source'], host_status='accepted', host_redshift_kind=review['kind'])
        for key in ('uncertainty', 'method'):
            fields['host_redshift_' + key] = review.get(key)
        fields['host_reference_frame'] = review.get('reference_frame')
    return fields
