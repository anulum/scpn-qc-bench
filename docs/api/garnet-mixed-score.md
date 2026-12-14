<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN-QC-BENCH — Garnet mixed comparison reference
-->

# Garnet mixed comparison

`scpn_qc_bench.garnet_mixed_score` compares a registered mixed model with the qualified baselines and checks every receipt independently: the policy and implementation pins, the score equations, the marginal covariance, each predictive mean and both interval types.

```text
scpn-qc-bench garnet-mixed compare DIRECTORY RECEIPTS
```

The report has profile `garnet-mixed-score.v1`; its schema is not yet qualified. See the [guide](../garnet-parity.md).

**Limits.** A historical replay on the pinned corpus. Interval coverage is counted on at most eleven epochs and is descriptive.

::: scpn_qc_bench.garnet_mixed_score
