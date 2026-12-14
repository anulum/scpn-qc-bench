<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN-QC-BENCH — repository foundation
-->

# Decision: keep comparative benchmarks and their scoring in SCPN QC Bench

## Context

A benchmark scored by the package it measures can be tuned to the result. A separate harness that reads only sealed outputs and separately held outcomes keeps the score independent of the implementation under test.

## Decision

**What SCPN QC Bench owns:**

- decode timing report;
- cooldown score report;
- garnet score report;
- garnet mixed report;
- garnet lag report.

**What it imports:** only the packages a benchmark measures, at pinned releases.

**Owned elsewhere:**

| Responsibility | Owner |
|---|---|
| independent decoder evaluation | Decoder Witness |
| forecast models and their fits | SCPN QC Learn |
| statistical analysis | SCPN QC Analysis |

## Consequences

**What can be qualified now:** repository governance and validation tooling, before domain code exists.

**What it cannot qualify:** unimplemented schemas, checks or records.

**Architectural consequences:**

- Scorers read sealed outputs and outcome rosters by digest.
- Model fitting stays in SCPN QC Learn; independent decoder verification stays in Decoder Witness.
- A dependency between the group's repositories is a pinned local release (a wheel and its digest), never a sibling path or an editable install, and it points one way only.
