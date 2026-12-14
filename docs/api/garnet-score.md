<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN-QC-BENCH — Garnet baseline scoring reference
-->

# Garnet baseline scoring

`scpn_qc_bench.garnet_score` scores two four-cell baselines, last epoch and pooled past, on the frozen historical Garnet label corpus.

```text
scpn-qc-bench garnet score DIRECTORY
```

The report has profile `garnet-historical-score.v1`; its schema is not yet qualified. The label corpus is pinned by digest, and every forecast must match its target, training prefix and declared baseline formula. See the [guide](../garnet-parity.md).

**Limits.** The benchmark is a historical replay of twelve epochs on one device layout. Its scores hold for that corpus only.

::: scpn_qc_bench.garnet_score
