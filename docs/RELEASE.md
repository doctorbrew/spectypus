# Spectypus 0.4.0

This release improves reviewed classification logs, sourced redshift handling,
EFOSpec nightly ingestion and saved-report presentation.

## Changes since 0.3.1

- **Editable, sourced final logs.** Keep free-text Name / Type / z / Phase / Survey
  entries such as `SN (II?)`, `Unclear`, `Post-peak?` and `0.02756(host)`. Select
  qualified free-z matches or reviewed external measurements to fill z with its
  source label. JSON preserves exact evidence and uncertainty/frame information;
  CSV and copied text retain the five-column format. Custom edits clear the
  evidence selection without changing fitting inputs. Older logs remain loadable.
- **Reviewed host and line redshifts.** Accept EFOSpec `host_catalogue`, `host_lines`
  and unresolved `narrow_lines` measurements with provenance. Both host kinds need
  an accepted association and identical host/adopted z. Accepted inputs support
  fixed/free-z comparisons in the nightly workflow. Report refreshes preserve the
  original fitting inputs even when reviewed metadata changes or is withdrawn.
- **Complete nightly selections.** Read the verified science selection displayed
  by EFOSpec across retained reductions. Check reduction, raw and product hashes;
  exclude unselected older successes. Direct reduction paths retain their existing
  single-revision behavior.
- **Clearer plot phases.** Use observer-frame time since discovery or an explicitly
  named-band maximum with rest-frame time. Bare imported phases no longer imply a
  known reference epoch. Fixed-z titles show the supplied z; only free-z match
  labels show a fitted z. Native template types and phases remain distinct.
- **Report tools.** Include/exclude sources in text, CSV and selected-plot exports;
  save the original enlarged JPG directly; notify an explicitly registered local
  EFOSpec log when classification finishes. The source-checkout regeneration
  utility reuses frozen plot requests and restores prior nightly pages on failure.

## Installation and compatibility

Use the [Conda source-checkout instructions](USAGE.md#install), or download the
wheel from the [GitHub release](https://github.com/doctorbrew/spectypus/releases/tag/v0.4.0).
For the supported Python 3.10 engine environment:

```bash
python -m pip install './spectypus-0.4.0-py3-none-any.whl[engines,jax,plots]'
spectypus setup
spectypus doctor --config spectypus.local.json --plots
```

A plain wheel installs Spectypus core. Template banks remain independent assets;
installing the wheel does not download them. Plotting needs system `latex` and
`dvipng`. Distribution is through GitHub, not PyPI or a Conda channel. The release
includes the wheel, source archive and `SHA256SUMS`.

Use the updated EFOSpec Host & redshift editor for evidence selection and the
`host_lines` kind; older Spectypus receivers reject that newly supported kind.
Saving annotations never starts a fit. Run classification explicitly after
adopting z. Existing standalone HTML files need regeneration to receive the new
controls; their embedded plots need the saved-report regeneration workflow for
new labels. No automatic migration or scientific refit occurs during installation.

The release preserves native scores, immutable fit evidence, independent template
assets and 300-dpi JPG-only atlas exports. A fixed input z is not an independent
measurement. No redshift-frame conversion or uncertainty-constrained search is
inferred from optional metadata.

## Verification

The complete local suite passed 343 tests with 10 optional skips in the spectypus
environment. A clean core-wheel installation outside the checkout passed 77 tests
with one optional skip; the installed CLI and package metadata report 0.4.0.
The wheel assets and source archive contents were inspected. EFOSpec metadata,
Qt editor and reporting checks passed 38 tests;
synthetic producer-to-consumer checks passed for host catalogue, host emission-line
and unresolved narrow-line records. These checks establish software behavior,
not classification accuracy. No real-engine benchmark or historical report
regeneration was performed for this release.

Versions follow major.minor.patch. During 0.x, minor releases may change public
interfaces; patch releases preserve interfaces and scientific evidence contracts.
