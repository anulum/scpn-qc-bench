# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN-QC-BENCH — held-out cooldown prediction
"""Compare a frozen cooldown forecast with a complete, separately opened outcome roster."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from statistics import fmean
from typing import TextIO

from ._timing_records import digest, document, fields, identifier, integer, is_array, read_file

__all__ = ["main", "score"]

METHODS = ("candidate", "persistence", "group_mean", "physics")
SHARED = "family protocol clock outcome_evidence"


def _roster(value: object) -> list[object]:
    if not is_array(value) or not 1 <= len(value) <= 1024:
        raise ValueError("invalid group roster")
    return value


def _prob(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
        raise ValueError("invalid forecast probability")
    return float(value)


def _summary(pairs: list[tuple[float, float]]) -> dict[str, object]:
    """Compute group-equal proper loss and reliability on exactly these pairs."""
    buckets: dict[int, list[tuple[float, float]]] = {}
    residuals: list[float] = []
    losses: list[float] = []
    for p, y in pairs:
        buckets.setdefault(min(9, int(10 * p)), []).append((p, y))
        residuals.append(y - p)
        losses.append(y * (1 - p) ** 2 + (1 - y) * p**2)
    return {
        "groups": len(pairs),
        "brier": fmean(losses) if pairs else None,
        "mean_residual": fmean(residuals) if pairs else None,
        "residuals": residuals,
        "calibration": [
            {
                "decile": k,
                "groups": len(buckets[k]),
                "predicted": fmean(p for p, _ in buckets[k]),
                "observed": fmean(y for _, y in buckets[k]),
            }
            for k in sorted(buckets)
        ],
    }


def _predictions(pred: dict[str, object], history: list[str]) -> dict[str, dict[str, float | None]]:
    """Read the forecast of each target group; a target never repeats or overlaps the history."""
    predictions: dict[str, dict[str, float | None]] = {}
    for item in _roster(pred["targets"]):
        row = fields(item, "group feature_sha256 " + " ".join(METHODS))
        gid = identifier(row["group"])
        digest(row["feature_sha256"])
        if gid in history or gid in predictions:
            raise ValueError("overlapping forecast groups")
        predictions[gid] = {
            k: None if k == "candidate" and row[k] is None else _prob(row[k]) for k in METHODS
        }
    return predictions


def _outcomes(
    obs: dict[str, object],
    predictions: dict[str, dict[str, float | None]],
    registered_ns: int,
    budget: int,
) -> dict[str, float | None]:
    """Read the observed excitation of each enrolled group, acquired after custody registration."""
    actual: dict[str, float | None] = {}
    for item in _roster(obs["rows"]):
        row = fields(item, "group started_ns shots excited")
        gid = identifier(row["group"])
        if gid in actual or gid not in predictions:
            raise ValueError("duplicate or unenrolled outcome")
        start = row["started_ns"]
        if start is not None and integer(start) <= registered_ns:
            raise ValueError("outcome acquisition must follow custody registration")
        shots = integer(row["shots"])
        if shots == 0 and row["excited"] is None:
            actual[gid] = None
        else:
            hits = integer(row["excited"])
            if start is None or shots != budget or hits > shots:
                raise ValueError("mismatched acquisition budget or missing start")
            actual[gid] = hits / shots
    return actual


def _join(
    predictions: dict[str, dict[str, float | None]], actual: dict[str, float | None]
) -> tuple[
    dict[str, list[tuple[float, float]]],
    dict[str, list[tuple[float, float]]],
    list[dict[str, object]],
]:
    """Join forecasts and observations: every observed pair, and the pairs the candidate also forecast."""
    full: dict[str, list[tuple[float, float]]] = {k: [] for k in METHODS}
    paired: dict[str, list[tuple[float, float]]] = {k: [] for k in METHODS}
    rows: list[dict[str, object]] = []
    for gid in sorted(predictions):
        ps = predictions[gid]
        y = actual[gid]
        rows.append({"group": gid, "observed": y, "predictions": ps})
        if y is None:
            continue
        for method, p in ps.items():
            if p is not None:
                full[method].append((p, y))
                if ps["candidate"] is not None:
                    paired[method].append((p, y))
    return full, paired, rows


def score(
    frozen: bytes, outcomes: bytes, expected_sha256: str, registered_ns: int
) -> dict[str, object]:
    """Verify forecast custody, join entire groups and compare on common support."""
    identity = hashlib.sha256(frozen).hexdigest()
    if identity != digest(expected_sha256):
        raise ValueError("forecast differs from retained SHA-256")
    pred = document(
        frozen,
        "cooldown-forecast.v1",
        SHARED + " permissions_ref cutoff_ns shots_per_group design_sha256 history targets",
    )
    obs = document(outcomes, "cooldown-outcomes.v1", SHARED + " forecast_sha256 rows")
    if obs["forecast_sha256"] != identity or any(
        identifier(pred[k]) != obs[k] for k in SHARED.split()
    ):
        raise ValueError("outcomes do not match forecast context")
    if pred["outcome_evidence"] not in ("measured", "simulated"):
        raise ValueError("unknown outcome evidence")
    permissions = identifier(pred["permissions_ref"])
    design = digest(pred["design_sha256"])
    budget = integer(pred["shots_per_group"], 1)
    cutoff = integer(pred["cutoff_ns"], 1)
    if integer(registered_ns) < cutoff:
        raise ValueError("custody registration precedes design cutoff")
    history = [identifier(item) for item in _roster(pred["history"])]
    if len(history) < 2 or len(set(history)) != len(history):
        raise ValueError("invalid historical cohort")
    predictions = _predictions(pred, history)
    actual = _outcomes(obs, predictions, integer(registered_ns), budget)
    if predictions.keys() != actual.keys():
        raise ValueError("missing outcome row; explicitly record unavailable labels")
    full, paired, rows = _join(predictions, actual)
    enrolled = len(rows)
    predicted = sum(v["candidate"] is not None for v in predictions.values())
    available = sum(y is not None for y in actual.values())
    common = len(paired["candidate"])
    return {
        "profile": "cooldown-score.v1",
        "family": pred["family"],
        "protocol": pred["protocol"],
        "clock": pred["clock"],
        "outcome_evidence": pred["outcome_evidence"],
        "feature_evidence": "simulated",
        "permissions_ref": permissions,
        "design_sha256": design,
        "forecast_sha256": identity,
        "registered_ns": registered_ns,
        "outcomes_sha256": hashlib.sha256(outcomes).hexdigest(),
        "enrolled": enrolled,
        "observed": available,
        "missing": enrolled - available,
        "abstained": enrolled - predicted,
        "forecast_coverage": predicted / enrolled,
        "paired_groups": common,
        "shots_per_group": budget,
        "comparison_status": "insufficient_groups" if common < 2 else "descriptive",
        "full": {k: _summary(v) for k, v in full.items()},
        "paired": {k: _summary(v) for k, v in paired.items()},
        "groups": rows,
    }


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Score one family using the externally retained forecast digest.

    Parameters
    ----------
    argv : sequence of str or None, optional
        ``FORECAST OUTCOMES --frozen-sha256 DIGEST --registered-ns NS``. Defaults to the process arguments.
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
    >>> main(["missing-forecast.json", "missing-outcomes.json", "--frozen-sha256", "a" * 64, "--registered-ns", "1"], output=stream)
    2
    >>> stream.getvalue().splitlines()
    ['{"status": "inadmissible", "reason": "cannot read input"}']
    """
    stream = sys.stdout if output is None else output
    parser = argparse.ArgumentParser(prog="scpn-qc-bench cooldown score", description=__doc__)
    parser.add_argument("forecast", type=Path)
    parser.add_argument("outcomes", type=Path)
    parser.add_argument("--frozen-sha256", required=True)
    parser.add_argument("--registered-ns", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        report = score(
            read_file(args.forecast),
            read_file(args.outcomes),
            args.frozen_sha256,
            args.registered_ns,
        )
    except (ValueError, OSError) as exc:
        reason = str(exc) if isinstance(exc, ValueError) else "cannot read input"
        stream.write(json.dumps({"status": "inadmissible", "reason": reason}) + "\n")
        return 2
    stream.write(json.dumps(report, sort_keys=True, allow_nan=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
