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
import hashlib
import json
import math
import random
import sys
from collections.abc import Sequence
from pathlib import Path
from statistics import fmean
from typing import Any, TextIO

from ._timing_records import read_file

__all__ = ["lineage", "main", "score"]

CORPUS = "18b8bad65e2914a4f0a964b949e2884ee97cc0de5f82b54daa9fa645f92ec7fa"
MODELS = {
    "last_epoch": "5e7eecf2b732442653598cf3a03549d78dff8eed9fe10d9929863a0174fc349d",
    "pooled_past": "aeb4b6b706afdc198b341ffa310b71d32502dbb53b433b8e0bca12afe71561fb",
}
CELLS = ("d8_even", "d8_odd", "d12_even", "d12_odd")


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON member")
    return obj


def _decode(raw: bytes) -> dict[str, Any]:
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("benchmark input exceeds 4 MiB")
    try:
        obj = json.loads(raw.decode("utf8"), object_pairs_hook=_unique)
    except RecursionError as exc:
        raise ValueError("nested input exceeds limit") from exc
    if not isinstance(obj, dict):
        raise ValueError("expected a JSON object")  # noqa: TRY004 - invalid wire record
    return obj


def _read(path: Path) -> dict[str, Any]:
    return _decode(read_file(path))


def _hash(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def _loss(prob: dict[str, float], cells: dict[str, Any]) -> dict[str, float]:
    logs = []
    briers = []
    for k, p in prob.items():
        y = cells[k]["leaked"] / cells[k]["shots"]
        logs.append(-y * math.log(p) - (1 - y) * math.log1p(-p))
        briers.append(y * (1 - p) ** 2 + (1 - y) * p**2)
    return {"log_loss": fmean(logs), "brier": fmean(briers)}


def _sensitivity(delta: list[float], *, contiguous: bool) -> dict[str, Any]:
    if len(delta) < 2:
        return {
            "mean": fmean(delta) if delta else None,
            "leave_one_out_range": None,
            "block_interval": None,
        }
    leave = [fmean(delta[:i] + delta[i + 1 :]) for i in range(len(delta))]
    interval = None
    if contiguous and len(delta) >= 4:
        rng = random.Random(17)  # nosec B311 - reproducible paired statistical resampling
        samples = []
        n = len(delta)
        for _ in range(2000):
            draw: list[float] = []
            for _j in range((n + 1) // 2):
                start = rng.randrange(n)
                draw.extend((delta[start], delta[(start + 1) % n]))
            samples.append(fmean(draw[:n]))
        samples.sort()
        interval = [samples[49], samples[1949]]
    return {
        "mean": fmean(delta),
        "leave_one_out_range": [min(leave), max(leave)],
        "block_interval": interval,
    }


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
        "training_manifest_sha256": _hash(history),
        "feature_cutoff": history[-1]["date"] + "T23:59:59Z",
    }


def score(directory: Path) -> dict[str, Any]:
    """Verify labels, provenance and analytic baseline forecasts before any aggregation."""
    packs = [_read(directory / f"epoch-{i:02d}.label.json") for i in range(1, 13)]
    if _hash(packs) != CORPUS:
        raise ValueError("historical label corpus differs from the qualified reconstruction")
    labels = [pack["label"] for pack in packs]
    rows = []
    paired: dict[str, list[dict[str, float]]] = {m: [] for m in MODELS}
    fallback: dict[str, list[float]] = {m: [] for m in MODELS}
    issued = {m: 0 for m in MODELS}
    reliability: dict[tuple[str, str, int], list[tuple[float, float]]] = {}
    deltas = []
    for idx, target in enumerate(labels[1:], 1):
        history = labels[:idx]
        common = lineage(history, target, packs[idx]["design"])
        scores: dict[str, dict[str, float] | None] = {}
        methods = {}
        for m, model in MODELS.items():
            subset = history[-1:] if m == "last_epoch" else history
            expected = {
                k: (sum(h["cells"][k]["leaked"] for h in subset) + 0.5) / (12288 * len(subset) + 1)
                for k in CELLS
            }
            methods[m] = expected
            pred = _read(directory / f"epoch-{idx + 1:02d}.{m}.json")
            out = pred.pop("output", None)
            if _hash(pred) != _hash({**common, "model_sha256": model}) or not isinstance(out, dict):
                raise ValueError("forecast lineage, method or fold mismatch")
            if out == {"status": "abstain", "reason": "model_withdrawn"}:
                scores[m] = None
                continue
            if _hash(out) != _hash({"status": "forecast", "probabilities": expected}):
                raise ValueError("output differs from declared historical baseline")
            issued[m] += 1
            scores[m] = _loss(out["probabilities"], target["cells"])
        for m in MODELS:
            item = scores[m]
            fallback[m].append((item or _loss(methods["pooled_past"], target["cells"]))["log_loss"])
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
        "pooled_minus_last": _sensitivity(deltas, contiguous=len(deltas) == len(rows)),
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
