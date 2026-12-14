<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN-QC-BENCH — decode timing reference
-->

# Decode timing

`scpn_qc_bench.decode_timing` audits decoder feedback timing on one explicit capture window: decision latency, throughput, deadline adjudication and backlog, with an optional join to per-round logical outcomes.

```text
scpn-qc-bench decode-timing audit TRACE CLOCK [--logical LOGICAL]
```

The report has profile `decode-timing-report.v1`. Its structure is the JSON Schema `scpn_qc_bench.decode_timing_report.v1`, hosted in `schemas/` and packaged with the module. The [guide](../decode-timing.md) defines the exchange documents, the window and the denominators.

**Limits.** The audit describes recorded traces. It runs no decoder, authenticates no experiment and is not a hardware latency guarantee.

::: scpn_qc_bench.decode_timing
