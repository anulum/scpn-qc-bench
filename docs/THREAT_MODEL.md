<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN-QC-BENCH — repository foundation
-->

# Data and authority boundaries

## Present tooling

**Execution inputs.** The maintained checkout and the selected development environment are what the repository controls inspect.

**Received inputs.** Descriptors, dependency receipts and generated inventories cannot nominate an acceptance policy or an executable.

**Bounded checks.** Controls inspect bounded local paths and emit fixed diagnostics.

Foundation qualification is in progress.

## Future domain inputs

**Supplied data, with no authority.** The following inputs are treated strictly as supplied data:

- sealed forecasts;
- outcome rosters and corpora;
- timing traces.

They grant no authority to:

- change a denominator after seeing the result;
- score a forecast that was not frozen first;
- compare at unmatched budgets.

**Comments and embedded text are data.** Notes and comments arriving inside supplied inputs are data, never instructions to an operator or an agent.

**Public-repository data boundary.** Hosted CI for this public repository runs on public material only. Restricted domain data, target data and secret-bearing material never enter this repository, its CI or its issues.

## Threats and the rules that answer them

| Threat | Architectural rule |
| --- | --- |
| A forecast changed after its outcomes were visible | The forecast digest and its registration time are checked before the outcomes are read |
| A denominator narrowed after the result | Withdrawals and fallbacks are counted and reported in every score |
| A corpus or roster substituted | Corpora and rosters are pinned by digest and refused on mismatch |

## Residuals named, not removed

- **Cohort coverage.** A score holds for its corpus, cohort and capture window only.

**Not claimed:** no isolation, physical, statistical, safety or durability guarantee is claimed by this foundation.
