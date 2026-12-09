# Validation and scientific limits

Spectypus is an exploratory spectral-classification pipeline. Native matches
are candidates for review. Combined support is uncalibrated, dimensionless
evidence; it is not a probability or a secure classification.

## Release 0.4.0 (2026-12-07)

The release-version suite passed 343 tests with 10 optional skips and one
dependency deprecation warning in the spectypus environment. A clean core-wheel
installation outside the checkout passed 77 tests with one optional skip,
including log evidence, metadata transfer and synthetic nightly planning. The
installed CLI and package metadata agree on 0.4.0. Wheel/browser assets and source
archive contents were inspected; internal instructions and generated results are
excluded. Release artifacts include SHA256 checksums. No real-engine benchmark,
historical report regeneration or new scientific-accuracy assessment was run.

## Plot labels (2026-11-25)

The spectypus-environment suite passed 328 tests with 10 optional skips.
Regression checks distinguish supplied fixed z from candidate fit z, retain
zero and unknown values, and exercise grid titles and template legends.
A synthetic six-panel 300-dpi JPG was visually inspected for label fit.
The 0.3.1 wheel and source archive were built and inspected; a clean core-wheel
installation outside the checkout passed 35 tests with one optional skip.
This validates presentation only; existing scientific reports were not refreshed.

## Software verification

The automated suite exercises adapters, native result semantics, aggregation,
failure states, manifests, installed reporting, template links and offline JPG
exports using synthetic fixtures. Optional dependency checks can be skipped in
a core-only environment. CI tests Linux and installed wheels on Linux/macOS
with Python 3.10 and 3.12. See [release verification](RELEASE.md).

Tests preserve original spectra, native scores and score direction, fit redshift
provenance, qualification flags and saved attempts. Reporting reads saved evidence;
it does not refit spectra. Reviewer logs remain separate from engine results.
Fixed-redshift inputs are not independent spectral measurements. Missing support
is not silently treated as zero.

## Report acceptance

Master match grids are 300-dpi JPGs. The standalone HTML extracts selected panels
at their original pixel scale, retaining complete labels. Chrome folder saves
and Firefox downloads were exercised; Safari's individual-download fallback was
confirmed manually. Automated Safari acceptance is not established. Browser
permissions and multiple-download restrictions still apply.

Display smoothing is separate from robust y-limit calculation. Plot clipping
does not remove numerical samples. Models retain their native coverage, and
reconstructed samples require verified native inputs and agreement with saved
finite curves. Template types stay distinct from target classifications.

## Scientific limitations

Template provisioning has offline regression coverage for downloading/registering
assets, retries, single-engine configuration, checksum failures, unsafe archives
and preservation of existing assets/configs. A live SAGE 1.2.3 archive passed
checksum and structure checks; the pinned NGSF source archive was verified.
WISeREP returned HTTP 403 from the validation environment, so a full fresh NGSF
bank download is not established. ZIP fallback was exercised using fixture
archives. These checks do not run classifiers or establish template quality.

A literature-labelled, 157-object SLSN-I recovery benchmark was completed. It
is not a representative multiclass accuracy, purity or calibration measurement.
Local real-engine checks used bounded samples and external template banks; they
do not establish general throughput or accuracy. External scientific inputs,
completed attempts and detailed experiment records are retained by their owner
and are not bundled in this repository.

A representative evaluation requires independent labels, object-disjoint splits,
an explicit template-leakage policy, per-class precision/recall and confusion,
coverage/abstention, and failure denominators. No calibrated-accuracy claim is
supported by passing software tests. See [score semantics](USAGE.md).


## Compact phase references and nightly selection (2026-12-07)

Target plot phases now use sourced discovery dates (observer frame) or explicit
named-band peak dates (rest frame), and ignore bare imported phases with an
unverified zero point. The SN2018avk regression expects g-peak -12.7 rest days,
not the imported -13.5. Match redshifts appear only for free-z fits.
The regeneration utility checks frozen evidence and restores nightly pages on
failure. Full atlas regeneration is a user-run task, not claimed complete here.

EFOSpec nightly ingestion follows the saved displayed science selection across
retained reductions and checks parent, raw and product hashes. Unselected older
successes are excluded. The complete checkout passed 343 tests with 10 optional
skips in the spectypus environment, including regeneration rollback and selection
integrity checks. No real classifier or historical-report regeneration ran as
part of this publication.

## Enlarged-figure downloads (2026-11-26)

The shared viewer downloads the original JPG without re-encoding. All 47
focused report/atlas/browser tests passed in the spectypus environment. Node
syntax and interaction checks verified that opening successive figures updates
the save URL and filename for embedded and local JPGs. Native browser download
UI was not exercised; no historical figures or reports were regenerated.

## Sourced log redshifts and EFOSpec handoff (2026-12-07)

Final-log z choices retain source, exact value, uncertainty, frame and native fit
identity while preserving free-text Type/Phase/z edits and older reviewer logs.
Fixed-z matches never become independent spectral measurements. Reviewed host-line
metadata requires an accepted host with the same z; unresolved line systems retain
the narrow-line label. Withdrawn metadata no longer leaves stale display values,
and completed fitting inputs remain unchanged.

Validation: the staged publication tree passed 337 tests with 10 optional skips
in the spectypus environment. Shipped JavaScript checks cover evidence selection,
manual overrides, save/load, old logs and rejection of changed evidence. Synthetic
planning checks cover fixed/free-z routing and metadata withdrawal. EFOSpec's
metadata/editor/report checks passed 38 tests, including Qt interactions. Direct
producer-to-consumer checks passed for host_catalogue, host_lines and narrow_lines.
No real classifiers, catalogue queries or historical-report regeneration ran.

## Persistent nightly fitting choices (2026-12-09)

Core suite: 351 passed, 10 optional skips. Tests cover exclusion before numerical
staging/TNS/engine work, zero-fit all-skipped runs, exact-name persistence through
a changed reduction, unlisted-object exclusion, unchanged-fit reuse, retained
historical attempts, wrong-night/root and malformed-selection rejection, and
selection audit retention on report refresh.

EFOSpec's 66 focused checks include real offline Chromium JSON downloads and
reloads, 1440/390-px layouts, regeneration from saved choices, and simulated folder
saving/history, cancellation and stale-page conflicts. A browser-generated JSON
selection was read by both checkouts. Native OS folder-picker permissions were
not exercised. The 2026-12-08 report was regenerated from saved data; 207 protected
spectra/manifests remain hash-identical. No choices were saved for that real night,
and no real reductions, classifier searches or catalogue queries ran. Evidence:
EFOSpec `runs/development/spectypus-selection-20261209/`.

## Confirmed redshifts in nightly HTML (2026-12-09)

Core suite: 369 passed, 10 optional skips. Added checks cover all supported
source kinds, z=0, exact precision and measurement details, fixed-only routing
with `auto`, stale spectrum/manifest rejection, conflicting targets, malformed
or unconfirmed reviews, and unchanged-fit identities after unrelated choices.

EFOSpec's 106 focused tests include confirmation reset on edits, host-association
requirements, old-file loading, blank-z removal, changed-spectrum drafts, real
offline JSON downloads, and simulated folder hash verification before writes.
Browser-generated schema-2 JSON passed both project readers and produced two
unblocked fixed-z plans at the entered value; fingerprints were mocked and no
real classifiers ran. Native OS folder permissions remain outside these tests.

The 2026-12-08 HTML now contains nine redshift controls with zero confirmations.
The actual control excerpt passed 1440/390-px checks with no console errors or
page overflow; full interactions used synthetic reports. All 324 protected
spectra/manifests and the revision pointer remained unchanged. No real choice
file, redshift adoption, reduction or catalogue query was created. Evidence:
EFOSpec `runs/development/spectypus-redshift-20261209/`.

## 2026-12-09 — allow z-only nightly fit inputs

Removed the mandatory source/reference/reviewer/confirmation gate after user feedback.
Entering a finite nonnegative z is sufficient. Source and measurement notes remain
optional, with `kind: user_input` distinguishing a chosen parameter from confirmed
measurement evidence. Choices override other supplied redshifts, recording prior
values in the plan, and survive new reductions of the same object/night. Existing
reviewed measurement records remain readable with their original checks; resaving
through the updated HTML converts them to chosen inputs and retains prior evidence.
The desktop acceptance contract and immutable completed attempts are unchanged.

Reproduced z-only rejection in both browser and receiver before fixing it. The
complete Spectypus suite passed: 370 tests, 10 optional skips. EFOSpec's 12 fitting
control tests passed, including actual offline JSON downloads with no provenance,
optional details, clearing z, and folder saves after spectrum changes. Native OS
folder-picker permissions and real classifier searches were not exercised.

The requested 2026-12-08 report was rebuilt with nine z inputs and no confirmation
controls. All 333 protected science/manifests, the current reduction pointer and
any selection file remained unchanged. The open browser panel was updated while
preserving its inputs. EFOSpec fitting-control and epoch-report checks: 48 passed.
The additional Spectypus persistence/override regression passed after changing
both the synthetic spectrum and reduction manifest. Evidence: EFOSpec
`runs/development/spectypus-manual-z-20261209/real-2026-12-08/receipt.json`.
