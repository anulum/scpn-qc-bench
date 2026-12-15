# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN-QC-BENCH — historical IQM parity benchmark tests
"""Tests of the mixed-model comparison and its independent numerical checks."""

from __future__ import annotations

import copy
import hashlib
import io
import json
import math
import runpy
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from scpn_qc_bench import garnet_mixed_score
from scpn_qc_bench._garnet_common import canonical_hash
from scpn_qc_bench._garnet_mixed_checks import X, count_cdf, verify
from scpn_qc_bench.garnet_mixed_score import compare, main
from scpn_qc_bench.garnet_score import CELLS, lineage, score

ARCHIVE: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures/garnet_archive.json").read_text(encoding="utf-8")
)
ABSTAIN = {"status": "abstain", "reason": "model_withdrawn"}
PACKS: list[dict[str, Any]] = [
    json.loads(ARCHIVE["files"][f"epoch-{i:02d}.label.json"]) for i in range(1, 13)
]
LABELS: list[dict[str, Any]] = [pack["label"] for pack in PACKS]
HISTORY = LABELS[:1]
COMMON = lineage(HISTORY, LABELS[1], PACKS[1]["design"])
Change = Callable[[dict[str, Any]], None]


def _bundle(epoch: int = 2) -> dict[str, Any]:
    bundle: dict[str, Any] = json.loads(ARCHIVE["files"][f"epoch-{epoch:02d}.mixed.json"])
    return bundle


def _seal(bundle: dict[str, Any]) -> None:
    """Carry a change through every digest that binds it, as an honest producer would."""
    bundle["hashes"]["fit"] = canonical_hash(bundle["fit"])
    bundle["prediction"]["model_sha256"] = canonical_hash(bundle["hashes"])
    bundle["intervals"]["prediction_sha256"] = canonical_hash(bundle["prediction"])


def _check(change: Change | None = None, *, seal: bool = True) -> tuple[Any, Any]:
    bundle = _bundle()
    if change is not None:
        change(bundle)
    if seal:
        _seal(bundle)
    raw = json.dumps(bundle).encode()
    return verify(raw, hashlib.sha256(raw).hexdigest(), COMMON, HISTORY)


def _refused(reason: str, change: Change, *, seal: bool = True) -> None:
    with pytest.raises(ValueError, match=reason):
        _check(change, seal=seal)


def _withdrawn(bundle: dict[str, Any]) -> None:
    bundle["prediction"]["output"] = dict(ABSTAIN)
    bundle["intervals"]["cells"] = {}


@pytest.fixture
def directory(tmp_path: Path) -> Path:
    """Write the retained archive, byte for byte, into a fresh directory."""
    for name, text in ARCHIVE["files"].items():
        (tmp_path / name).write_bytes(text.encode("utf-8"))
    return tmp_path


def _rebundle(directory: Path, epoch: int, change: Change) -> None:
    """Change one retained bundle, reseal it and register its new digest."""
    path = directory / f"epoch-{epoch:02d}.mixed.json"
    bundle = json.loads(path.read_bytes())
    change(bundle)
    _seal(bundle)
    raw = json.dumps(bundle).encode()
    path.write_bytes(raw)
    receipts = directory / "registered-mixed.json"
    registry = json.loads(receipts.read_bytes())
    registry[LABELS[epoch - 1]["calibration"]] = hashlib.sha256(raw).hexdigest()
    receipts.write_text(json.dumps(registry), encoding="utf-8")


def _compare(directory: Path) -> dict[str, Any]:
    return compare(directory, directory / "registered-mixed.json")


def _run(arguments: list[str]) -> tuple[int, str]:
    stream = io.StringIO()
    return main(arguments, output=stream), stream.getvalue()


def _item(key: str, value: object) -> Change:
    def change(bundle: dict[str, Any]) -> None:
        bundle[key] = value

    return change


def _inner(section: str, key: str, value: object) -> Change:
    def change(bundle: dict[str, Any]) -> None:
        bundle[section][key] = value

    return change


def _cell(field: str, value: object) -> Change:
    def change(bundle: dict[str, Any]) -> None:
        bundle["intervals"]["cells"]["d8_even"][field] = value

    return change


def test_retained_bundle_and_receipt() -> None:
    """The retained bundle verifies; one more byte no longer matches its receipt."""
    probabilities, bounds = _check(seal=False)
    assert set(probabilities) == set(bounds) == set(CELLS)
    raw = ARCHIVE["files"]["epoch-02.mixed.json"].encode()
    with pytest.raises(ValueError, match="retained digest"):
        verify(raw + b" ", hashlib.sha256(raw).hexdigest(), COMMON, HISTORY)


def test_withdrawn_bundle_returns_no_forecast() -> None:
    """A withdrawal with an empty interval companion yields no probabilities."""
    assert _check(_withdrawn) == (None, {})


_BUNDLE_IDENTITY_AND_COMPANION_ARE_CHECKED_CASES: list[tuple[str, Change, bool]] = [
    ("invalid mixed forecast fields", _item("note", "x"), True),
    ("invalid mixed forecast fields", _inner("hashes", "note", "x"), False),
    ("unknown implementation, policy or fit", _item("profile", "garnet-mixed-bundle.v2"), True),
    ("unknown implementation, policy or fit", _inner("hashes", "policy", "0" * 64), False),
    (
        "unknown implementation, policy or fit",
        _inner("hashes", "implementation", "0" * 64),
        False,
    ),
    ("unknown implementation, policy or fit", _inner("fit", "iterations", 2), False),
    ("lineage mismatch", _item("prediction", "forecast"), False),
    ("lineage mismatch", lambda b: b["prediction"].pop("output"), False),
    ("lineage mismatch", _inner("prediction", "target_epoch", LABELS[0]["calibration"]), True),
    ("invalid mixed forecast fields", _inner("intervals", "note", "x"), True),
    (
        "interval companion mismatch",
        _inner("intervals", "profile", "garnet-intervals.v2"),
        True,
    ),
    ("interval companion mismatch", _inner("intervals", "prediction_sha256", "0" * 64), False),
    ("interval companion mismatch", _inner("intervals", "level", 0.95), True),
    ("interval companion mismatch", _inner("intervals", "shots", True), True),
    ("interval companion mismatch", _inner("intervals", "shots", 100), True),
]


@pytest.mark.parametrize(
    ("reason", "change", "seal"),
    _BUNDLE_IDENTITY_AND_COMPANION_ARE_CHECKED_CASES,
)
def test_bundle_identity_and_companion_are_checked(reason: str, change: Change, seal: bool) -> None:
    """A bundle with other fields, pins, lineage or interval companion is refused."""
    _refused(reason, change, seal=seal)


@pytest.mark.parametrize(
    ("reason", "change"),
    [
        ("invalid mixed forecast fields", _inner("fit", "note", "x")),
        ("invalid convergence receipt", _inner("fit", "iterations", 0)),
        ("invalid convergence receipt", _inner("fit", "iterations", 101)),
        ("invalid convergence receipt", _inner("fit", "iterations", True)),
        ("invalid numeric state vector", _inner("fit", "beta", [0.0, 0.0, 0.0])),
        ("invalid numeric state vector", _inner("fit", "beta", "none")),
        ("invalid numeric state vector", _inner("fit", "beta", [0.0, 0.0, 0.0, "x"])),
        ("invalid numeric state vector", _inner("fit", "beta", [0.0, 0.0, 0.0, 101.0])),
        ("invalid numeric state vector", _inner("fit", "training_intercepts", [0.0, 0.0])),
        ("invalid covariance shape", _inner("fit", "covariance", "none")),
        ("invalid covariance shape", _inner("fit", "covariance", [[0.0] * 4] * 3)),
        ("invalid numeric state vector", _inner("fit", "covariance", [[0.0] * 3] * 4)),
    ],
)
def test_fit_receipt_shape_is_checked(reason: str, change: Change) -> None:
    """A fit receipt with other fields, counts or vectors is refused."""
    _refused(reason, change)


def test_forged_fit_fails_the_epoch_score_even_with_updated_digests() -> None:
    """A changed coefficient or intercept no longer solves the epoch score equation."""
    _refused(
        "epoch score equation",
        lambda b: b["fit"]["beta"].__setitem__(0, b["fit"]["beta"][0] + 0.02),
    )
    _refused(
        "epoch score equation",
        lambda b: b["fit"]["training_intercepts"].__setitem__(
            0, b["fit"]["training_intercepts"][0] + 0.01
        ),
    )


def test_forged_coefficient_with_resolved_intercepts_fails_the_coefficient_score() -> None:
    """Intercepts re-solved for a changed coefficient pass per epoch; the coefficient equation fails."""

    def change(bundle: dict[str, Any]) -> None:
        beta = bundle["fit"]["beta"]
        beta[1] += 0.02
        offsets: list[float] = []
        for row in HISTORY:
            offset = 0.0
            for _ in range(60):
                value, slope = -offset / 0.15**2, -1 / 0.15**2
                for cell, x in zip(CELLS, X, strict=True):
                    p = 1 / (
                        1 + math.exp(-(sum(a * b for a, b in zip(beta, x, strict=True)) + offset))
                    )
                    value += row["cells"][cell]["leaked"] - 12288 * p
                    slope -= 12288 * p * (1 - p)
                offset -= value / slope
            offsets.append(offset)
        bundle["fit"]["training_intercepts"] = offsets

    _refused("coefficient score equation", change)


def test_forged_covariance_is_refused() -> None:
    """A covariance that is not the inverse of the marginal precision is refused."""
    _refused(
        "marginal covariance differs",
        lambda b: b["fit"]["covariance"][0].__setitem__(0, b["fit"]["covariance"][0][0] * 1.01),
    )


_FORECAST_AND_INTERVALS_ARE_RECOMPUTED_CASES: list[tuple[str, Change]] = [
    (
        "invalid mixed forecast fields",
        lambda b: b["prediction"].__setitem__("output", dict(ABSTAIN)),
    ),
    (
        "invalid candidate status",
        lambda b: b["prediction"]["output"].__setitem__("status", "other"),
    ),
    (
        "invalid mixed forecast fields",
        lambda b: b["prediction"]["output"]["probabilities"].pop("d8_even"),
    ),
    ("invalid mixed forecast fields", lambda b: b["intervals"]["cells"].pop("d8_even")),
    (
        "invalid risk",
        lambda b: b["prediction"]["output"]["probabilities"].__setitem__("d8_even", 1.5),
    ),
    (
        "invalid risk",
        lambda b: b["prediction"]["output"]["probabilities"].__setitem__("d8_even", True),
    ),
    (
        "incorrect predictive mean",
        lambda b: b["prediction"]["output"]["probabilities"].__setitem__(
            "d8_even", b["prediction"]["output"]["probabilities"]["d8_even"] + 1e-6
        ),
    ),
    (
        "invalid mixed forecast fields",
        lambda b: b["intervals"]["cells"]["d8_even"].__setitem__("note", 1),
    ),
    ("invalid numeric state vector", _cell("latent_risk", [0.1, 0.2, 0.3])),
    (
        "incorrect latent risk interval",
        lambda b: b["intervals"]["cells"]["d8_even"]["latent_risk"].__setitem__(
            0, b["intervals"]["cells"]["d8_even"]["latent_risk"][0] + 0.01
        ),
    ),
    ("invalid observed count bounds", _cell("observed_count", "all")),
    ("invalid observed count bounds", _cell("observed_count", [4000])),
    ("invalid observed count bounds", _cell("observed_count", [4000.0, 5000])),
    ("invalid observed count bounds", _cell("observed_count", [4000, 12289])),
    ("invalid observed count bounds", _cell("observed_count", [5000, 4000])),
]


@pytest.mark.parametrize(
    ("reason", "change"),
    _FORECAST_AND_INTERVALS_ARE_RECOMPUTED_CASES,
)
def test_forecast_and_intervals_are_recomputed(reason: str, change: Change) -> None:
    """Each probability and interval must equal the independent recomputation."""
    _refused(reason, change)


@pytest.mark.parametrize(("index", "step"), [(0, 1), (0, -1), (1, 1), (1, -1)])
def test_count_bounds_are_the_exact_quantiles(index: int, step: int) -> None:
    """A count bound one above or one below the mixture quantile is refused."""

    def change(bundle: dict[str, Any]) -> None:
        bundle["intervals"]["cells"]["d8_even"]["observed_count"][index] += step

    _refused("incorrect binomial mixture quantile", change)


def test_count_distribution_is_closed_at_both_ends() -> None:
    """Below zero the count distribution is 0 and at the shot count it is 1."""
    assert count_cdf(-1, 0.0, 1.0) == 0.0
    assert count_cdf(12288, 0.0, 1.0) == 1.0
    assert 0.0 < count_cdf(6144, 0.0, 1.0) < 1.0
    assert count_cdf(0, -20.0, 1.0) > 0.5
    assert count_cdf(12287, 20.0, 1.0) < 0.5


def test_state_vector_and_iteration_bounds_are_exact() -> None:
    """State values lie in the closed interval of ±100 and iterations in 1 to 100."""
    for value in (101.0, -101.0, 100.5):
        _refused("invalid numeric state vector", _inner("fit", "beta", [value, 0.0, 0.0, 0.0]))
    for value in (100.0, -100.0):
        # At the bound the vector is admitted, so the fit's own score equations refuse it instead.
        _refused("score equation failed", _inner("fit", "beta", [value, 0.0, 0.0, 0.0]))
    for iterations in (1, 100):
        probabilities, _ = _check(_inner("fit", "iterations", iterations))
        assert set(probabilities) == set(CELLS)


@pytest.mark.parametrize("risk", [0, 1, -0.5])
def test_risk_lies_strictly_inside_the_unit_interval(risk: float) -> None:
    """A risk of exactly 0 or 1, or below 0, is refused as a risk, before any recomputation."""
    _refused(
        "invalid risk",
        lambda b: b["prediction"]["output"]["probabilities"].__setitem__("d8_even", risk),
    )


@pytest.mark.parametrize("bounds", [[4000, 4000], [0, 5000], [4000, 12288]])
def test_admissible_count_bounds_reach_the_quantile_check(bounds: list[int]) -> None:
    """Equal bounds, 0 and the shot count are admissible bounds; only the quantile check refuses them."""
    _refused("incorrect binomial mixture quantile", _cell("observed_count", bounds))


def test_negative_count_bound_is_refused_as_a_bound() -> None:
    """A bound below zero is refused before the quantile check."""
    _refused("invalid observed count bounds", _cell("observed_count", [-1, 5000]))


def test_reference_archive_reproduces_the_retained_report(directory: Path) -> None:
    """The entry point prints, byte for byte, the report retained with the archive."""
    code, text = _run([str(directory), str(directory / "registered-mixed.json")])
    assert code == 0
    assert hashlib.sha256(text.encode()).hexdigest() == ARCHIVE["reports_sha256"]["mixed"]
    report = _compare(directory)
    assert text == json.dumps(report, sort_keys=True, allow_nan=False) + "\n"
    assert (report["issued"], report["abstained"], report["common_support"]) == (11, 0, 11)
    assert report["observed_intervals"]["total"] == 44


def test_receipt_roster_and_corpus_are_checked(
    directory: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An incomplete roster is refused, and the corpus is checked again after the baseline."""
    receipts = directory / "registered-mixed.json"
    registry = json.loads(receipts.read_bytes())
    registry.pop(LABELS[1]["calibration"])
    receipts.write_text(json.dumps(registry), encoding="utf-8")
    with pytest.raises(ValueError, match="incomplete candidate receipt roster"):
        _compare(directory)
    baseline = score(directory)
    path = directory / "epoch-12.label.json"
    pack = copy.deepcopy(PACKS[11])
    pack["label"]["cells"]["d8_even"]["leaked"] += 1
    path.write_text(json.dumps(pack), encoding="utf-8")

    def recorded(_directory: Path) -> dict[str, Any]:
        return baseline

    monkeypatch.setattr(garnet_mixed_score, "score", recorded)
    with pytest.raises(ValueError, match="label corpus mismatch"):
        _compare(directory)


def test_one_withdrawn_candidate_is_counted_and_falls_back(directory: Path) -> None:
    """A withdrawn candidate is abstained, unpaired and scored by the pooled fallback."""
    reference = _compare(directory)
    _rebundle(directory, 5, _withdrawn)
    report = _compare(directory)
    assert (report["issued"], report["abstained"], report["common_support"]) == (10, 1, 10)
    row = report["epochs"][3]
    assert (row["epoch"], row["mixed"], row["cells"]) == (5, None, {})
    assert report["observed_intervals"]["total"] == 40
    assert report["mixed_minus_baseline"]["pooled_past"]["block_interval"] is None
    assert report["fallback_pooled"] != reference["fallback_pooled"]


def test_withdrawn_baseline_leaves_the_common_support(directory: Path) -> None:
    """An epoch whose baseline abstained is issued but not paired."""
    path = directory / "epoch-06.last_epoch.json"
    forecast = json.loads(path.read_bytes())
    forecast["output"] = ABSTAIN
    path.write_text(json.dumps(forecast), encoding="utf-8")
    report = _compare(directory)
    assert (report["issued"], report["common_support"]) == (11, 10)
    assert report["epochs"][4]["baselines"]["last_epoch"] is None


def test_no_issued_candidate_gives_no_candidate_statistics(directory: Path) -> None:
    """With every candidate withdrawn the paired means and interval widths are absent."""
    for epoch in range(2, 13):
        _rebundle(directory, epoch, _withdrawn)
    report = _compare(directory)
    assert (report["issued"], report["abstained"], report["common_support"]) == (0, 11, 0)
    assert report["paired_means"]["mixed"] == {"log_loss": None, "brier": None}
    assert report["observed_intervals"]["per_cell"]["d8_even"]["mean_fraction_width"] is None
    assert report["calibration"] == []
    assert report["fallback_pooled"]["log_loss"] is not None


def test_entry_point_reports_refusals(
    directory: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A refused archive and an unreadable roster exit 2 with a stated reason."""
    receipts = str(directory / "registered-mixed.json")
    assert main([str(directory), receipts]) == 0
    assert json.loads(capsys.readouterr().out)["profile"] == "garnet-mixed-score.v1"
    code, text = _run([str(directory), str(tmp_path / "absent.json")])
    assert (code, json.loads(text)) == (
        2,
        {"status": "inadmissible", "reason": "cannot read benchmark input"},
    )
    (directory / "registered-mixed.json").write_bytes(b"{}")
    code, text = _run([str(directory), receipts])
    assert (code, json.loads(text)) == (
        2,
        {"status": "inadmissible", "reason": "incomplete candidate receipt roster"},
    )


def test_module_runs_as_a_script(
    directory: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``python -m scpn_qc_bench.garnet_mixed_score`` exits with the entry point's code."""
    argv = ["garnet_mixed_score", str(directory), str(directory / "registered-mixed.json")]
    monkeypatch.setattr(sys, "argv", argv)
    monkeypatch.delitem(sys.modules, garnet_mixed_score.__name__)
    with pytest.raises(SystemExit) as raised:
        runpy.run_module(garnet_mixed_score.__name__, run_name="__main__")
    assert raised.value.code == 0
    assert json.loads(capsys.readouterr().out)["enrolled"] == 12
