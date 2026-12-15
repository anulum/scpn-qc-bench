# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN-QC-BENCH — historical IQM parity benchmark tests
"""Tests of the baseline scorer on the retained historical Garnet replay archive."""

from __future__ import annotations

import hashlib
import io
import json
import runpy
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from scpn_qc_bench import garnet_score
from scpn_qc_bench._garnet_common import decode, sensitivity
from scpn_qc_bench.garnet_score import main, score

ARCHIVE: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures/garnet_archive.json").read_text(encoding="utf-8")
)
ABSTAIN = {"status": "abstain", "reason": "model_withdrawn"}


@pytest.fixture
def directory(tmp_path: Path) -> Path:
    """Write the retained archive, byte for byte, into a fresh directory."""
    for name, text in ARCHIVE["files"].items():
        (tmp_path / name).write_bytes(text.encode("utf-8"))
    return tmp_path


def _edit(directory: Path, name: str, change: Callable[[Any], None]) -> None:
    path = directory / name
    value = json.loads(path.read_bytes())
    change(value)
    path.write_text(json.dumps(value), encoding="utf-8")


def _withdraw(directory: Path, epoch: int, method: str) -> None:
    _edit(directory, f"epoch-{epoch:02d}.{method}.json", lambda o: o.__setitem__("output", ABSTAIN))


def _run(arguments: list[str]) -> tuple[int, str]:
    stream = io.StringIO()
    return main(arguments, output=stream), stream.getvalue()


def test_reference_archive_reproduces_the_retained_report(directory: Path) -> None:
    """The entry point prints, byte for byte, the report retained with the archive."""
    code, text = _run([str(directory)])
    assert code == 0
    assert hashlib.sha256(text.encode()).hexdigest() == ARCHIVE["reports_sha256"]["score"]
    report = score(directory)
    assert text == json.dumps(report, sort_keys=True, allow_nan=False) + "\n"
    assert (report["paired_epochs"], report["scored_main_shots"]) == (11, 11 * 4 * 12288)
    assert report["issued"] == {"last_epoch": 11, "pooled_past": 11}
    low, high = report["pooled_minus_last"]["block_interval"]
    assert low <= report["pooled_minus_last"]["mean"] <= high


def test_one_withdrawn_forecast_leaves_the_paired_cohort(directory: Path) -> None:
    """A withdrawn forecast is not scored, falls back to the pooled loss and breaks contiguity."""
    reference = score(directory)
    _withdraw(directory, 5, "last_epoch")
    report = score(directory)
    assert report["issued"] == {"last_epoch": 10, "pooled_past": 11}
    assert (report["paired_epochs"], report["scored_main_shots"]) == (10, 10 * 4 * 12288)
    row = report["epochs"][3]
    assert (row["epoch"], row["scores"]["last_epoch"], row["pooled_minus_last"]) == (5, None, None)
    assert report["pooled_minus_last"]["block_interval"] is None
    pooled = reference["epochs"][3]["scores"]["pooled_past"]["log_loss"]
    others = [r["scores"]["last_epoch"]["log_loss"] for r in reference["epochs"] if r["epoch"] != 5]
    assert report["fallback_pooled_log_loss"]["last_epoch"] == pytest.approx(
        (sum(others) + pooled) / 11
    )


def test_no_issued_forecast_gives_no_paired_statistics(directory: Path) -> None:
    """With every forecast withdrawn nothing is paired and the means are absent, not zero."""
    for epoch in range(2, 13):
        for method in ("last_epoch", "pooled_past"):
            _withdraw(directory, epoch, method)
    report = score(directory)
    assert (report["paired_epochs"], report["calibration"]) == (0, [])
    assert report["paired_means"]["pooled_past"] == {"log_loss": None, "brier": None}
    assert report["pooled_minus_last"] == {
        "mean": None,
        "leave_one_out_range": None,
        "block_interval": None,
    }
    assert (
        report["fallback_pooled_log_loss"]["last_epoch"]
        == report["fallback_pooled_log_loss"]["pooled_past"]
    )


def test_corrupted_label_is_refused(directory: Path) -> None:
    """One changed count moves the corpus digest and the archive is refused."""
    _edit(
        directory,
        "epoch-12.label.json",
        lambda o: o["label"]["cells"]["d8_even"].__setitem__("leaked", 1),
    )
    with pytest.raises(ValueError, match="corpus"):
        score(directory)


def test_wrong_forecast_or_mode_is_refused(directory: Path) -> None:
    """A changed probability, another mode or a non-object output is refused."""
    name = "epoch-02.pooled_past.json"
    _edit(directory, name, lambda o: o["output"]["probabilities"].__setitem__("d8_even", 0.5))
    with pytest.raises(ValueError, match="baseline"):
        score(directory)
    _edit(directory, name, lambda o: o.__setitem__("mode", "prospective"))
    with pytest.raises(ValueError, match="lineage"):
        score(directory)
    _edit(directory, name, lambda o: o.update(mode="historical_replay", output="forecast"))
    with pytest.raises(ValueError, match="lineage"):
        score(directory)


def test_sensitivity_states_what_the_sample_supports() -> None:
    """Fewer than two deltas give a mean only; a block interval needs four contiguous deltas."""
    assert sensitivity([], contiguous=True) == {
        "mean": None,
        "leave_one_out_range": None,
        "block_interval": None,
    }
    assert sensitivity([0.5], contiguous=True)["mean"] == 0.5
    short = sensitivity([1.0, 2.0, 4.0], contiguous=True)
    assert (short["leave_one_out_range"], short["block_interval"]) == ([1.5, 3.0], None)
    assert sensitivity([1.0, 2.0, 3.0, 4.0], contiguous=False)["block_interval"] is None
    low, high = sensitivity([1.0, 2.0, 3.0, 4.0], contiguous=True)["block_interval"]
    assert 1.0 <= low <= high <= 4.0
    assert sensitivity([1.0, 3.0], contiguous=True)["leave_one_out_range"] == [1.0, 3.0]


def test_wire_size_limit_is_exact() -> None:
    """A record of exactly 4 MiB is decoded; the limit refuses only what exceeds it."""
    assert decode(b'{"a": 1}'.ljust(4 * 1024 * 1024)) == {"a": 1}


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        (b" " * (4 * 1024 * 1024 + 1), "exceeds 4 MiB"),
        (b"[" * 200000, "nested input"),
        (b"[]", "expected a JSON object"),
        (b'{"a": 1, "a": 2}', "duplicate JSON member"),
    ],
)
def test_wire_records_are_bounded_objects_with_unique_members(raw: bytes, reason: str) -> None:
    """Oversized, deeply nested, non-object or duplicate-member input is refused."""
    with pytest.raises(ValueError, match=reason):
        decode(raw)


def test_entry_point_reports_refusals(
    directory: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A refused archive and an unreadable one exit 2 with a stated reason."""
    assert main([str(directory)]) == 0
    assert json.loads(capsys.readouterr().out)["profile"] == "garnet-historical-score.v1"
    code, text = _run([str(tmp_path / "absent")])
    assert (code, json.loads(text)) == (
        2,
        {"status": "inadmissible", "reason": "missing or unreadable benchmark input"},
    )
    (directory / "epoch-01.label.json").write_bytes(b"[]")
    code, text = _run([str(directory)])
    assert (code, json.loads(text)) == (
        2,
        {"status": "inadmissible", "reason": "expected a JSON object"},
    )


def test_module_runs_as_a_script(
    directory: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``python -m scpn_qc_bench.garnet_score`` exits with the entry point's code."""
    monkeypatch.setattr(sys, "argv", ["garnet_score", str(directory)])
    monkeypatch.delitem(sys.modules, garnet_score.__name__)
    with pytest.raises(SystemExit) as raised:
        runpy.run_module(garnet_score.__name__, run_name="__main__")
    assert raised.value.code == 0
    assert json.loads(capsys.readouterr().out)["enrolled"] == 12
