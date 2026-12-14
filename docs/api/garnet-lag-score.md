<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN-QC-BENCH — Garnet lag verification reference
-->

# Garnet lag verification

`scpn_qc_bench.garnet_lag_score` verifies the registered lag-one forecasts against a separate fit: the pinned label corpus and projection roster, each pre-label registration, the fit state and parameters, every probability and the paired loss.

```text
scpn-qc-bench garnet-lag evaluate DIRECTORY
```

The report has profile `garnet-lag-score.v1`; its schema is not yet qualified. A refused archive exits 2 with the reason on standard error. See the [guide](../garnet-parity.md).

**Limits.** A historical replay on the pinned corpus and projection roster; nine of eleven epochs have a fitted slope.

::: scpn_qc_bench.garnet_lag_score
