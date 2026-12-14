<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN-QC-BENCH — command reference
-->

# The scpn-qc-bench command

The package installs one command, named after the project. Each implemented capability is one subcommand group with one action:

```text
scpn-qc-bench decode-timing audit TRACE CLOCK [--logical LOGICAL]
scpn-qc-bench cooldown score FORECAST OUTCOMES --frozen-sha256 DIGEST --registered-ns NS
scpn-qc-bench garnet score DIRECTORY
scpn-qc-bench garnet-mixed compare DIRECTORY RECEIPTS
scpn-qc-bench garnet-lag evaluate DIRECTORY
scpn-qc-bench --help
```

Everything after the action goes unchanged to that capability, which prints one JSON document and chooses the exit code: 0 when the report is written and 2 when the input or the arguments are inadmissible. A missing or unknown group, or another group's action, is an invalid invocation and exits 4 with a JSON report. Each capability also runs as a module with the same arguments, for example `python -m scpn_qc_bench.garnet_score DIRECTORY`.

| Group | Reference | Guide |
| --- | --- | --- |
| `decode-timing` | [Decode timing](decode-timing.md) | [Decoder decision timing](../decode-timing.md) |
| `cooldown` | [Cooldown scoring](cooldown-score.md) | [Score a frozen cooldown forecast](../cooldown-forecast.md) |
| `garnet` | [Garnet baseline scoring](garnet-score.md) | [Score the historical Garnet benchmark](../garnet-parity.md) |
| `garnet-mixed` | [Garnet mixed comparison](garnet-mixed-score.md) | [Score the historical Garnet benchmark](../garnet-parity.md) |
| `garnet-lag` | [Garnet lag verification](garnet-lag-score.md) | [Score the historical Garnet benchmark](../garnet-parity.md) |

::: scpn_qc_bench.command
