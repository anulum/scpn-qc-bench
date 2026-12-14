# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN-QC-BENCH — offline decoder timing tests
"""Tests of the decoder timing audit: arithmetic, refusals and the logical join."""

from __future__ import annotations

import hashlib
import io
import json
import os
import runpy
import sys
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from scpn_qc_bench import decode_timing
from scpn_qc_bench._timing_records import integer, rounds
from scpn_qc_bench.decode_timing import SCHEMA_ID, analyze, main

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples/decode-timing"
TRACE = (EX / "trace.json").read_bytes()
CLOCK = (EX / "clock.json").read_bytes()
LOGICAL = (EX / "logical.json").read_bytes()
SCHEMA_PATH = ROOT / "schemas" / f"{SCHEMA_ID}.schema.json"


def _report(trace: bytes, clock: bytes = CLOCK, logical: bytes | None = None) -> dict[str, Any]:
    return analyze(trace, clock, logical)


def _trace(**changes: object) -> bytes:
    return json.dumps(json.loads(TRACE) | changes).encode()


def _timing(rows: list[dict[str, object]], **options: object) -> dict[str, Any]:
    timing: dict[str, Any] = _report(_trace(rounds=rows, **options))["timing"]
    return timing


def _job(
    i: int, ready: int, start: int | None, finish: int | None, applied: int | None, deadline: int
) -> dict[str, object]:
    return dict(
        round_id=f"r{i}",
        attempt_id=f"a{i}",
        ready_ns=ready,
        start_ns=start,
        finish_ns=finish,
        applied_ns=applied,
        deadline_ns=deadline,
    )


def _run(arguments: list[str]) -> tuple[int, str]:
    stream = io.StringIO()
    return main(arguments, output=stream), stream.getvalue()


def _logical(**changes: object) -> bytes:
    return json.dumps(json.loads(LOGICAL) | changes).encode()


def test_reference_example_through_the_entry_point_and_the_library() -> None:
    """The entry point prints the library's report for the reference example."""
    arguments = [
        str(EX / "trace.json"),
        str(EX / "clock.json"),
        "--logical",
        str(EX / "logical.json"),
    ]
    code, text = _run(arguments)
    report = json.loads(text)
    assert code == 0
    assert report == _report(TRACE, CLOCK, LOGICAL)
    assert text == json.dumps(report, sort_keys=True, allow_nan=False) + "\n"
    timing = report["timing"]
    assert [timing[k] for k in ("on_time", "missed", "censored", "adjudicated")] == [2, 1, 0, 3]
    assert [
        timing[k] for k in ("peak_outstanding", "final_outstanding", "applications_per_second")
    ] == [2, 0, 750000]
    assert timing["end_to_end"] == dict(count=3, p50_ns=1500, p95_ns=1500, p99_ns=1500)
    assert timing["service"]["p50_ns"] == 1400
    assert timing["queue_wait"]["p99_ns"] == 0
    assert (report["logical"]["observed"], report["logical"]["failures"]) == (3, 1)
    assert (
        report["logical"]["source_sha256"]
        == hashlib.sha256((EX / "observations.json").read_bytes()).hexdigest()
    )
    assert _report(TRACE)["logical"] is None


def test_entry_point_reports_inadmissible_and_unreadable_inputs(tmp_path: Path) -> None:
    """A wrong sidecar and an unreadable path both exit 2 with a stated reason."""
    code, text = _run(
        [str(EX / "trace.json"), str(EX / "clock.json"), "--logical", str(EX / "clock.json")]
    )
    assert (code, json.loads(text)["status"]) == (2, "inadmissible")
    code, text = _run([str(tmp_path / "absent.json"), str(EX / "clock.json")])
    assert (code, json.loads(text)) == (
        2,
        {"status": "inadmissible", "reason": "cannot read input"},
    )
    code, text = _run([str(tmp_path), str(EX / "clock.json")])
    assert (code, json.loads(text)["status"]) == (2, "inadmissible")


def test_entry_point_defaults_to_standard_output(capsys: pytest.CaptureFixture[str]) -> None:
    """Without a stream the report goes to standard output."""
    assert main([str(EX / "trace.json"), str(EX / "clock.json")]) == 0
    assert json.loads(capsys.readouterr().out)["profile"] == "decode-timing-report.v1"


def test_module_runs_as_a_script(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``python -m scpn_qc_bench.decode_timing`` exits with the entry point's code."""
    monkeypatch.setattr(
        sys, "argv", ["decode_timing", str(EX / "trace.json"), str(EX / "clock.json")]
    )
    monkeypatch.delitem(sys.modules, decode_timing.__name__)
    with pytest.raises(SystemExit) as raised:
        runpy.run_module(decode_timing.__name__, run_name="__main__")
    assert raised.value.code == 0
    assert json.loads(capsys.readouterr().out)["scope"] == "synthetic"


def test_input_size_limit_is_exact(tmp_path: Path) -> None:
    """A document of exactly 4 MiB is read; one byte more is refused."""
    source = tmp_path / "capture.json"
    for size, expected in ((4 * 1024**2, 0), (4 * 1024**2 + 1, 2)):
        source.write_bytes(TRACE.ljust(size, b" "))
        assert _run([str(source), str(EX / "clock.json")])[0] == expected


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="named pipes are not available here")
def test_named_pipe_is_refused_without_blocking(tmp_path: Path) -> None:
    """A named pipe is not a regular file and is refused at once."""
    fifo = tmp_path / "events"
    os.mkfifo(fifo)
    code, text = _run([str(fifo), str(EX / "clock.json")])
    assert (code, json.loads(text)) == (
        2,
        {"status": "inadmissible", "reason": "expected regular file"},
    )


def test_warmup_boundary_ties_and_zero_duration() -> None:
    """Rounds before the capture start are excluded; ties at the boundary count once."""
    rows = [
        _job(0, 0, 0, 1, 2, 2),
        _job(1, 1, 1, 2, 4, 4),
        _job(2, 4, 4, 4, 4, 4),
        _job(3, 4, 5, 7, 8, 7),
    ]
    timing = _timing(rows, capture_start_ns=4, capture_end_ns=10)
    names = (
        "warmup_excluded",
        "arrival_count",
        "observed_applications",
        "initial_outstanding",
        "peak_outstanding",
        "final_outstanding",
    )
    assert [timing[k] for k in names] == [2, 2, 3, 1, 1, 0]
    assert timing["queue_wait"]["p95_ns"] == 1
    assert timing["service"]["p50_ns"] == 0
    assert timing["end_to_end"]["p95_ns"] == 4


def test_missing_events_and_exclusive_end() -> None:
    """Missing events are counted, and a deadline at the window end is censored."""
    rows = [
        _job(0, 0, 1, 2, None, 9),
        _job(1, 2, 4, None, None, 10),
        _job(2, 3, None, None, None, 12),
    ]
    timing = _timing(rows, capture_end_ns=10)
    assert [timing[k] for k in ("missed", "censored", "adjudicated", "missing_applications")] == [
        1,
        2,
        1,
        3,
    ]
    assert timing["end_to_end"] == dict(count=0, p50_ns=None, p95_ns=None, p99_ns=None)
    assert timing["service"]["count"] == 1
    assert timing["queue_wait"]["count"] == 2
    assert (timing["peak_outstanding"], timing["final_outstanding"]) == (3, 3)
    partial = _timing(rows, capture_end_ns=10, initial_complete=False)
    for key in (
        "applications_per_second",
        "initial_outstanding",
        "final_outstanding",
        "peak_outstanding",
    ):
        assert partial[key] is None
    assert _timing([_job(0, 0, None, None, None, 10)], capture_end_ns=10)["miss_fraction"] is None


@pytest.mark.parametrize("width", [0, 1, 2, 5])
@pytest.mark.parametrize("boundary", [0, 1, 2, 3])
def test_bursts_against_a_discrete_event_oracle(width: int, boundary: int) -> None:
    """Peak backlog and misses equal a direct count over every instant."""
    rows = [_job(i, i // 3, i // 3, i // 3 + width, i // 3 + width, i // 3 + 2) for i in range(12)]
    timing = _timing(rows, capture_start_ns=boundary, capture_end_ns=12, parallelism=12)
    times = [(i // 3, i // 3 + width, i // 3 + 2) for i in range(12)]
    peak = max(
        sum(ready <= instant < applied for ready, applied, _ in times)
        for instant in range(boundary, 12)
    )
    assert timing["peak_outstanding"] == peak
    assert timing["missed"] == sum(
        ready >= boundary and applied > deadline for ready, applied, deadline in times
    )


@pytest.mark.parametrize(
    "patch",
    [
        dict(parallelism=1),
        dict(clock_sha256="0" * 64),
        dict(initial_complete=1),
        dict(rounds=[]),
        dict(rounds="none"),
        dict(scope="device"),
        dict(session_id=""),
        dict(parallelism=True),
        dict(warmup_start_ns=1),
        dict(run_sha256="unspecified"),
        dict(profile="decode-timing.v2"),
    ],
)
def test_capture_declarations_are_refused(patch: dict[str, object]) -> None:
    """A capture with a wrong window, clock, scope or identity is refused."""
    with pytest.raises(ValueError):
        _report(_trace(**patch))


@pytest.mark.parametrize(
    "patch",
    [
        dict(start_ns=True),
        dict(applied_ns=4000),
        dict(start_ns=None),
        dict(finish_ns=100),
        dict(deadline_ns=5),
        dict(round_id="r0"),
        dict(attempt_id="a0"),
        dict(ready_ns=4000),
    ],
)
def test_round_records_are_refused(patch: dict[str, object]) -> None:
    """A round with a repeated identity or an out-of-order event is refused."""
    rows = [dict(row) for row in json.loads(TRACE)["rounds"]]
    rows[1].update(patch)
    with pytest.raises(ValueError):
        _timing(rows)


def test_round_order_and_shape_are_checked() -> None:
    """Rounds must arrive in order and carry exactly the timing fields."""
    rows = json.loads(TRACE)["rounds"]
    with pytest.raises(ValueError, match="arrival order"):
        _timing(rows[::-1])
    with pytest.raises(ValueError, match="expected fields"):
        _timing([rows[0] | {"note": "x"}])
    with pytest.raises(ValueError, match="expected fields"):
        _timing(["r0"])  # type: ignore[list-item]


@pytest.mark.parametrize(
    "patch", [dict(unit="us"), dict(aligned=False), dict(monotonic=False), dict(epoch="")]
)
def test_clock_snapshots_are_refused(patch: dict[str, object]) -> None:
    """Only an aligned monotonic nanosecond clock with an identity is accepted."""
    clock = json.dumps(json.loads(CLOCK) | patch).encode()
    with pytest.raises(ValueError):
        _report(_trace(clock_sha256=hashlib.sha256(clock).hexdigest()), clock)


@pytest.mark.parametrize(
    "raw",
    [
        b"\xff",
        b"{" * 2000,
        b"[" * 200000,
        b" " * ((4 << 20) + 1),
        TRACE.replace(b'"scope":', b'"scope": "host", "scope":'),
        b"[]",
    ],
)
def test_malformed_documents_are_refused(raw: bytes) -> None:
    """Bytes that are not one bounded JSON object with unique keys are refused."""
    with pytest.raises(ValueError):
        _report(raw)


def test_document_must_be_bytes() -> None:
    """A decoded string in place of the original bytes is refused."""
    with pytest.raises(ValueError, match="original document bytes"):
        analyze(TRACE.decode(), CLOCK)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "key",
    [
        "run_sha256",
        "config_sha256",
        "trace_sha256",
        "decoder_revision",
        "producer",
        "source_sha256",
    ],
)
def test_logical_sidecar_must_match_the_trace(key: str) -> None:
    """A sidecar bound to another trace, run, decoder or source is refused."""
    with pytest.raises(ValueError):
        _report(TRACE, CLOCK, _logical(**{key: "!"}))


@pytest.mark.parametrize(
    "patch", [dict(evidence="guessed"), dict(denominator="shots"), dict(outcomes="all")]
)
def test_logical_evidence_and_denominator_are_fixed(patch: dict[str, object]) -> None:
    """Only simulated or measured single-round trials over the whole cohort are joined."""
    with pytest.raises(ValueError):
        _report(TRACE, CLOCK, _logical(**patch))


def test_outcome_cohort_and_unknowns() -> None:
    """Outcomes must cover the cohort exactly once; unknown outcomes stay unknown."""
    rows = json.loads(LOGICAL)["outcomes"]
    invalid: list[list[dict[str, object]]] = [
        rows[:-1],
        rows + [rows[0]],
        [rows[0], rows[0], rows[2]],
        [rows[0] | {"attempt_id": "other"}, *rows[1:]],
        [rows[0] | {"failed": 1}, *rows[1:]],
    ]
    for outcomes in invalid:
        with pytest.raises(ValueError):
            _report(TRACE, CLOCK, _logical(outcomes=outcomes))
    permuted = [rows[2], rows[1] | {"failed": False}, rows[0] | {"failed": True}]
    joint = _report(TRACE, CLOCK, _logical(outcomes=permuted))["logical"]
    assert joint["by_deadline"]["missed"] == {"failed": 0, "succeeded": 1, "unknown": 0}
    assert joint["by_deadline"]["on_time"] == {"failed": 1, "succeeded": 1, "unknown": 0}
    unknown = [row | {"failed": None} for row in rows]
    joint = _report(TRACE, CLOCK, _logical(outcomes=unknown))["logical"]
    assert (joint["observed"], joint["unknown"], joint["failure_fraction"]) == (0, 3, None)


def _validator() -> Draft202012Validator:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    assert schema["$id"] == SCHEMA_ID
    return Draft202012Validator(schema)


def test_packaged_schema_equals_repository_schema() -> None:
    """Keep the packaged schema byte-identical to the repository's schema."""
    packaged = resources.files("scpn_qc_bench").joinpath(
        "schemas/decode_timing_report.v1.schema.json"
    )
    assert packaged.read_bytes() == SCHEMA_PATH.read_bytes()


def test_every_report_satisfies_the_schema() -> None:
    """Reports with and without a logical join, missing events and an open backlog validate."""
    validator = _validator()
    missing = [
        _job(0, 0, 1, 2, None, 9),
        _job(1, 2, 4, None, None, 10),
        _job(2, 3, None, None, None, 12),
    ]
    reports = [
        _report(TRACE, CLOCK, LOGICAL),
        _report(TRACE),
        _report(_trace(rounds=missing, capture_end_ns=10)),
        _report(_trace(rounds=missing, capture_end_ns=10, initial_complete=False, scope="host")),
        _report(
            TRACE,
            CLOCK,
            _logical(outcomes=[row | {"failed": None} for row in json.loads(LOGICAL)["outcomes"]]),
        ),
    ]
    for report in reports:
        assert list(validator.iter_errors(report)) == []


@pytest.mark.parametrize(
    "change",
    [
        {"profile": "decode-timing-report.v2"},
        {"scope": "device"},
        {"trace_sha256": "A" * 64},
        {"session_id": ""},
        {"parallelism": 0},
        {"initial_complete": 1},
        {"extra": 1},
        {"logical": {}},
        {"timing": {}},
        {"clock": {"clock_id": "c", "epoch": "e", "calibration_ref": "r", "resolution_ns": 0}},
    ],
)
def test_the_schema_refuses_a_changed_report(change: dict[str, object]) -> None:
    """A report with a changed constant, format or field does not satisfy the schema."""
    report = _report(TRACE, CLOCK, LOGICAL)
    assert list(_validator().iter_errors({**report, **change})) != []
    without = {key: value for key, value in report.items() if key != "timing"}
    assert list(_validator().iter_errors(without)) != []
    status = json.loads(json.dumps(report))
    status["timing"]["rounds"][0]["deadline_status"] = "late"
    assert list(_validator().iter_errors(status)) != []
    tally = json.loads(json.dumps(report))
    tally["logical"]["by_deadline"]["missed"]["failed"] = -1
    assert list(_validator().iter_errors(tally)) != []


def test_capture_window_must_not_be_empty() -> None:
    """A window that ends where it starts is refused as a window, before any round is read."""
    with pytest.raises(ValueError, match="invalid capture window"):
        _report(_trace(capture_end_ns=0))


def test_arrival_at_the_window_end_is_outside_the_window() -> None:
    """The window end is exclusive: a round that becomes ready exactly there is refused."""
    rows = [*json.loads(TRACE)["rounds"], _job(3, 4000, None, None, None, 5000)]
    with pytest.raises(ValueError, match="arrival order, capture or deadline"):
        _timing(rows)
    assert _timing([*rows[:3], _job(3, 3999, None, None, None, 5000)])["arrival_count"] == 4


def test_timing_integers_are_exact_at_their_bounds() -> None:
    """A timing integer is a true integer from its minimum up to 2**63 - 1."""
    assert (integer(0), integer(2**63 - 1), integer(5, 5)) == (0, 2**63 - 1, 5)
    for value in (True, -1, 2**63, "1", 1.0):
        with pytest.raises(ValueError, match="integer outside timing profile"):
            integer(value)
    with pytest.raises(ValueError, match="integer outside timing profile"):
        integer(4, 5)


def test_round_count_limit_is_exact() -> None:
    """Exactly 8,192 rounds are read; one more, or none, is refused."""
    rows = [_job(i, i, None, None, None, i) for i in range(8193)]
    assert len(rounds(rows[:8192], 0, 10**6)) == 8192
    for value in (rows, []):
        with pytest.raises(ValueError, match="expected 1 to 8192 round records"):
            rounds(value, 0, 10**6)
