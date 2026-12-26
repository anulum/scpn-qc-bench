<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN-QC-BENCH — repository foundation
-->

# Changelog

<!-- towncrier release notes start -->

## [Unreleased] - 2026-12-02

### Added

- Release workflow. A pushed tag `v<version>` builds the wheel without any credential, after `make release-check`
  confirms the tag names the final version of a commit on `main`; `make release-build` checks the wheel boundary and
  delivers the wheel only when two independent builds are byte-identical. The publishing job runs in the protected
  `pypi` environment and uploads exactly that wheel with trusted publishing and attestations. The shared foundation
  tools 0.2.1 hold the workflow to its exact contract, required in every repository that defines a distribution.
- The reproducible-wheel tests use real Git repositories, real builds and real processes in place of replaced
  functions: a build that records its own path, one that fails, an index of links only and a closed report stream.
- Repository foundation at architecture-only maturity: identity and legal texts, governance, architecture and threat model, native documentation, the seven repository validation controls, the single process launcher and seven bounded workflows. It replaces the construction preview of 2026-12-02.
- Five planned record schemas, declared by name only; none is registered or qualified.
- CI runs the tests in four duration-balanced shards beside the repository checks. A plan job assigns every test module to exactly one shard, longest first, from the durations recorded on main; a combine job states full acceptance only after it verifies that each shard ran exactly its planned modules, each test once, with no failure or skip, and that the shards' raw coverage combines to 100 %.
- Each test shard's observations open with the interpreter profile: the optimisation level, pytest's assertion mode, the Python and pytest versions and the loaded plugins. The combine job refuses a missing, malformed, optimised, non-rewriting or disagreeing profile.
- The Scorecard workflow publishes its result to the OpenSSF Scorecard service from one job, the single exception to the read-only workflow rule: it holds an identity token besides read access to the contents.
- Five implemented capabilities, run through one command, `scpn-qc-bench`: the decoder timing audit (`decode-timing audit`), cooldown forecast scoring (`cooldown score`), Garnet baseline scoring (`garnet score`), the Garnet mixed-model comparison (`garnet-mixed compare`) and the Garnet lag-one verification (`garnet-lag evaluate`). Each keeps its arguments, its report bytes and its module invocation. The decode timing report schema `scpn_qc_bench.decode_timing_report.v1` is qualified, the retained historical replay archive is a test fixture, and the repository moves to computational-prototype maturity.
- Three preflight checks at the installed-artefact boundary: an offline wheel build installed and exercised outside the checkout, a two-export reproducible-build comparison, and guard mutation of the package against hand-written expectations.

### Changed

- The development tools, the workflow actions and the native tools move to their newest compatible releases, among them
  uv 0.14.0, ruff 0.17.8, mypy 2.5.0, Vale 3.33.1, OSV-Scanner 2.8.1 and CodeQL 2.27.7. The development environment
  uses CPython 3.13.18; the supported range is unchanged. The shared foundation tools are release 0.2.5. Vale 3.33.1
  also reports matches that releases since 3.30.0 could miss.
- The CodeQL workflow compares the bundle it downloads with the byte count in the receipt. The count of the former bundle
  had stayed in the workflow, so the analysis refused the right archive. A test now binds the download to the version,
  the digest and the byte count of the receipt.
- The test of the temporary directory outside the checkout asks a real process with its own environment instead of
  replacing values in the running one.
- The licence texts of lychee and OSV-Scanner, which their releases leave out, lie in `tools/native-licences` and are no
  longer downloaded, so a fault of the host that served them cannot end a run. Digest and size are checked as before.
- Every pinned download is repeated up to eight times over about four minutes after a server fault or a broken connection.
  Digest and size are checked as before.
- Dependabot opens no version pull requests here, because a single update cannot renew the receipts that bind the locks.
  Its alerts stay enabled.
- The source-provenance check accepts headers and sidecar records that end in any year from 2026 to the current UTC
  year, the same year in both copyright lines. Before, it accepted only 2026 and would have refused every file written
  in 2027.
- Guard mutation removes a guard condition that spans several lines inside parentheses, so the mutant
  stays valid code and keeps every line in place. The validation documentation now states that skips
  and expected failures beside a passing call are part of the reference, and that the module digest is
  taken from the file at the end of the run, not from the code the import executed.
- Guard mutation v2. Each mutant changes one token in place, so comment and layout edits are never
  mutants. The run reads the committed index and fails when the checkout differs or changes. The
  unmutated reference records every collected and deselected test, each phase outcome, the plugins
  registered and active at every phase, each by its class or module, and the imported module digest.
  A mutant is killed only by a test call failure with everything else unchanged. Skips, expected
  failures, rewritten reports and plugins that come, go or change definition are errors, never kills.
  Allowlist entries carry the module and mutant digests.
- The Garnet scores read each archive file once: one capture of the replay directory serves the baseline score,
  the lag replay and the mixed comparison, and each use decodes the captured bytes afresh, so a file changed after
  it was read cannot alter the run. The lag replay refuses an epoch whose pooled-past or last-epoch forecast was
  withdrawn with `missing_baseline_forecast`, its epoch and method, instead of failing on the missing value. Four
  reviewed equivalent mutants turned out not to be equivalent: the covariance unit check, both count-bound
  quantile checks and the epoch score equation each change a result exactly at their tolerance. Their exemptions
  are withdrawn and tests now pin each boundary.
- The five remaining reviewed equivalent mutants of the Garnet checks each carry an exact justification, and
  `tests/test_garnet_equivalents.py` rechecks its certificate on the qualified archive: the operands of each
  tolerance comparison stay on a binary grid coarser than the tolerance, or, for the Newton stopping rule, the
  digest-bound inputs fix every step away from it.
- The receipt-pinning tools (workflow rules, dependency alignment, native tool bootstrap) are now one shared
  release, identical in every foundation; this repository's own data moved to `tools/foundation.toml`. Two new
  preflight checks prove that the shared files are exactly their release (`shared-tools`) and that every pinned
  receipt digest and size holds (`foundation-pins`); pins are brought to their fixed point by the repository's own
  `tools/foundation_pins.py`.
- Combining the CI test shards now requires complete evidence for every case. Each shard records the options
  that could narrow its run, every collected case and its exit status. The combine and record jobs refuse a shard
  that did not finish cleanly or ran with a deselection, keyword, marker, last-failed, failed-first or
  maximum-failure option, and any collected case without exactly one passed setup, call and teardown in that
  order, as well as a phase of a case that was not collected. The checks report must state pass, check_passed and
  exit code zero for every check, and only the tests may be deferred to the shards. Previously a missing case, a
  missing teardown, swapped phases or a check that contradicted itself could still combine to 100 % coverage.
- Guard mutation is requalified. Every tracked source module is discovered, and a guarded module
  missing from the expectations, or listed twice, is refused. Each test selection must pass unmutated
  on its own before its mutants run. A mutant counts as killed only when a test call that passed
  unmutated fails with the same collection and every other phase unchanged; a setup or teardown
  failure, a new skip or a changed collection is an error, never a kill. The tests run in fixed
  order. Planted controls for each of these cases fail the earlier rule and pass the new one.
- The implemented capability is checked by the practice lanes of the repository standard: a second strict
  type checker, an exhaustive import-layer contract, declared dependencies, complexity ceilings, doctests
  of every public module, a test suite in random order with every warning an error, and a dead-code report
  for review. Each blocking lane is a make target and a preflight check, and a test plants one violation
  per lane.
- The shared Garnet helpers move into one internal module, and the scores' larger functions are split into
  their registration, prediction, outcome and cell checks. No rule, limit or message changes. The tests that
  called internal helpers directly now reach them through the public scores, except the count distribution,
  which keeps its own boundary tests.
- Development tools move to ruff 0.17.7, playwright 1.66.0, types-Markdown 3.11.4.20261206, types-PyYAML
  6.0.12.20261206 and uv 0.13.14, in the direct pins, the hash lock and the dependency receipt. CI selects uv
  0.13.14 by its release digest, the development container starts from the image of that release, and CodeQL
  runs `github/codeql-action` v4.39.6 by commit. The workflow receipt records each selection.
- The CI check target runs the preflight profile for an implemented capability, and the test targets give the
  tests that build, install and mutate outside the checkout a temporary directory outside it, as the preflight
  does for its own checks. On a hosted runner the earlier targets refused the profile and those tests.
- `src` joins every code gate: Ruff, formatting, strict mypy, Bandit, the hooks, the documentation renderer, coverage and the CodeQL analysis scope. The descriptor schema gains a closed capability entry and the monotone maturity invariant, the inventory grounds each capability in tracked files, and preflight reports the requirement set that applies.
- The brand marks take version 2 of the shared brand kit: the ANULUM company logo, the Fortis Studio logo and the PNG marks in `docs/assets/brand/` carry the shared house metadata set and name no editing tool; their decoded pixels are unchanged. The ANULUM logo, the Fortis Studio logo and the ANULUM company logo are now licensed under LicenseRef-Owner-Supplied-Emblem, like the other brand marks.
