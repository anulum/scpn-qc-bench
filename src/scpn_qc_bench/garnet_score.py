# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN-QC-BENCH — historical IQM parity benchmark
"""Independently score two four-cell baselines on the frozen historical Garnet corpus."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from statistics import fmean
from typing import Any, TextIO

from ._garnet_common import Archive, archive, canonical_hash, cell_losses, sensitivity
from ._timing_records import is_object

__all__ = ["lineage", "main", "score"]

CORPUS = "18b8bad65e2914a4f0a964b949e2884ee97cc0de5f82b54daa9fa645f92ec7fa"
MODELS = {
    "last_epoch": "5e7eecf2b732442653598cf3a03549d78dff8eed9fe10d9929863a0174fc349d",
    "pooled_past": "aeb4b6b706afdc198b341ffa310b71d32502dbb53b433b8e0bca12afe71561fb",
}
CELLS = ("d8_even", "d8_odd", "d12_even", "d12_odd")


def lineage(history: list[dict[str, Any]], target: dict[str, Any], design: str) -> dict[str, Any]:
    """Bind a historical forecast to its complete prefix and target identity."""
    return {
        "schema": "quantum.device_leakage_prediction.draft1",
        "mode": "historical_replay",
        "observable": "parity_sector_leakage_probability",
        "backend": "garnet",
        "layout": [2, 7, 12, 13],
        "experiment_design_sha256": design,
        "target_epoch": target["calibration"],
        "training_epochs": [h["calibration"] for h in history],
        "training_manifest_sha256": canonical_hash(history),
        "feature_cutoff": history[-1]["date"] + "T23:59:59Z",
    }


def _baselines(
    source: Archive,
    idx: int,
    common: dict[str, Any],
    history: list[dict[str, Any]],
    target: dict[str, Any],
) -> tuple[dict[str, dict[str, float] | None], dict[str, dict[str, float]]]:
    """Verify each baseline forecast of one epoch against its analytic expectation.

    Returns the losses of each model (None for a withdrawn model) and its expected probabilities.
    """
    scores: dict[str, dict[str, float] | None] = {}
    methods: dict[str, dict[str, float]] = {}
    for m, model in MODELS.items():
        subset = history[-1:] if m == "last_epoch" else history
        expected = {
            k: (sum(h["cells"][k]["leaked"] for h in subset) + 0.5) / (12288 * len(subset) + 1)
            for k in CELLS
        }
        methods[m] = expected
        pred = source.read(f"epoch-{idx + 1:02d}.{m}.json")
        out = pred.pop("output", None)
        if canonical_hash(pred) != canonical_hash(
            {**common, "model_sha256": model}
        ) or not is_object(out):
            raise ValueError("forecast lineage, method or fold mismatch")
        if out == {"status": "abstain", "reason": "model_withdrawn"}:
            scores[m] = None
            continue
        if canonical_hash(out) != canonical_hash({"status": "forecast", "probabilities": expected}):
            raise ValueError("output differs from declared historical baseline")
        # The canonical hash above proves that the output equals the expected probabilities.
        scores[m] = cell_losses(expected, target["cells"])
    return scores, methods


def score(directory: Path | Archive) -> dict[str, Any]:
    """Verify labels, provenance and analytic baseline forecasts before any aggregation.

    Every file is read once, through one capture; pass a capture to share it with a caller.
    """
    source = archive(directory)
    packs = [source.read(f"epoch-{i:02d}.label.json") for i in range(1, 13)]
    if canonical_hash(packs) != CORPUS:
        raise ValueError("historical label corpus differs from the qualified reconstruction")
    labels = [pack["label"] for pack in packs]
    rows: list[dict[str, Any]] = []
    paired: dict[str, list[dict[str, float]]] = {m: [] for m in MODELS}
    fallback: dict[str, list[float]] = {m: [] for m in MODELS}
    issued = {m: 0 for m in MODELS}
    reliability: dict[tuple[str, str, int], list[tuple[float, float]]] = {}
    deltas: list[float] = []
    for idx, target in enumerate(labels[1:], 1):
        history = labels[:idx]
        common = lineage(history, target, packs[idx]["design"])
        scores, methods = _baselines(source, idx, common, history, target)
        for m in MODELS:
            issued[m] += scores[m] is not None
        for m in MODELS:
            item = scores[m]
            fallback[m].append(
                (item or cell_losses(methods["pooled_past"], target["cells"]))["log_loss"]
            )
        last, pooled = scores["last_epoch"], scores["pooled_past"]
        d = None
        if last is not None and pooled is not None:
            d = pooled["log_loss"] - last["log_loss"]
            deltas.append(d)
            for m in MODELS:
                paired[m].append(last if m == "last_epoch" else pooled)
                for k, p in methods[m].items():
                    y = target["cells"][k]["leaked"] / target["cells"][k]["shots"]
                    reliability.setdefault((m, k, min(9, int(p * 10))), []).append((p, y))
        rows.append(
            {
                "epoch": idx + 1,
                "calibration": target["calibration"],
                "scores": scores,
                "pooled_minus_last": d,
            }
        )
    calibration = [
        {
            "method": m,
            "cell": k,
            "decile": b,
            "epochs": len(v),
            "forecast_mean": fmean(p for p, _ in v),
            "observed_mean": fmean(y for _, y in v),
        }
        for (m, k, b), v in sorted(reliability.items())
    ]
    return {
        "profile": "garnet-historical-score.v1",
        "corpus_sha256": CORPUS,
        "mode": "historical_replay",
        "enrolled": 12,
        "warmup": 1,
        "eligible": 11,
        "paired_epochs": len(deltas),
        "issued": issued,
        "main_shots": 12 * 4 * 12288,
        "scored_main_shots": len(deltas) * 4 * 12288,
        "paired_means": {
            m: {k: fmean(x[k] for x in v) if v else None for k in ("log_loss", "brier")}
            for m, v in paired.items()
        },
        "fallback_pooled_log_loss": {m: fmean(v) for m, v in fallback.items()},
        "pooled_minus_last": sensitivity(deltas, contiguous=len(deltas) == len(rows)),
        "calibration": calibration,
        "epochs": rows,
    }


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Read frozen label and forecast files in a separate offline process.

    Parameters
    ----------
    argv : sequence of str or None, optional
        ``DIRECTORY``, the retained label and forecast archive. Defaults to the process arguments.
    output : text stream or None, optional
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        0 with the score report; 2 with an ``inadmissible`` report naming the reason.
        A malformed invocation exits 2 through the argument parser.

    Examples
    --------
    An input that cannot be read is refused with a stated reason:

    >>> import io
    >>> stream = io.StringIO()
    >>> main(["missing-archive"], output=stream)
    2
    >>> stream.getvalue().splitlines()
    ['{"status": "inadmissible", "reason": "missing or unreadable benchmark input"}']
    """
    stream = sys.stdout if output is None else output
    parser = argparse.ArgumentParser(prog="scpn-qc-bench garnet score", description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args(argv)
    try:
        result = score(args.directory)
    except (OSError, ValueError) as exc:
        reason = (
            str(exc) if isinstance(exc, ValueError) else "missing or unreadable benchmark input"
        )
        stream.write(json.dumps({"status": "inadmissible", "reason": reason}) + "\n")
        return 2
    stream.write(json.dumps(result, sort_keys=True, allow_nan=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
