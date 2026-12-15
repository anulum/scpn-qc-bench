# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN-QC-BENCH — offline decoder timing
"""Bounded parsing of local timing-exchange documents."""

from __future__ import annotations

import json
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import TypeIs

MAX_BYTES = 4 * 1024 * 1024


def is_object(value: object) -> TypeIs[dict[str, object]]:
    """Return whether ``value`` is a JSON object.

    JSON parsing gives every key of an object as a string, so only the container is checked.
    """
    return isinstance(value, dict)


def is_array(value: object) -> TypeIs[list[object]]:
    """Return whether ``value`` is a JSON array."""
    return isinstance(value, list)


def is_number(value: object) -> TypeIs[int | float]:
    """Return whether ``value`` is a JSON number; a boolean is not a number."""
    return type(value) in (int, float)


def is_numbers(value: object) -> TypeIs[list[int | float]]:
    """Return whether ``value`` is a JSON array of numbers; a boolean is not a number."""
    return is_array(value) and all(type(item) in (int, float) for item in value)


def is_integers(value: object) -> TypeIs[list[int]]:
    """Return whether ``value`` is a JSON array of integers; a boolean is not an integer."""
    return is_array(value) and all(type(item) is int for item in value)


def read_file(path: Path) -> bytes:
    """Read one bounded regular input from its opened file descriptor."""
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("expected regular file")
        with open(fd, "rb", closefd=False) as stream:
            return stream.read(MAX_BYTES + 1)
    finally:
        os.close(fd)


def fields(value: object, names: str) -> dict[str, object]:
    if not is_object(value) or set(value) != set(names.split()):
        raise ValueError(f"expected fields: {names}")
    return value


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, val in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = val
    return result


def document(raw: object, profile: str, names: str) -> dict[str, object]:
    if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
        raise ValueError("expected original document bytes within 4 MiB")
    try:
        parsed = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    except (UnicodeError, RecursionError, json.JSONDecodeError) as exc:
        raise ValueError("invalid UTF-8 JSON") from exc
    result = fields(parsed, "profile " + names)
    if result["profile"] != profile:
        raise ValueError("unsupported profile")
    return result


def identifier(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", value):
        raise ValueError("invalid identifier")
    return value


def digest(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{64}", value):
        raise ValueError("invalid SHA-256")
    return value


def integer(value: object, minimum: int = 0) -> int:
    if type(value) is not int or not minimum <= value < 2**63:
        raise ValueError("integer outside timing profile")
    return value


@dataclass(frozen=True)
class Round:
    round_id: str
    attempt_id: str
    ready: int
    start: int | None
    finish: int | None
    applied: int | None
    deadline: int


def rounds(value: object, warmup: int, end: int) -> list[Round]:
    if not is_array(value) or not 1 <= len(value) <= 8192:
        raise ValueError("expected 1 to 8192 round records")
    records: list[Round] = []
    round_ids: set[str] = set()
    attempts: set[str] = set()
    previous = warmup
    for entry in value:
        row = fields(
            entry, "round_id attempt_id ready_ns start_ns finish_ns applied_ns deadline_ns"
        )
        rid, aid = identifier(row["round_id"]), identifier(row["attempt_id"])
        if rid in round_ids or aid in attempts:
            raise ValueError("repeated round or attempt")
        round_ids.add(rid)
        attempts.add(aid)
        ready, deadline = integer(row["ready_ns"]), integer(row["deadline_ns"])
        if not previous <= ready < end or deadline < ready:
            raise ValueError("invalid arrival order, capture or deadline")
        previous = ready
        times = [
            None if row[k] is None else integer(row[k])
            for k in ("start_ns", "finish_ns", "applied_ns")
        ]
        start, finish, applied = times
        prior: int | None = ready
        for stamp in times:
            if stamp is not None and (prior is None or not prior <= stamp < end):
                raise ValueError("missing, out-of-order or out-of-window event")
            prior = stamp
        records.append(Round(rid, aid, ready, start, finish, applied, deadline))
    return records
