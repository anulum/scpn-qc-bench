<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN-QC-BENCH — repository foundation
-->

# Repository architecture

## Current executable tooling

**What it contains:** the repository's metadata, source-provenance, workflow, dependency-alignment, documentation, inventory and preflight controls.

**What each control does:** it inspects its fixed, declared local scope.

**What received metadata cannot do:** select another acceptance policy or grant domain authority.

Foundation qualification is in progress.

## Intended domain boundaries

| Record | Responsibility | Required evidence |
| --- | --- | --- |
| Decode timing report | Decision latency, throughput, deadline misses and backlog on one capture window | Window, clock and trace digests stated |
| Cooldown score report | Four frozen cooldown forecasts scored on the same observed outcomes | Forecast frozen and registered before the outcomes open |
| Garnet score report | Two four-cell baselines scored on the frozen historical corpus | Corpus digest and withdrawal denominators stated |
| Garnet mixed report | A registered mixed model compared with the qualified baselines | Policy and implementation pins checked |
| Garnet lag report | Lag-one forecasts verified against a separate fit | Label corpus and projection roster digests checked |

## Isolation

- **Separate custody.** The scorer never reads the model that produced a forecast, only its sealed output.
- **Dependencies.** A dependency between the group's repositories is a pinned local release (a wheel and its digest), never a sibling path or an editable install, and it points one way only.

## Planned record schemas

- `scpn_qc_bench.decode_timing_report.v1`
- `scpn_qc_bench.cooldown_score_report.v1`
- `scpn_qc_bench.garnet_score_report.v1`
- `scpn_qc_bench.garnet_mixed_report.v1`
- `scpn_qc_bench.garnet_lag_report.v1`

These are planned identifiers. None of them is registered or qualified here.

Read [validation tooling](validation-tooling.md) for the executable repository interfaces.
