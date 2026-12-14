<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN-QC-BENCH — held-out cooldown prediction
-->

# Score a frozen cooldown forecast

Run `scpn-qc-bench cooldown score forecast.json outcomes.json --frozen-sha256 DIGEST --registered-ns T` with the digest retained before target acquisition. LEARN produces `cooldown-forecast.v1`. BENCH verifies the exact forecast against that digest and the outcome file's forecast binding. A digest obtained after opening outcomes cannot establish prospective custody.

To replay the bundled fixture, run from the repository root:

```sh
scpn-qc-bench cooldown score examples/cooldown/forecast.json examples/cooldown/outcomes.json --registered-ns 101 --frozen-sha256 c70617b2ed88f501ad5121e9713dc56704b8d3fc5540fcc07d070a3a9a758b8a
```

The `cooldown-outcomes.v1` file repeats the family, protocol, clock, outcome_evidence and forecast_sha256 and contains one row per enrolled target. Each row contains group, started_ns, shots and excited. Require acquisition strictly after the independently recorded registration time T, with T at or after the design cutoff, a full matched shot budget and an integer excited count in [0,shots]. Use started_ns=null for an unstarted group. Use shots=0 and excited=null to identify a missing measurement. Include all enrolled groups, even when the model abstains. Partial or dropped rows, duplicate groups and unknown groups refuse admission.

BENCH reports all enrolled, measured, missing, predicted and paired group counts. Full-support scores describe each method on all of its observed predictions. Paired scores compare all four on the same non-abstaining groups. The Brier score per Bernoulli shot is y(1−p)² + (1−y)p² for observed fraction y; groups have equal weight. Signed residuals are y−p. Calibration bins report mean forecast and observed fraction; sparse bins stay visible through their group counts. Reported metrics are descriptive. One eligible group cannot establish between-cooldown performance. A superiority claim requires enough independent physical groups, preregistered thresholds, interval coverage, budget and calibrated readout. The outcome envelope binds original predictions; the lab retains measurement receipts and the external custody record.
