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

- Repository foundation at architecture-only maturity: identity and legal texts, governance, architecture and threat model, native documentation, the seven repository validation controls, the single process launcher and seven bounded workflows. It replaces the construction preview of 2026-12-02.
- Five planned record schemas, declared by name only; none is registered or qualified.
- CI runs the tests in four duration-balanced shards beside the repository checks. A plan job assigns every test module to exactly one shard, longest first, from the durations recorded on main; a combine job states full acceptance only after it verifies that each shard ran exactly its planned modules, each test once, with no failure or skip, and that the shards' raw coverage combines to 100 %.
- Each test shard's observations open with the interpreter profile: the optimisation level, pytest's assertion mode, the Python and pytest versions and the loaded plugins. The combine job refuses a missing, malformed, optimised, non-rewriting or disagreeing profile.
- The Scorecard workflow publishes its result to the OpenSSF Scorecard service from one job, the single exception to the read-only workflow rule: it holds an identity token besides read access to the contents.
- Five implemented capabilities, run through one command, `scpn-qc-bench`: the decoder timing audit (`decode-timing audit`), cooldown forecast scoring (`cooldown score`), Garnet baseline scoring (`garnet score`), the Garnet mixed-model comparison (`garnet-mixed compare`) and the Garnet lag-one verification (`garnet-lag evaluate`). Each keeps its arguments, its report bytes and its module invocation. The decode timing report schema `scpn_qc_bench.decode_timing_report.v1` is qualified, the retained historical replay archive is a test fixture, and the repository moves to computational-prototype maturity.
- Three preflight checks at the installed-artefact boundary: an offline wheel build installed and exercised outside the checkout, a two-export reproducible-build comparison, and guard mutation of the package against hand-written expectations.

### Changed

- `src` joins every code gate: Ruff, formatting, strict mypy, Bandit, the hooks, the documentation renderer, coverage and the CodeQL analysis scope. The descriptor schema gains a closed capability entry and the monotone maturity invariant, the inventory grounds each capability in tracked files, and preflight reports the requirement set that applies.
- The brand marks take version 2 of the shared brand kit: the ANULUM company logo, the Fortis Studio logo and the PNG marks in `docs/assets/brand/` carry the shared house metadata set and name no editing tool; their decoded pixels are unchanged. The ANULUM logo, the Fortis Studio logo and the ANULUM company logo are now licensed under LicenseRef-Owner-Supplied-Emblem, like the other brand marks.
