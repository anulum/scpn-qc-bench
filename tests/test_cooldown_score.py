# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN-QC-BENCH — cooldown forecast scoring tests
"""Tests of cooldown forecast scoring: custody, denominators and refusals."""

from __future__ import annotations

import hashlib
import io
import json
import runpy
import sys
from pathlib import Path
from typing import Any

import pytest

from scpn_qc_bench import cooldown_score
from scpn_qc_bench.cooldown_score import _prob, _roster, main, score

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/cooldown"
FORECAST = (EXAMPLE / "forecast.json").read_bytes()
OUTCOMES = (EXAMPLE / "outcomes.json").read_bytes()
SHA = hashlib.sha256(FORECAST).hexdigest()


def _score(
    outcomes: dict[str, Any] | None = None,
    *,
    forecast: bytes = FORECAST,
    sha: str | None = None,
    time: int = 101,
) -> dict[str, Any]:
    raw = OUTCOMES if outcomes is None else json.dumps(outcomes).encode()
    digest = hashlib.sha256(forecast).hexdigest() if sha is None else sha
    return score(forecast, raw, digest, time)


def _outcomes() -> dict[str, Any]:
    document: dict[str, Any] = json.loads(OUTCOMES)
    return document


def _forecast(**changes: object) -> tuple[bytes, dict[str, Any]]:
    """Return a changed forecast with outcomes rebound to its new digest."""
    raw = json.dumps(json.loads(FORECAST) | changes).encode()
    return raw, _outcomes() | {"forecast_sha256": hashlib.sha256(raw).hexdigest()}


def _targets() -> list[dict[str, Any]]:
    targets: list[dict[str, Any]] = json.loads(FORECAST)["targets"]
    return targets


def _run(arguments: list[str]) -> tuple[int, str]:
    stream = io.StringIO()
    return main(arguments, output=stream), stream.getvalue()


def test_paired_denominator_and_individual_bernoulli_loss() -> None:
    """Paired metrics use only groups where the candidate forecast and the outcome exist."""
    report = _score()
    counts = tuple(
        report[k] for k in ("enrolled", "observed", "missing", "abstained", "paired_groups")
    )
    assert counts == (3, 2, 1, 1, 1)
    assert report["comparison_status"] == "insufficient_groups"
    assert report["full"]["physics"]["groups"] == 2
    for method, metrics in report["paired"].items():
        p = _targets()[0][method]
        mean = sum((value - p) ** 2 for value in [1] * 20 + [0] * 80) / 100
        assert metrics["brier"] == pytest.approx(mean)
        assert metrics["mean_residual"] == pytest.approx(0.2 - p)
        assert metrics["calibration"][0]["groups"] == 1


def test_two_paired_groups_give_a_descriptive_comparison() -> None:
    """With two common groups the comparison is descriptive, not insufficient."""
    targets = _targets()
    targets[1]["candidate"] = 0.4
    forecast, outcomes = _forecast(targets=targets)
    report = _score(outcomes, forecast=forecast)
    assert (report["paired_groups"], report["comparison_status"]) == (2, "descriptive")
    assert (report["abstained"], report["forecast_coverage"]) == (0, 1.0)


@pytest.mark.parametrize(
    ("key", "value", "reason"),
    [
        ("group", "train-0", "duplicate or unenrolled outcome"),
        ("group", "eval-1", "duplicate or unenrolled outcome"),
        ("excited", 101, "mismatched acquisition budget"),
        ("excited", False, "integer outside timing profile"),
        ("shots", 80, "mismatched acquisition budget"),
        ("started_ns", None, "mismatched acquisition budget or missing start"),
        ("started_ns", 101, "must follow custody registration"),
    ],
)
def test_unknown_or_partial_outcomes_are_refused(key: str, value: object, reason: str) -> None:
    """An unenrolled, repeated, wrongly budgeted or early outcome row is refused, each for its reason."""
    outcomes = _outcomes()
    outcomes["rows"][0][key] = value
    with pytest.raises(ValueError, match=reason):
        _score(outcomes)


def test_every_enrolled_group_needs_an_outcome_row() -> None:
    """A missing row is refused: an unavailable label must be recorded explicitly."""
    outcomes = _outcomes()
    outcomes["rows"].pop()
    with pytest.raises(ValueError, match="missing outcome row"):
        _score(outcomes)


def test_independent_registration() -> None:
    """The forecast must equal its retained digest and be registered after its cutoff."""
    with pytest.raises(ValueError, match="precedes design cutoff"):
        _score(time=99)
    with pytest.raises(ValueError, match="differs from retained"):
        _score(forecast=FORECAST + b" ", sha=SHA)
    with pytest.raises(ValueError, match="do not match forecast context"):
        _score(forecast=FORECAST + b" ")
    with pytest.raises(ValueError, match="invalid SHA-256"):
        _score(sha="0" * 63)


def test_missing_labels_and_one_family() -> None:
    """Unavailable labels are counted as missing; outcomes of another family are refused."""
    outcomes = _outcomes()
    for row in outcomes["rows"]:
        row.update(started_ns=None, excited=None, shots=0)
    report = _score(outcomes)
    assert report["missing"] == 3
    assert report["paired"]["candidate"]["brier"] is None
    assert report["paired"]["candidate"]["calibration"] == []
    outcomes["family"] = "different"
    with pytest.raises(ValueError, match="do not match forecast context"):
        _score(outcomes)


@pytest.mark.parametrize(
    "changes",
    [
        dict(outcome_evidence="guessed"),
        dict(history=["train-0"]),
        dict(history=["train-0", "train-0"]),
        dict(history=[]),
        dict(history="train-0"),
        dict(shots_per_group=0),
        dict(cutoff_ns=0),
        dict(design_sha256="f" * 63),
        dict(permissions_ref=""),
    ],
)
def test_forecast_declarations_are_refused(changes: dict[str, object]) -> None:
    """A forecast with unknown evidence, a thin cohort or a broken declaration is refused."""
    forecast, outcomes = _forecast(**changes)
    if "outcome_evidence" in changes:
        outcomes["outcome_evidence"] = changes["outcome_evidence"]
    with pytest.raises(ValueError):
        _score(outcomes, forecast=forecast)


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (dict(group="train-0"), "overlapping forecast groups"),
        (dict(group="eval-1"), "overlapping forecast groups"),
        (dict(physics=1.5), "invalid forecast probability"),
        (dict(physics=True), "invalid forecast probability"),
        (dict(physics=None), "invalid forecast probability"),
        (dict(feature_sha256="0"), "invalid SHA-256"),
        (dict(note="x"), "expected fields"),
    ],
)
def test_target_rows_are_refused(change: dict[str, object], reason: str) -> None:
    """A target that overlaps the history, repeats or carries an invalid forecast is refused."""
    targets = _targets()
    targets[0].update(change)
    forecast, outcomes = _forecast(targets=targets)
    with pytest.raises(ValueError, match=reason):
        _score(outcomes, forecast=forecast)


def test_roster_and_probability_bounds_are_exact() -> None:
    """A roster holds 1 to 1,024 groups and a probability lies in the closed unit interval."""
    assert (len(_roster([1])), len(_roster(list(range(1024))))) == (1, 1024)
    for value in ("groups", [], list(range(1025))):
        with pytest.raises(ValueError, match="invalid group roster"):
            _roster(value)
    assert (_prob(0), _prob(1), _prob(0.25)) == (0.0, 1.0, 0.25)
    for probability in (True, -0.5, 1.5, "0.5"):
        with pytest.raises(ValueError, match="invalid forecast probability"):
            _prob(probability)


def test_registration_at_the_cutoff_and_a_full_count_are_admitted() -> None:
    """Registration exactly at the design cutoff and an all-excited group are both valid."""
    assert _score(time=100)["registered_ns"] == 100
    outcomes = _outcomes()
    outcomes["rows"][0]["excited"] = 100
    assert _score(outcomes)["groups"][0]["observed"] == 1.0


def test_entry_point_writes_the_report_and_refusals(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The entry point prints the library's report, and refusals exit 2 with a reason."""
    arguments = [
        str(EXAMPLE / "forecast.json"),
        str(EXAMPLE / "outcomes.json"),
        "--frozen-sha256",
        SHA,
        "--registered-ns",
        "101",
    ]
    code, text = _run(arguments)
    assert code == 0
    assert text == json.dumps(_score(), sort_keys=True, allow_nan=False) + "\n"
    code, text = _run([*arguments[:-1], "99"])
    assert (code, json.loads(text)) == (
        2,
        {"status": "inadmissible", "reason": "custody registration precedes design cutoff"},
    )
    code, text = _run([str(tmp_path / "absent.json"), *arguments[1:]])
    assert (code, json.loads(text)) == (
        2,
        {"status": "inadmissible", "reason": "cannot read input"},
    )
    assert main(arguments) == 0
    assert json.loads(capsys.readouterr().out)["profile"] == "cooldown-score.v1"


def test_module_runs_as_a_script(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``python -m scpn_qc_bench.cooldown_score`` exits with the entry point's code."""
    argv = ["cooldown_score", str(EXAMPLE / "forecast.json"), str(EXAMPLE / "outcomes.json")]
    monkeypatch.setattr(sys, "argv", [*argv, "--frozen-sha256", SHA, "--registered-ns", "101"])
    monkeypatch.delitem(sys.modules, cooldown_score.__name__)
    with pytest.raises(SystemExit) as raised:
        runpy.run_module(cooldown_score.__name__, run_name="__main__")
    assert raised.value.code == 0
    assert json.loads(capsys.readouterr().out)["family"] == "example"
