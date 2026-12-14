<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
SCPN-QC-BENCH — historical IQM parity benchmark
-->

# Score the historical Garnet benchmark

From the Workbench root in the standard sibling checkout layout, run:

```sh
python scripts/replay_garnet_parity_forecasts.py
```

The runner invokes ANALYSIS, LEARN and BENCH in separate processes and opens the target label after generating that fold's predictions. To score retained files directly, run `scpn-qc-bench garnet score DIRECTORY`. Supply `epoch-01.label.json` through `epoch-12.label.json` from ANALYSIS and both `epoch-NN.last_epoch.json` and `epoch-NN.pooled_past.json` from LEARN for NN=02..12. The first epoch is warm-up. The directory holds complete enrolled folds, including explicit withdrawals. Missing files refuse the benchmark.

BENCH independently checks all reconstructed labels against the qualified corpus digest and both baseline formulas against their declared policies. Each forecast must match its target, training dates, calibration history, source digests and historical mode. Equal-weight cell losses use all 12,288 shots in each cell. The report averages the four per-cell losses before averaging the eligible paired epochs. It includes Brier and natural-log loss, epoch differences, calibration by depth/sector and forecast decile, withdrawals through issued counts, and pooled-history fallback across all eligible epochs. An explicit withdrawal removes that epoch from paired comparisons. Zero included epochs yields unavailable paired scores.

For the count-only mixed model run `python scripts/replay_garnet_parity_forecasts.py --mixed` from Workbench. To evaluate archived receipts run `scpn-qc-bench garnet-mixed compare DIRECTORY RECEIPTS.json`. Each calibrated epoch has an additional `epoch-NN.mixed.json`; the separate JSON receipt object maps its target calibration UUID to the SHA-256 of the original bundle bytes retained before the runner opens its label. This rehearsal uses previously analysed labels.

BENCH verifies the policy and implementation pins, mode score equations on the training prefix, and the fixed-effect marginal covariance. It independently checks each point mean and both types of interval endpoint. For observed integer count k, its independent CDF integrates the risk distribution at a Beta(k+1, n−k) order statistic. It checks both sides of each discrete quantile. The report scores observed-fraction interval width, empirical coverage, calibration by cell, paired Brier and log losses and fallback to pooled history. Actual event counts permit an empirical coverage check only for the observed-count interval. Omitting `--mixed` runs the original two-policy benchmark.

The paired sensitivity report gives the range of leave-one-epoch-out means. With the complete cohort it also reports a descriptive 95% circular moving-block bootstrap interval (two consecutive epochs, 2,000 draws, seed 17). Eleven held-out epochs provide limited precision. The baseline predicts point probabilities only. No per-epoch predictive interval or hardware advantage follows from this comparison. Fixtures contain aggregate labels from the pinned historical campaign.

## Lagged readout scoring

Run `python scripts/replay_garnet_lag.py` from the sibling Workbench on Linux with bubblewrap. To verify a retained archive directly, run `scpn-qc-bench garnet-lag evaluate DIRECTORY`. BENCH checks the frozen label corpus, complete calibration projection roster, pre-label prediction receipts and the exact fallback model. An independent Newton fit reconstructs the chronological offsets and centering used by the candidate. The report includes all eleven targets, per-epoch log losses and paired sensitivity. In this corpus the lagged candidate had higher mean loss than pooled counts.

## Historical count availability

The original count bytes and local timestamped custody records qualify the complete training prefix for all eleven scored Garnet targets. Independent scoring recovered the original pooled forecast documents and mean per-shot log loss 0.668939 on 540,672 shots. Removing the epoch 4 receipt leaves only targets 2–4 on complete support (147,456 shots). The precision of each recorded custody time is part of the admission rule.
