"""Sourced summary redshifts; these choices never configure engine attempts."""
from ..io import digest
from ..phases import number

ENGINES = {'snid_sage': 'SNID-SAGE', 'ngsf': 'NGSF'}
KINDS = {'host_catalogue': 'host', 'host_lines': 'host',
         'narrow_lines': 'narrow lines', 'transient_spectral': 'spectral estimate', 'user_input': 'chosen input'}


def evidence(value, kind, reference, *, label=None, **details):
    z = number(value)
    if isinstance(value, bool) or z is None or z < 0 or not reference:
        return None
    label = label or KINDS.get(kind, 'spectral match')
    # Native template fits keep compact three-decimal display; supplied
    # measurements retain their precision. Exact numbers always stay in JSON.
    text = f'{z:.3f}' if kind == 'spectral_match' else str(value)
    record = dict(value=z, kind=kind, source=reference, display=f'{text} ({label})', **details)
    record['id'] = digest(record)
    return record


def supplied_redshift(source):
    """Use current reviewed metadata, never infer host z from an object z."""
    review = source.get('reviewed_redshift')
    if review:
        return evidence(review['value'], review['kind'], review.get('source') or 'User-specified fit input',
                        uncertainty=review.get('uncertainty'), reference_frame=review.get('reference_frame'),
                        method=review.get('method'), reviewer=review.get('reviewer'), reviewed_at=review.get('reviewed_at'))
    kind = source.get('adopted_redshift_kind')
    if source.get('redshift_status') == 'accepted' and kind in KINDS:
        result = evidence(source.get('adopted_redshift'), kind, source.get('adopted_redshift_source'),
                          uncertainty=number(source.get('adopted_redshift_uncertainty')),
                          reference_frame=source.get('adopted_redshift_reference_frame'),
                          method=source.get('adopted_redshift_method'))
        if result:
            return result
    result = evidence(source.get('narrow_line_redshift'), 'narrow_lines', source.get('narrow_line_redshift_source'))
    if result:
        return result
    return host_redshift(source)


def host_redshift(source):
    if source.get('host_name') and source.get('host_status') not in {'candidate', 'rejected', 'unreviewed'}:
        return evidence(source.get('host_redshift'), source.get('host_redshift_kind') or 'host_catalogue',
                        source.get('host_source'), uncertainty=number(source.get('host_redshift_uncertainty')),
                        reference_frame=source.get('host_reference_frame'), method=source.get('host_redshift_method'))
    return None


def match_redshift(run, match):
    if run.get('mode') != 'free':
        return None  # Fixed-z input is not a new spectral redshift measurement.
    return evidence(match.get('redshift'), 'spectral_match', ENGINES.get(run.get('engine'), 'spectral match'),
                    label=ENGINES.get(run.get('engine'), 'spectral match'),
                    execution_id=run.get('execution_id'), record_sha256=run.get('record_sha256'),
                    rank=match.get('rank'), qualified=match.get('qualified'))


def redshift_choices(source, runs):
    choices = []
    supplied = supplied_redshift(source)
    if supplied:
        choices.append(supplied)
    host = host_redshift(source)
    if host and not any(all(c[k] == host[k] for k in ('value', 'kind', 'source')) for c in choices):
        choices.append(host)
    for run in runs:
        if run.get('status') != 'completed':
            continue
        for match in run.get('matches', []):
            if match.get('qualified'):
                result = match_redshift(run, match)
                if result:
                    choices.append(result)
    return choices
