<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN-QC-BENCH — repository foundation
-->

# Validation

This checkout's repository foundation is under qualification. Another repository's tests or coverage do not qualify it.

**Not qualified here:**

- any registered record schema;
- any campaign result or resource account;
- parity with SCPN Quantum Control.

## Maintained scope

The Python repository controls and their dedicated tests are enrolled in:

- Ruff linting and formatting;
- strict mypy;
- native NumPy-style documentation;
- statement and branch coverage.

**Coverage target:** full meaningful coverage of every maintained source file.

**Test surface:** each repository control exposes a public entry point tested on both success and refusal paths.

## Decode timing

`scpn_qc_bench.decode_timing`, run as `scpn-qc-bench decode-timing audit`, audits decoder feedback timing on one capture window.

**What its tests establish** (`tests/test_decode_timing.py`, `tests/test_command.py`):

- latency, service and queue percentiles, deadline adjudication, backlog and throughput on the reference example, at window boundaries and against a direct count over every instant;
- a missing application is missed once its deadline lies before the window end and censored otherwise;
- every malformed, repeated, out-of-order or mismatched input is refused, and the 4 MiB input limit is exact;
- the logical sidecar must bind the same trace, run and decoder and cover the cohort exactly once; unknown outcomes stay unknown;
- every report satisfies the schema `scpn_qc_bench.decode_timing_report.v1`, whose packaged copy is byte-identical to the repository's, and a changed report does not.

**Limits.** The tests use synthetic traces. No decoder is run and no experiment is authenticated.

## Cooldown scoring

`scpn_qc_bench.cooldown_score`, run as `scpn-qc-bench cooldown score`, scores a frozen forecast of four methods against a separately opened outcome roster.

**What its tests establish** (`tests/test_cooldown_score.py`, `tests/test_command.py`):

- the forecast must equal its retained digest, be registered at or after its design cutoff, and precede every acquisition;
- paired metrics use only the groups where the candidate forecast and the outcome both exist, and the Brier score equals the per-shot Bernoulli loss;
- unavailable labels are counted as missing; an unenrolled, repeated, wrongly budgeted or early outcome is refused.

**Limits.** The example is synthetic. The comparison is descriptive, and insufficient below two paired groups; no significance statement is made.

## Garnet baseline scoring

`scpn_qc_bench.garnet_score`, run as `scpn-qc-bench garnet score`, scores the last-epoch and pooled-past baselines on the pinned historical label corpus.

**What its tests establish** (`tests/test_garnet_score.py`, `tests/test_command.py`):

- on the retained replay archive the command prints, byte for byte, the report retained with that archive;
- one changed count moves the corpus digest and the archive is refused; a changed probability, mode or lineage is refused;
- a withdrawn forecast is not scored, falls back to the pooled loss and removes its epoch from the paired cohort;
- the block interval is reported only for four or more contiguous paired epochs.

**Limits.** A historical replay of twelve epochs on one device layout. The archive is the retained output of the replay scripts of SCPN Quantum Control 1.4.1 over its published measurement data.

## Garnet mixed comparison

`scpn_qc_bench.garnet_mixed_score`, run as `scpn-qc-bench garnet-mixed compare`, compares a registered mixed model with those baselines.

**What its tests establish** (`tests/test_garnet_mixed.py`, `tests/test_command.py`):

- on the retained archive the command prints the retained report byte for byte;
- each bundle must equal its registered digest and carry the pinned policy and implementation;
- a forged coefficient, intercept or covariance fails the score equations or the precision check even with every digest updated;
- each predictive mean, latent-risk interval and count bound must equal the independent recomputation, and a count bound one above or below the mixture quantile is refused;
- a withdrawn candidate is counted as abstained and scored by the pooled fallback.

**Limits.** A historical replay. Interval coverage is counted on at most eleven epochs and is descriptive.

## Garnet lag verification

`scpn_qc_bench.garnet_lag_score`, run as `scpn-qc-bench garnet-lag evaluate`, verifies registered lag-one forecasts against a separate fit.

**What its tests establish** (`tests/test_garnet_lag.py`, `tests/test_command.py`):

- on the retained archive the command prints the retained report byte for byte, with one empty, one constant and nine fitted training prefixes;
- the label corpus, the projection roster and each training prefix are pinned; each registration binds its forecast, cutoff and features;
- the fit state, centre, slope and every probability must equal the independent fit, and a fallback must equal the pooled forecast exactly;
- the paired loss is cross-checked against the direct count formula.

**Limits.** A historical replay on the pinned corpus and projection roster.

**Installed artefact.** The preflight builds the wheel offline from the hash-locked environment, installs it in a fresh environment outside the checkout and runs the command from the installed package. It also checks that two builds from separate exports are byte-identical, and that removing or weakening any decision guard of the package makes a test fail.

## Local and CI entry points

- **Environment:** the selected interpreter and hash-locked dependencies in [Contributing](CONTRIBUTING.md).
- **Named make targets:** inspect their declared local scopes only.
- **Full runs:** full `make ci` and `make preflight` belong in CI or in an admitted pre-push environment.
- **Partial preflight:** records omitted checks as not run and never clears whole-repository acceptance.
- **Public CI:** runs on public material only.

## Evidence limits

- **Scores.** A score holds for the corpus, cohort, denominator and capture window it names.
- **Workflows.** A static workflow policy check is not hosted execution.

**The maintained repository controls do not establish:**

- domain correctness;
- a release or DOI;
- hosted acceptance.
