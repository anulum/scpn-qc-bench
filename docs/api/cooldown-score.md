<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN-QC-BENCH — cooldown scoring reference
-->

# Cooldown scoring

`scpn_qc_bench.cooldown_score` compares a frozen cooldown forecast of four methods with a complete, separately opened outcome roster.

```text
scpn-qc-bench cooldown score FORECAST OUTCOMES --frozen-sha256 DIGEST --registered-ns NS
```

The report has profile `cooldown-score.v1`; its schema is not yet qualified. The [guide](../cooldown-forecast.md) defines custody, the matched shot budget and the paired denominator.

**Limits.** The bundled example is synthetic. With fewer than two paired groups the comparison is reported as insufficient, and with more it is descriptive: no significance statement is made.

::: scpn_qc_bench.cooldown_score
