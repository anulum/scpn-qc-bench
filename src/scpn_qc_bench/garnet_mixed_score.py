# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN-QC-BENCH — historical IQM parity benchmark
"""Compare a registered mixed model with independently qualified historical baselines."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from statistics import fmean
from typing import Any, TextIO

from ._garnet_common import Archive, archive, canonical_hash, cell_losses, read, sensitivity
from ._garnet_mixed_checks import verify
from .garnet_score import CELLS, CORPUS, MODELS, lineage, score

__all__ = ["compare", "main"]


def compare(directory: Path | Archive, receipts: Path) -> dict[str, Any]:
    """Check every receipt and compute paired historical scores and interval coverage.

    One capture serves the baseline score and this comparison, so each logical file is read once.
    """
    source = archive(directory)
    baseline = score(source)
    packs = [source.read(f"epoch-{i:02d}.label.json") for i in range(1, 13)]
    if canonical_hash(packs) != CORPUS:
        raise ValueError("label corpus mismatch")
    labels = [pack["label"] for pack in packs]
    registry = read(receipts)
    if set(registry) != {row["calibration"] for row in labels[1:]}:
        raise ValueError("incomplete candidate receipt roster")
    deltas: dict[str, list[float]] = {m: [] for m in MODELS}
    paired: dict[str, list[dict[str, float]]] = {m: [] for m in ("mixed", *MODELS)}
    calibration: dict[tuple[str, int], list[tuple[float, float]]] = {}
    widths: dict[str, list[float]] = {k: [] for k in CELLS}
    hits = {k: 0 for k in CELLS}
    fallback: list[dict[str, float]] = []
    rows: list[dict[str, Any]] = []
    issued = 0
    for i, target in enumerate(labels[1:], 1):
        history = labels[:i]
        cal = target["calibration"]
        ps, intervals = verify(
            source.raw(f"epoch-{i + 1:02d}.mixed.json"),
            registry[cal],
            lineage(history, target, packs[i]["design"]),
            history,
        )
        base = baseline["epochs"][i - 1]["scores"]
        metrics = None
        cells: dict[str, dict[str, object]] = {}
        if ps is not None:
            issued += 1
            metrics = cell_losses(ps, target["cells"])
            for k, p in ps.items():
                count = target["cells"][k]["leaked"]
                low, high = intervals[k]["observed_count"]
                hits[k] += int(low <= count <= high)
                widths[k].append((high - low) / 12288)
                calibration.setdefault((k, min(int(p * 10), 9)), []).append((p, count / 12288))
                cells[k] = {
                    "probability": p,
                    "observed_count": count,
                    "observed_interval": [low, high],
                    "latent_risk_interval": intervals[k]["latent_risk"],
                }
            if all(base[m] is not None for m in MODELS):
                paired["mixed"].append(metrics)
                for m in MODELS:
                    paired[m].append(base[m])
                    deltas[m].append(metrics["log_loss"] - base[m]["log_loss"])
        pooled = {
            k: (sum(h["cells"][k]["leaked"] for h in history) + 0.5) / (i * 12288 + 1)
            for k in CELLS
        }
        fallback.append(metrics or cell_losses(pooled, target["cells"]))
        rows.append(
            {
                "epoch": i + 1,
                "calibration": cal,
                "mixed": metrics,
                "cells": cells,
                "baselines": base,
            }
        )

    def means(v: list[dict[str, float]]) -> dict[str, float | None]:
        return {k: fmean(row[k] for row in v) if v else None for k in ("log_loss", "brier")}

    return {
        "profile": "garnet-mixed-score.v1",
        "mode": "historical_replay",
        "corpus_sha256": CORPUS,
        "enrolled": 12,
        "warmup": 1,
        "eligible": 11,
        "issued": issued,
        "abstained": 11 - issued,
        "common_support": len(paired["mixed"]),
        "paired_means": {m: means(v) for m, v in paired.items()},
        "mixed_minus_baseline": {
            m: sensitivity(v, contiguous=len(v) == 11) for m, v in deltas.items()
        },
        "fallback_pooled": means(fallback),
        "observed_intervals": {
            "level": 0.9,
            "hits": sum(hits.values()),
            "total": issued * 4,
            "per_cell": {
                k: {
                    "hits": hits[k],
                    "total": issued,
                    "mean_fraction_width": fmean(widths[k]) if widths[k] else None,
                }
                for k in CELLS
            },
        },
        "calibration": [
            {
                "cell": k,
                "decile": b,
                "epochs": len(v),
                "forecast": fmean(a for a, _ in v),
                "observed": fmean(y for _, y in v),
            }
            for (k, b), v in sorted(calibration.items())
        ],
        "epochs": rows,
    }


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Read independent prediction receipts and opened target labels.

    Parameters
    ----------
    argv : sequence of str or None, optional
        ``DIRECTORY RECEIPTS``, the retained archive and the receipt roster. Defaults to the process arguments.
    output : text stream or None, optional
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        0 with the comparison report; 2 with an ``inadmissible`` report naming the
        reason. A malformed invocation exits 2 through the argument parser.

    Examples
    --------
    An input that cannot be read is refused with a stated reason:

    >>> import io
    >>> stream = io.StringIO()
    >>> main(["missing-archive", "missing-receipts.json"], output=stream)
    2
    >>> stream.getvalue().splitlines()
    ['{"status": "inadmissible", "reason": "cannot read benchmark input"}']
    """
    stream = sys.stdout if output is None else output
    p = argparse.ArgumentParser(prog="scpn-qc-bench garnet-mixed compare", description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("receipts", type=Path)
    args = p.parse_args(argv)
    try:
        result = compare(args.directory, args.receipts)
    except (OSError, ValueError) as exc:
        reason = str(exc) if isinstance(exc, ValueError) else "cannot read benchmark input"
        stream.write(json.dumps({"status": "inadmissible", "reason": reason}) + "\n")
        return 2
    stream.write(json.dumps(result, sort_keys=True, allow_nan=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
