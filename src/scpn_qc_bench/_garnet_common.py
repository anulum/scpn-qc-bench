# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN-QC-BENCH — shared Garnet corpus helpers
"""Helpers the Garnet scores share: bounded JSON decoding, canonical hashing, losses and paired sensitivity."""

from __future__ import annotations

import hashlib
import json
import math
import random
from pathlib import Path
from statistics import fmean
from typing import Any

from ._timing_records import is_object, read_file

__all__ = [
    "Archive",
    "archive",
    "canonical_hash",
    "cell_losses",
    "decode",
    "read",
    "sensitivity",
    "unique_members",
]


def unique_members(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Build one JSON object and refuse a repeated member."""
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON member")
    return obj


def decode(raw: bytes) -> dict[str, Any]:
    """Decode one bounded JSON object of at most 4 MiB with unique members."""
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("benchmark input exceeds 4 MiB")
    try:
        obj = json.loads(raw.decode("utf8"), object_pairs_hook=unique_members)
    except RecursionError as exc:
        raise ValueError("nested input exceeds limit") from exc
    if not is_object(obj):
        raise ValueError("expected a JSON object")
    return obj


def read(path: Path) -> dict[str, Any]:
    """Read and decode one bounded regular input file."""
    return decode(read_file(path))


class Archive:
    """One capture of a replay directory: every file is read at most once, bounded.

    A score reads a logical file through :meth:`read` or :meth:`raw` as often as it needs; the
    bytes come from the first read, and :meth:`read` decodes them afresh each time, so no
    calculation can change another's view. A file replaced after its first read does not change
    this run; a fresh capture sees the new bytes.

    Parameters
    ----------
    directory : pathlib.Path
        The retained replay archive.
    """

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self._bytes: dict[str, bytes] = {}

    def raw(self, name: str) -> bytes:
        """Return the bytes of ``name``, read once.

        Parameters
        ----------
        name : str
            File name inside the archive directory.

        Returns
        -------
        bytes
            The bytes captured at the first read.
        """
        if name not in self._bytes:
            self._bytes[name] = read_file(self.directory / name)
        return self._bytes[name]

    def read(self, name: str) -> dict[str, Any]:
        """Return a fresh decoding of the captured bytes of ``name``.

        Parameters
        ----------
        name : str
            File name inside the archive directory.

        Returns
        -------
        dict
            The decoded JSON object, owned by the caller.
        """
        return decode(self.raw(name))


def archive(source: Path | Archive) -> Archive:
    """Return ``source`` when it is already a capture, else a new capture of the directory.

    Parameters
    ----------
    source : pathlib.Path or Archive
        A replay directory, or a capture made by the caller.

    Returns
    -------
    Archive
        The capture every calculation of one invocation shares.
    """
    return source if isinstance(source, Archive) else Archive(source)


def canonical_hash(value: object) -> str:
    """Return the SHA-256 of the canonical JSON form of ``value``: sorted keys, no spaces."""
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def cell_losses(prob: dict[str, float], cells: dict[str, Any]) -> dict[str, float]:
    """Return the mean log loss and Brier score of four-cell probabilities against observed counts."""
    logs: list[float] = []
    briers: list[float] = []
    for k, p in prob.items():
        y = cells[k]["leaked"] / cells[k]["shots"]
        logs.append(-y * math.log(p) - (1 - y) * math.log1p(-p))
        briers.append(y * (1 - p) ** 2 + (1 - y) * p**2)
    return {"log_loss": fmean(logs), "brier": fmean(briers)}


def sensitivity(delta: list[float], *, contiguous: bool) -> dict[str, Any]:
    """State what a paired-difference sample supports: mean, leave-one-out range, block interval."""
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
        samples: list[float] = []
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
