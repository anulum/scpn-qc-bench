# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN-QC-BENCH — offline decoder timing
"""Audit decoder feedback timing on an explicit capture window."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import TextIO

from ._timing_records import (
    Round,
    digest,
    document,
    fields,
    identifier,
    integer,
    is_array,
    read_file,
    rounds,
)

__all__ = ["analyze", "main"]

#: Identifier of the JSON Schema of the report, hosted in ``schemas/`` and packaged.
SCHEMA_ID = "scpn_qc_bench.decode_timing_report.v1"


def _summary(samples: list[int]) -> dict[str, int | None]:
    ordered = sorted(samples)
    count = len(samples)
    result: dict[str, int | None] = {"count": count}
    for pct in (50, 95, 99):
        rank = (count * pct + 99) // 100
        result[f"p{pct}_ns"] = ordered[rank - 1] if count else None
    return result


def _peak(intervals: Iterable[tuple[int, int | None]], start: int, end: int) -> int:
    changes: Counter[int] = Counter()
    for a, b in intervals:
        left, right = max(start, a), end if b is None else min(end, b)
        if left < right:
            changes[left] += 1
            changes[right] -= 1
    peak = current = 0
    for stamp in sorted(changes):
        current += changes[stamp]
        peak = max(peak, current)
    return peak


def _deadline(row: Round, end: int) -> str:
    if row.applied is None and row.deadline >= end:
        return "censored"
    if row.applied is None or row.applied > row.deadline:
        return "missed"
    return "on_time"


def _results(records: list[Round], start: int, end: int, complete: bool) -> dict[str, object]:
    rows: list[dict[str, object]] = []
    waits: list[int] = []
    services: list[int] = []
    latencies: list[int] = []
    decisions: Counter[str] = Counter()
    for row in records:
        if row.ready < start:
            continue
        wait = row.start - row.ready if row.start is not None else None
        service = (
            row.finish - row.start if row.finish is not None and row.start is not None else None
        )
        latency = row.applied - row.ready if row.applied is not None else None
        if wait is not None:
            waits.append(wait)
        if service is not None:
            services.append(service)
        if latency is not None:
            latencies.append(latency)
        status = _deadline(row, end)
        decisions[status] += 1
        rows.append(
            dict(
                round_id=row.round_id,
                attempt_id=row.attempt_id,
                queue_wait_ns=wait,
                service_ns=service,
                latency_ns=latency,
                deadline_status=status,
            )
        )
    misses, on_time, censored = decisions["missed"], decisions["on_time"], decisions["censored"]
    denominator = misses + on_time
    applied_count = sum(row.applied is not None and row.applied >= start for row in records)
    initial = sum(
        row.ready < start and (row.applied is None or row.applied >= start) for row in records
    )
    outstanding = sum(row.applied is None for row in records)
    peak = _peak(((row.ready, row.applied) for row in records), start, end)
    return dict(
        rounds=rows,
        arrival_count=len(rows),
        warmup_excluded=len(records) - len(rows),
        observed_applications=applied_count,
        missing_applications=len(rows) - len(latencies),
        capture_duration_ns=end - start,
        applications_per_second=applied_count * 10**9 / (end - start) if complete else None,
        on_time=on_time,
        missed=misses,
        censored=censored,
        adjudicated=denominator,
        miss_fraction=misses / denominator if denominator else None,
        queue_wait=_summary(waits),
        service=_summary(services),
        end_to_end=_summary(latencies),
        initial_outstanding=initial if complete else None,
        final_outstanding=outstanding if complete else None,
        peak_outstanding=peak if complete else None,
    )


def _join(
    raw: bytes, trace: dict[str, object], trace_sha: str, cohort: dict[tuple[str, str], str]
) -> dict[str, object]:
    side = document(
        raw,
        "decode-logical-rounds.v1",
        "source_sha256 trace_sha256 run_sha256 config_sha256 decoder_revision producer evidence denominator outcomes",
    )
    if side["trace_sha256"] != trace_sha or any(
        side[k] != trace[k] for k in ("run_sha256", "config_sha256", "decoder_revision")
    ):
        raise ValueError("logical outcomes refer to different trace, run or decoder configuration")
    producer = identifier(side["producer"])
    if (
        side["evidence"] not in ("simulated", "measured")
        or side["denominator"] != "single_round_trial"
    ):
        raise ValueError("unsupported logical evidence or denominator")
    outcomes = side["outcomes"]
    if not is_array(outcomes) or len(outcomes) != len(cohort):
        raise ValueError("logical outcomes must cover the arrival cohort")
    pending = cohort.copy()
    groups = {
        k: {"failed": 0, "succeeded": 0, "unknown": 0} for k in ("on_time", "missed", "censored")
    }
    failures = observed = 0
    for entry in outcomes:
        outcome = fields(entry, "round_id attempt_id failed")
        key = identifier(outcome["round_id"]), identifier(outcome["attempt_id"])
        if key not in pending:
            raise ValueError("unknown or repeated logical outcome")
        group = groups[pending.pop(key)]
        failed = outcome["failed"]
        if failed is not None:
            if type(failed) is not bool:
                raise ValueError("expected boolean or null logical outcome")
            observed += 1
            failures += int(failed)
            group["failed" if failed else "succeeded"] += 1
        else:
            group["unknown"] += 1
    return dict(
        source_sha256=digest(side["source_sha256"]),
        producer=producer,
        evidence=side["evidence"],
        denominator="single_round_trial",
        by_deadline=groups,
        failures=failures,
        observed=observed,
        unknown=len(cohort) - observed,
        failure_fraction=failures / observed if observed else None,
        artifact_sha256=hashlib.sha256(raw).hexdigest(),
    )


def analyze(trace: bytes, clock: bytes, logical: bytes | None = None) -> dict[str, object]:
    """Return timing statistics and optional paired logical results from original JSON bytes.

    All timestamps must refer to the supplied monotonic clock epoch. Invalid
    evidence raises ValueError before a timing report is returned.
    """
    data = document(
        trace,
        "decode-timing.v1",
        "session_id decoder_revision run_sha256 config_sha256 clock_sha256 "
        "permissions_ref scope warmup_start_ns capture_start_ns capture_end_ns initial_complete parallelism rounds",
    )
    snapshot = document(
        clock,
        "decode-clock.v1",
        "clock_id epoch calibration_ref resolution_ns unit monotonic aligned",
    )
    if (
        snapshot["unit"] != "ns"
        or snapshot["monotonic"] is not True
        or snapshot["aligned"] is not True
    ):
        raise ValueError("expected aligned monotonic nanosecond clock")
    clock_sha = hashlib.sha256(clock).hexdigest()
    if data["clock_sha256"] != clock_sha:
        raise ValueError("clock snapshot digest mismatch")
    meta = {k: identifier(data[k]) for k in ("session_id", "decoder_revision", "permissions_ref")}
    for k in ("run_sha256", "config_sha256"):
        meta[k] = digest(data[k])
    clock_meta = {k: identifier(snapshot[k]) for k in ("clock_id", "epoch", "calibration_ref")}
    resolution = integer(snapshot["resolution_ns"], 1)
    warmup, start, end = (
        integer(data[k]) for k in ("warmup_start_ns", "capture_start_ns", "capture_end_ns")
    )
    complete = data["initial_complete"]
    if (
        not warmup <= start < end
        or type(complete) is not bool
        or data["scope"] not in ("synthetic", "host")
    ):
        raise ValueError("invalid capture window, scope or backlog declaration")
    workers = integer(data["parallelism"], 1)
    records = rounds(data["rounds"], warmup, end)
    service = [(row.start, row.finish) for row in records if row.start is not None]
    if _peak(service, warmup, end) > workers:
        raise ValueError("service overlap exceeds declared parallelism")
    trace_sha = hashlib.sha256(trace).hexdigest()
    cohort = {
        (row.round_id, row.attempt_id): _deadline(row, end) for row in records if row.ready >= start
    }
    joined = _join(logical, data, trace_sha, cohort) if logical is not None else None
    return dict(
        profile="decode-timing-report.v1",
        **meta,
        scope=data["scope"],
        trace_sha256=trace_sha,
        clock_sha256=clock_sha,
        clock=clock_meta | {"resolution_ns": resolution},
        warmup_start_ns=warmup,
        capture_start_ns=start,
        capture_end_ns=end,
        initial_complete=complete,
        parallelism=workers,
        observed_service_peak=_peak(service, start, end),
        timing=_results(records, start, end, complete),
        logical=joined,
    )


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Read a decoder trace, clock snapshot and optional logical-outcome sidecar.

    Parameters
    ----------
    argv : sequence of str or None, optional
        ``TRACE CLOCK [--logical LOGICAL]``. Defaults to the process arguments.
    output : text stream or None, optional
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        0 with the timing report; 2 with an ``inadmissible`` report naming the reason.
        A malformed invocation exits 2 through the argument parser.

    Examples
    --------
    An input that cannot be read is refused with a stated reason:

    >>> import io
    >>> stream = io.StringIO()
    >>> main(["missing-trace.json", "missing-clock.json"], output=stream)
    2
    >>> stream.getvalue().splitlines()
    ['{"status": "inadmissible", "reason": "cannot read input"}']
    """
    stream = sys.stdout if output is None else output
    parser = argparse.ArgumentParser(prog="scpn-qc-bench decode-timing audit", description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("clock", type=Path)
    parser.add_argument("--logical", type=Path)
    args = parser.parse_args(argv)
    try:
        result = analyze(
            read_file(args.trace),
            read_file(args.clock),
            read_file(args.logical) if args.logical is not None else None,
        )
    except (ValueError, OSError) as exc:
        reason = "cannot read input" if isinstance(exc, OSError) else str(exc)
        stream.write(json.dumps({"status": "inadmissible", "reason": reason}) + "\n")
        return 2
    stream.write(json.dumps(result, sort_keys=True, allow_nan=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
