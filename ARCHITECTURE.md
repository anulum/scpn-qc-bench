<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN-QC-BENCH — repository foundation
-->

# Architecture

## Current executable surface

The checkout contains:

- repository validation tooling;
- dedicated tests;
- workflow definitions;
- native documentation.

Five domain components of SCPN QC Bench are implemented: the decoder timing audit, cooldown forecast scoring, Garnet baseline scoring, the Garnet mixed-model comparison and the Garnet lag-one verification. The metadata lists them as the capabilities and the decode timing report schema as the only qualified record format; the claim inventory is empty.

## Intended data flow

1. **Freeze.** Forecasts and budgets are sealed and registered before the outcomes are opened.
2. **Open.** Outcomes are read from a separately held roster or corpus, checked by digest.
3. **Score.** Candidate and baselines are scored on the same outcomes with stated denominators.
4. **Report.** The report names its inputs by digest and states what it does not establish.

## Ownership

**This project owns** the planned SCPN QC Bench records and their boundary rules.

**Owned elsewhere:**

| Responsibility | Owner |
|---|---|
| independent decoder evaluation | Decoder Witness |
| forecast models and their fits | SCPN QC Learn |
| statistical analysis | SCPN QC Analysis |

## Interpretation

- **Matched budgets.** A comparison counts only at matched shots, wall-time scope and input regime.
- **Frozen first.** A forecast scored after its outcomes were visible is not a forecast.

Read [the documentation architecture](docs/ARCHITECTURE.md) for the planned records, domain rules and schema identifiers.
