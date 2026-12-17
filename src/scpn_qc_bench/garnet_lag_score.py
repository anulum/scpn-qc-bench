# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN-QC-BENCH — historical IQM parity benchmark

"""Verify the registered historical lag-one Garnet forecasts against a separate fit."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from statistics import fmean
from typing import Any, TextIO, cast

from ._garnet_common import Archive, archive, canonical_hash, cell_losses, decode, sensitivity
from ._timing_records import is_object
from .garnet_score import CELLS, score

__all__ = ["evaluate", "main"]

MODEL = "df0b8b690f4cc370ada3a306665d54eb4b04f407cb71d09b3471de736c3d2e8e"
PROJECTION_ROSTER = "df9c667a34831574834b03338c147ef0785aa808d10f1ffbc4f68810ed4aee73"
#: Newton steps the independent scalar fit may take before it is refused as not converged.
NEWTON_STEPS = 40


def _oracle(
    history: list[dict[str, Any]], xs: list[float], pooled: dict[str, float]
) -> tuple[str, float | None, float | None, dict[str, float]]:
    """Solve the scalar penalized likelihood by Newton iterations on independent prefixes."""
    train = xs[:-1]
    if not train:
        return "empty_training", None, None, pooled
    center = math.fsum(train) / len(train)
    if max(train) == min(train):
        return "constant_training", center, None, pooled
    terms: list[tuple[float, float, dict[str, Any]]] = []
    for j, x in enumerate(train, 1):
        for cell in CELLS:
            successes = sum(past["cells"][cell]["leaked"] for past in history[:j])
            n = sum(past["cells"][cell]["shots"] for past in history[:j])
            odds = (successes + 0.5) / (n - successes + 0.5)
            terms.append((x - center, odds, history[j]["cells"][cell]))
    beta = 0.0
    for _ in range(NEWTON_STEPS):
        grad, curvature = 100.0 * beta, 100.0
        for z, odds, observation in terms:
            risk = 1 / (1 + math.exp(-beta * z) / odds)
            n = observation["shots"]
            grad += z * (n * risk - observation["leaked"])
            curvature += z * z * n * risk * (1 - risk)
        change = grad / curvature
        beta -= change
        if abs(change) < 1e-13:
            break
    else:
        raise ValueError("independent scalar fit failed to converge")
    factor = math.exp(-beta * (xs[-1] - center))
    return "fitted", center, beta, {k: 1 / (1 + factor * (1 - p) / p) for k, p in pooled.items()}


def _registered(
    source: Archive,
    stem: str,
    i: int,
    labels: list[dict[str, Any]],
    projections: list[dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Read one registered prediction bundle and check its receipt, cutoff and feature prefix."""
    raw = source.raw(stem + ".lag.json")
    bundle = decode(raw)
    if bundle.get("profile") != "garnet-lag-prediction.v1" or set(bundle) != {
        "profile",
        "policy_sha256",
        "cutoff_sha256",
        "feature_sha256",
        "training_pairs",
        "center",
        "slope",
        "prediction",
        "fit",
    }:
        raise ValueError("unsupported registered prediction bundle")
    registration = source.read(stem + ".registration.json")
    features = source.raw(stem + ".features.json")
    if decode(features) != {"profile": "garnet-lag-prefix.v1", "rows": projections[:i]}:
        raise ValueError("feature prefix substitution")
    cutoff = (labels[i - 1]["date"] + "T23:59:59Z").encode()
    expected = {
        "target_epoch": i + 1,
        "policy_sha256": MODEL,
        "cutoff_sha256": hashlib.sha256(cutoff).hexdigest(),
        "feature_sha256": hashlib.sha256(features).hexdigest(),
        "forecast_sha256": hashlib.sha256(raw).hexdigest(),
    }
    if registration != expected or any(
        bundle[k] != expected[k] for k in ("policy_sha256", "cutoff_sha256", "feature_sha256")
    ):
        raise ValueError("forecast or registration differs")
    return bundle, registration


def _checked_prediction(
    bundle: dict[str, Any],
    pooled: dict[str, Any],
    i: int,
    fit: tuple[str, float | None, float | None, dict[str, float]],
) -> dict[str, float]:
    """Check the fit state, parameters, lineage and probabilities against the independent fit."""
    state, center, beta, probabilities = fit
    if bundle["fit"] != state or bundle["training_pairs"] != i - 1:
        raise ValueError("fit state or number of eligible training pairs differs")
    for field, reference in (("center", center), ("slope", beta)):
        actual = bundle[field]
        if not (
            actual is reference is None
            or (
                reference is not None
                and type(actual) in (int, float)
                and math.isclose(actual, reference, rel_tol=0, abs_tol=6e-11)
            )
        ):
            raise ValueError("fit parameters differ from independent fit")
    pred = bundle["prediction"]
    if beta is None and pred != pooled:
        raise ValueError("inexact fallback")
    model = MODEL if beta is not None else pooled["model_sha256"]
    output = pred["output"]
    if (
        pred != {**pooled, "model_sha256": model, "output": output}
        or set(output) != {"status", "probabilities"}
        or output["status"] != "forecast"
    ):
        raise ValueError("prediction lineage or output fields differ")
    actual_prob: dict[str, float] = output["probabilities"]
    if set(actual_prob) != set(CELLS) or any(
        not math.isclose(actual_prob[k], probabilities[k], rel_tol=0, abs_tol=1e-10) for k in CELLS
    ):
        raise ValueError("prediction differs from independent fit")
    return actual_prob


def _paired_loss(
    actual_prob: dict[str, float], probabilities: dict[str, float], target: dict[str, Any]
) -> float:
    """Return the log loss of the prediction, cross-checked against the direct count formula."""
    loss = cell_losses(actual_prob, target["cells"])["log_loss"]
    direct = -sum(
        target["cells"][k]["leaked"] * math.log(probabilities[k])
        + (12288 - target["cells"][k]["leaked"]) * math.log1p(-probabilities[k])
        for k in CELLS
    ) / (4 * 12288)
    if abs(loss - direct) > 1e-10:
        raise ValueError("independent paired loss mismatch")
    return loss


def _both_baselines(
    pooled: dict[str, Any], refs: dict[str, dict[str, float] | None], epoch: int
) -> dict[str, dict[str, float]]:
    """Require both baseline forecasts of an epoch; the fixed eleven-pair profile pairs every epoch."""
    output = pooled.get("output")
    for method in ("pooled_past", "last_epoch"):
        withdrawn = refs.get(method) is None or (
            method == "pooled_past"
            and (not is_object(output) or output.get("status") != "forecast")
        )
        if withdrawn:
            raise ValueError(f"missing_baseline_forecast: epoch {epoch} method {method}")
    return {
        method: cast(dict[str, float], refs[method]) for method in ("pooled_past", "last_epoch")
    }


def evaluate(directory: Path | Archive) -> dict[str, Any]:
    """Check pre-label receipts, immutable observations, numerical predictions and paired losses.

    One capture serves the baseline score and the lag replay, so every logical file is read once
    and both see the same bytes. Every epoch needs both baseline forecasts; a withdrawn one is
    refused as ``missing_baseline_forecast`` with its epoch and method.
    """
    source = archive(directory)
    baseline = score(source)
    labels = [source.read(f"epoch-{i:02d}.label.json")["label"] for i in range(1, 13)]
    projections = [source.read(f"epoch-{i:02d}.feature.json") for i in range(2, 13)]
    roster = "\n".join(map(canonical_hash, projections)).encode()
    if hashlib.sha256(roster).hexdigest() != PROJECTION_ROSTER:
        raise ValueError("feature archive differs from availability qualification")
    rows: list[dict[str, Any]] = []
    fitted = Counter[str]()
    differences: dict[str, list[float]] = {"pooled_past": [], "last_epoch": []}
    xs = [
        25 * math.fsum(row["values"][f"calibration.readout_error.{q}"] for q in (2, 7, 12, 13))
        for row in projections
    ]
    for i, target in enumerate(labels[1:], 1):
        stem = f"epoch-{i + 1:02d}"
        bundle, registration = _registered(source, stem, i, labels, projections)
        pooled = source.read(stem + ".pooled_past.json")
        refs = _both_baselines(pooled, baseline["epochs"][i - 1]["scores"], i + 1)
        state, center, beta, probabilities = _oracle(
            labels[:i], xs[:i], pooled["output"]["probabilities"]
        )
        actual_prob = _checked_prediction(bundle, pooled, i, (state, center, beta, probabilities))
        loss = _paired_loss(actual_prob, probabilities, target)
        fitted[state] += 1
        deltas = {key: loss - refs[key]["log_loss"] for key in differences}
        for key, delta in deltas.items():
            differences[key].append(delta)
        rows.append(
            {
                "epoch": i + 1,
                "fit": state,
                "slope": bundle["slope"],
                "center": center,
                "previous_readout_percent": xs[i - 1],
                "log_loss": loss,
                "delta": deltas,
                "registration": registration,
            }
        )
    return {
        "profile": "garnet-lag-score.v1",
        "mode": "historical_replay",
        "eligible": 11,
        "cells": 44,
        "scored_shots": baseline["scored_main_shots"],
        "fit_counts": dict(fitted),
        "mean_log_loss": fmean(r["log_loss"] for r in rows),
        "baselines": baseline["paired_means"],
        "paired": {k: sensitivity(v, contiguous=True) for k, v in differences.items()},
        "epochs": rows,
    }


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Print the independently verified benchmark.

    Parameters
    ----------
    argv : sequence of str or None, optional
        ``DIRECTORY``, the retained replay archive. Defaults to the process arguments.
    output : text stream or None, optional
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        0 with the benchmark report. A refused archive or a malformed invocation exits 2
        through the argument parser, with the reason on standard error.

    Examples
    --------
    An archive that cannot be read is refused through the argument parser:

    >>> main(["missing-archive"])
    Traceback (most recent call last):
    ...
    SystemExit: 2
    """
    stream = sys.stdout if output is None else output
    p = argparse.ArgumentParser(prog="scpn-qc-bench garnet-lag evaluate", description=__doc__)
    p.add_argument("directory", type=Path)
    args = p.parse_args(argv)
    try:
        stream.write(json.dumps(evaluate(args.directory), sort_keys=True, allow_nan=False) + "\n")
    except (ValueError, OSError, KeyError) as exc:
        p.exit(2, f"{exc}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
