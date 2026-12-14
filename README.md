<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN-QC-BENCH — repository foundation
-->

<p align="center">
  <img src="docs/assets/scpn_qc_bench_header.png" width="1280" alt="SCPN QC Bench — a common input and a matched resource budget feed two independently measured implementations">
</p>

# SCPN QC Bench

[![Repository correctness](https://github.com/anulum/scpn-qc-bench/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/anulum/scpn-qc-bench/actions/workflows/ci.yml)
[![Sponsor](https://img.shields.io/badge/Sponsor-GitHub%20Sponsors-ea4aaa?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/anulum)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-anulum-ffdd00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/anulum)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](https://www.gnu.org/licenses/agpl-3.0)

SCPN QC Bench is being built as the benchmark harness of the SCPN quantum computing repositories: comparative experiments on a common input, resource accounting and performance reports that anyone can replay. It covers:

- scoring of sealed forecasts from a candidate and its baselines on the same observed outcomes;
- timing audits of decoder feedback on an explicit capture window;
- matched shots, wall-time scope and input regime for every comparison;
- reports that name their inputs by digest and state their denominators.

SCPN QC Bench is part of the **SCPN Quantum Computing Systems** group (SCPN-QUANTUM-COMPUTING-SYSTEMS). The [group and project map](https://github.com/anulum/scpn-quantum-control/blob/main/docs/ecosystem.md) shows the group's repositories, their dependencies and where this repository sits.

**What this checkout holds:** repository validation tooling, documentation and five implemented capabilities: a decoder timing audit and four offline forecast scorers. Full foundation qualification is in progress.

There is no campaign or account command, no registered record format, and no campaign result or resource account.

**What does not exist yet:**

- a campaign harness or its CI;
- a resource account;
- a registered record schema;
- any source moved from SCPN Quantum Control.

## Boundary

**What this project owns:**

| Record | Scope |
|---|---|
| Decode timing report | Decision latency, throughput, deadline misses and backlog on one capture window |
| Cooldown score report | Four frozen cooldown forecasts scored on the same observed outcomes |
| Garnet score report | Two four-cell baselines scored on the frozen historical corpus |
| Garnet mixed report | A registered mixed model compared with the qualified baselines |
| Garnet lag report | Lag-one forecasts verified against a separate fit |

**Static imports:** only the packages a benchmark measures, at pinned releases. A dependency between the group's repositories is a pinned local release (a wheel and its digest), never a sibling path or an editable install, and it points one way only.

**Records read without importing their code:**

| Source | Records consumed |
|---|---|
| SCPN Quantum Control releases | existing benchmark and timing reports at a pinned release, by digest, for parity checks |

**Downstream:** benchmark users and reviewers read its reports by digest; the Workbench replays invoke it as a separate process.

**Explicit non-claims and operating boundaries:**

- A forecast that was not frozen before its outcomes, a changed denominator or an unmatched resource budget is refused.
- A score holds for its corpus, cohort and capture window and for nothing else.
- A timing report describes recorded traces; it is not a hardware latency guarantee.
- Source moves here from SCPN Quantum Control only through a reviewed, history-preserving extraction with a written rollback plan.

## Current tooling

Repository controls inspect:

- metadata and source attribution;
- workflows and dependency alignment;
- native documentation and repository inventory;
- preflight orchestration.

Metadata declares computational-prototype maturity with five implemented capabilities and an empty claim inventory.

## Implemented capabilities

One installed command, `scpn-qc-bench`, runs five offline scorers and audits. Each reads retained files, checks them against digests and prints one JSON report:

| Command | What it does | Reference |
| --- | --- | --- |
| `scpn-qc-bench decode-timing audit` | decision latency, throughput, deadline misses and backlog of one capture window | [Decode timing](docs/api/decode-timing.md) |
| `scpn-qc-bench cooldown score` | four frozen cooldown forecasts on the same observed outcomes | [Cooldown scoring](docs/api/cooldown-score.md) |
| `scpn-qc-bench garnet score` | two baselines on the pinned historical Garnet label corpus | [Garnet baseline scoring](docs/api/garnet-score.md) |
| `scpn-qc-bench garnet-mixed compare` | a registered mixed model against those baselines, with every receipt recomputed | [Garnet mixed comparison](docs/api/garnet-mixed-score.md) |
| `scpn-qc-bench garnet-lag evaluate` | registered lag-one forecasts against a separate fit | [Garnet lag verification](docs/api/garnet-lag-score.md) |

The Garnet reports are historical replays of twelve epochs on one device layout, and the timing and cooldown examples are synthetic. None is a prospective benchmark or a hardware guarantee. See [Validation](VALIDATION.md#decode-timing).

- Use the exact environment in [Contributing](CONTRIBUTING.md).
- Full CI and preflight belong in CI or in an explicitly admitted pre-push environment.
- See [Validation](VALIDATION.md) for the maintained validation scope.

## Intended evidence

Every report will name its inputs by digest, score candidate and baselines on the same outcomes at a matched budget, and state its denominator, withdrawals and capture window.

Of the planned record schemas, only the decode timing report schema is qualified here, through its audit and tests. None is registered.

## Documentation and support

Read [Architecture](ARCHITECTURE.md), [support](SUPPORT.md), [security reporting](SECURITY.md) and [citation metadata](CITATION.cff).

**Not claimed:**

- a hosted service, released package or DOI;
- a public CI status;
- a campaign result, a resource account or a prospective performance comparison.

## Licence

Source is licensed under [AGPL-3.0-or-later](LICENSE). A commercial licence is available through the contact in [NOTICE](NOTICE.md).

<p align="center">
  <a href="https://www.anulum.li">
    <img src="docs/assets/protoscience_logo.png" height="44" alt="PROTOSCIENCE">
  </a>
  <br><br>
  <a href="https://www.anulum.li">
    <img src="docs/assets/brand/anulum_aaa_transparent.png" height="70" alt="ANULUM">
  </a>
  &nbsp;&nbsp;&nbsp;&nbsp;
  <a href="https://www.anulum.li">
    <img src="docs/assets/fortis_studio_logo.jpg" height="70" alt="Fortis Studio">
  </a>
  <br>
  <em>Developed by <a href="https://www.anulum.li">ANULUM</a> / Fortis Studio under PROTOSCIENCE</em>
</p>

## Text and data mining reservation

The rightsholder, Miroslav Šotek (ANULUM), expressly reserves the use of the
works in this repository for text and data mining, including the collection of
this content for, and its use in, training, fine-tuning or evaluating machine
learning and artificial intelligence models, in accordance with Article 4(3) of
Directive (EU) 2019/790 and the national provisions transposing it.

No permission for such use has been granted beyond what the licence in
`LICENSE` grants. This reservation does not change that licence: uses the
licence permits remain permitted on its terms, including its attribution and
share-alike conditions.

Reservation made on 2026-12-02. Requests for permission: contact the
rightsholder through the contact listed in this repository.
