# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN-QC-BENCH — historical IQM parity benchmark tests
"""Tests of the lag-one forecast verification on the retained replay archive."""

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

from scpn_qc_bench import garnet_lag_score
from scpn_qc_bench._garnet_common import cell_losses
from scpn_qc_bench.garnet_lag_score import evaluate, main

ARCHIVE: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures/garnet_archive.json").read_text(encoding="utf-8")
)
LABELS: list[dict[str, Any]] = [
    json.loads(ARCHIVE["files"][f"epoch-{i:02d}.label.json"])["label"] for i in range(1, 13)
]
Change = Callable[[dict[str, Any]], None]


@pytest.fixture
def directory(tmp_path: Path) -> Path:
    """Write the retained archive, byte for byte, into a fresh directory."""
    for name, text in ARCHIVE["files"].items():
        (tmp_path / name).write_bytes(text.encode("utf-8"))
    return tmp_path


def _edit(directory: Path, name: str, change: Change) -> bytes:
    path = directory / name
    value = json.loads(path.read_bytes())
    change(value)
    raw = json.dumps(value).encode()
    path.write_bytes(raw)
    return raw


def _relag(directory: Path, epoch: int, change: Change) -> None:
    """Change one retained forecast bundle and register its new digest."""
    raw = _edit(directory, f"epoch-{epoch:02d}.lag.json", change)
    digest = hashlib.sha256(raw).hexdigest()
    _edit(
        directory,
        f"epoch-{epoch:02d}.registration.json",
        lambda r: r.__setitem__("forecast_sha256", digest),
    )


def _refused(directory: Path, reason: str) -> None:
    with pytest.raises(ValueError, match=reason):
        evaluate(directory)


def _set(key: str, value: object) -> Change:
    def change(bundle: dict[str, Any]) -> None:
        bundle[key] = value

    return change


def _probability(delta: float) -> Change:
    def change(bundle: dict[str, Any]) -> None:
        bundle["prediction"]["output"]["probabilities"]["d8_even"] += delta

    return change


def _run(arguments: list[str]) -> tuple[int, str]:
    stream = io.StringIO()
    return main(arguments, output=stream), stream.getvalue()


def test_reference_archive_reproduces_the_retained_report(directory: Path) -> None:
    """The entry point prints, byte for byte, the report retained with the archive."""
    code, text = _run([str(directory)])
    assert code == 0
    assert hashlib.sha256(text.encode()).hexdigest() == ARCHIVE["reports_sha256"]["lag"]
    report = evaluate(directory)
    assert text == json.dumps(report, sort_keys=True, allow_nan=False) + "\n"
    assert report["fit_counts"] == {"empty_training": 1, "constant_training": 1, "fitted": 9}
    assert (report["eligible"], report["cells"], len(report["epochs"])) == (11, 44, 11)


def test_feature_archive_and_prefix_are_pinned(directory: Path) -> None:
    """A changed projection or a substituted training prefix is refused."""
    _edit(
        directory, "epoch-05.features.json", lambda o: o["rows"][0].__setitem__("target_epoch", 99)
    )
    _refused(directory, "feature prefix substitution")
    _edit(directory, "epoch-05.feature.json", lambda o: o.__setitem__("unit", "percent"))
    _refused(directory, "feature archive differs")


@pytest.mark.parametrize("change", [_set("profile", "garnet-lag-prediction.v2"), _set("note", "x")])
def test_bundle_profile_and_fields_are_fixed(directory: Path, change: Change) -> None:
    """A bundle of another profile or with other fields is refused."""
    _relag(directory, 5, change)
    _refused(directory, "unsupported registered prediction bundle")


def test_registration_binds_the_forecast(directory: Path) -> None:
    """A registration of another epoch, or a bundle under another policy, is refused."""
    _relag(directory, 5, _set("policy_sha256", "0" * 64))
    _refused(directory, "forecast or registration differs")
    _edit(directory, "epoch-04.registration.json", lambda r: r.__setitem__("target_epoch", 5))
    _refused(directory, "forecast or registration differs")


@pytest.mark.parametrize("change", [_set("fit", "constant_training"), _set("training_pairs", 9)])
def test_fit_state_and_training_pairs_are_recomputed(directory: Path, change: Change) -> None:
    """A fit state or training-pair count that differs from the independent fit is refused."""
    _relag(directory, 5, change)
    _refused(directory, "fit state or number of eligible training pairs differs")


_FIT_PARAMETERS_ARE_RECOMPUTED_CASES: list[tuple[int, Change]] = [
    (5, lambda b: b.__setitem__("slope", b["slope"] + 1e-6)),
    (5, _set("slope", None)),
    (5, _set("slope", "steep")),
    (2, _set("center", 0.0)),
]


@pytest.mark.parametrize(
    ("epoch", "change"),
    _FIT_PARAMETERS_ARE_RECOMPUTED_CASES,
)
def test_fit_parameters_are_recomputed(directory: Path, epoch: int, change: Change) -> None:
    """A centre or slope that is not the independent fit's value, or its absence, is refused."""
    _relag(directory, epoch, change)
    _refused(directory, "fit parameters differ from independent fit")


def test_fallback_must_be_the_pooled_forecast_exactly(directory: Path) -> None:
    """Without a slope the prediction must equal the retained pooled forecast."""
    _relag(directory, 2, _probability(1e-12))
    _refused(directory, "inexact fallback")


_PREDICTION_LINEAGE_AND_OUTPUT_FIELDS_ARE_FIXED_CASES: list[Change] = [
    lambda b: b["prediction"].__setitem__("model_sha256", "0" * 64),
    lambda b: b["prediction"]["output"].__setitem__("note", "x"),
    lambda b: b["prediction"]["output"].__setitem__("status", "abstain"),
]


@pytest.mark.parametrize(
    "change",
    _PREDICTION_LINEAGE_AND_OUTPUT_FIELDS_ARE_FIXED_CASES,
)
def test_prediction_lineage_and_output_fields_are_fixed(directory: Path, change: Change) -> None:
    """A fitted prediction under another model, or with other output fields, is refused."""
    _relag(directory, 5, change)
    _refused(directory, "prediction lineage or output fields differ")


_PROBABILITIES_ARE_RECOMPUTED_CASES: list[Change] = [
    _probability(1e-6),
    lambda b: b["prediction"]["output"]["probabilities"].pop("d8_even"),
]


@pytest.mark.parametrize(
    "change",
    _PROBABILITIES_ARE_RECOMPUTED_CASES,
)
def test_probabilities_are_recomputed(directory: Path, change: Change) -> None:
    """A probability that differs from the independent fit, or a missing cell, is refused."""
    _relag(directory, 5, change)
    _refused(directory, "prediction differs from independent fit")


def test_paired_loss_is_cross_checked(directory: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A loss routine that disagrees with the direct count formula is refused."""

    def shifted(prob: dict[str, float], cells: dict[str, Any]) -> dict[str, float]:
        loss = cell_losses(prob, cells)
        return {**loss, "log_loss": loss["log_loss"] + 1e-6}

    monkeypatch.setattr(garnet_lag_score, "cell_losses", shifted)
    _refused(directory, "independent paired loss mismatch")


def test_an_unconverged_independent_fit_is_refused(
    directory: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A fit that has not converged within its Newton steps is refused, not reported."""
    monkeypatch.setattr(garnet_lag_score, "NEWTON_STEPS", 1)
    _refused(directory, "independent scalar fit failed to converge")


def test_entry_point_refuses_through_the_argument_parser(
    directory: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A refused or unreadable archive exits 2 with the reason on standard error."""
    assert main([str(directory)]) == 0
    assert json.loads(capsys.readouterr().out)["profile"] == "garnet-lag-score.v1"
    with pytest.raises(SystemExit) as raised:
        _run([str(tmp_path / "absent")])
    assert raised.value.code == 2
    _edit(directory, "epoch-05.feature.json", lambda o: o.__setitem__("unit", "percent"))
    with pytest.raises(SystemExit) as raised:
        _run([str(directory)])
    assert raised.value.code == 2
    assert capsys.readouterr().err.endswith(
        "feature archive differs from availability qualification\n"
    )


def test_module_runs_as_a_script(
    directory: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``python -m scpn_qc_bench.garnet_lag_score`` exits with the entry point's code."""
    monkeypatch.setattr(sys, "argv", ["garnet_lag_score", str(directory)])
    monkeypatch.delitem(sys.modules, garnet_lag_score.__name__)
    with pytest.raises(SystemExit) as raised:
        runpy.run_module(garnet_lag_score.__name__, run_name="__main__")
    assert raised.value.code == 0
    assert json.loads(capsys.readouterr().out)["mode"] == "historical_replay"
