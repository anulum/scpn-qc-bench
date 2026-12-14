# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN-QC-BENCH — command tests
"""Tests of the ``scpn-qc-bench`` command dispatch."""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
from typing import Any

import pytest

from scpn_qc_bench import __version__, cooldown_score, decode_timing
from scpn_qc_bench.command import main

ROOT = Path(__file__).resolve().parents[1]
TIMING = ROOT / "examples/decode-timing"
COOLDOWN = ROOT / "examples/cooldown"
ARCHIVE: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures/garnet_archive.json").read_text(encoding="utf-8")
)
_INVALID = '{"code": "invalid_arguments", "status": "invalid_invocation"}\n'


def _run(arguments: list[str]) -> tuple[int, str]:
    stream = io.StringIO()
    return main(arguments, output=stream), stream.getvalue()


def _direct(entry: Any, arguments: list[str]) -> str:
    stream = io.StringIO()
    assert entry(arguments, output=stream) == 0
    return stream.getvalue()


def test_package_declares_its_development_version() -> None:
    """The package identity carries the first development version."""
    assert __version__ == "0.1.0.dev0"


def test_timing_and_cooldown_groups_pass_their_arguments_unchanged() -> None:
    """Each group prints exactly what its capability's own entry point prints."""
    timing = [
        str(TIMING / "trace.json"),
        str(TIMING / "clock.json"),
        "--logical",
        str(TIMING / "logical.json"),
    ]
    assert _run(["decode-timing", "audit", *timing]) == (0, _direct(decode_timing.main, timing))
    digest = hashlib.sha256((COOLDOWN / "forecast.json").read_bytes()).hexdigest()
    cooldown = [str(COOLDOWN / "forecast.json"), str(COOLDOWN / "outcomes.json")]
    cooldown += ["--frozen-sha256", digest, "--registered-ns", "101"]
    assert _run(["cooldown", "score", *cooldown]) == (0, _direct(cooldown_score.main, cooldown))


def test_garnet_groups_reproduce_the_retained_reports(tmp_path: Path) -> None:
    """The three Garnet groups print the reports retained with the archive."""
    for name, text in ARCHIVE["files"].items():
        (tmp_path / name).write_bytes(text.encode("utf-8"))
    cases = {
        "score": ["garnet", "score", str(tmp_path)],
        "mixed": [
            "garnet-mixed",
            "compare",
            str(tmp_path),
            str(tmp_path / "registered-mixed.json"),
        ],
        "lag": ["garnet-lag", "evaluate", str(tmp_path)],
    }
    for key, arguments in cases.items():
        code, text = _run(arguments)
        assert code == 0
        assert hashlib.sha256(text.encode()).hexdigest() == ARCHIVE["reports_sha256"][key]


def test_group_refusal_keeps_its_exit_code(tmp_path: Path) -> None:
    """A group's own refusal passes through with its report and exit code."""
    code, text = _run(["garnet", "score", str(tmp_path / "absent")])
    assert (code, json.loads(text)["status"]) == (2, "inadmissible")


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["unknown"],
        ["garnet"],
        ["garnet", "evaluate", "x"],
        ["score", "garnet"],
        ["--help", "garnet"],
    ],
)
def test_unknown_group_or_action_is_an_invalid_invocation(arguments: list[str]) -> None:
    """No group, an unknown group or another group's action exits 4 with a JSON report."""
    assert _run(arguments) == (4, _INVALID)


@pytest.mark.parametrize("flag", ["--help", "-h"])
def test_help_lists_every_group(flag: str) -> None:
    """Help names the five groups with their actions and exits zero."""
    code, text = _run([flag])
    assert code == 0
    for line in ("decode-timing  audit", "cooldown       score", "garnet         score"):
        assert line in text
    assert "garnet-mixed   compare" in text and "garnet-lag     evaluate" in text


def test_command_defaults_to_the_process_arguments(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Without arguments the command reads the process arguments and standard output."""
    monkeypatch.setattr("sys.argv", ["scpn-qc-bench", "--help"])
    assert main() == 0
    assert capsys.readouterr().out.startswith("usage: scpn-qc-bench GROUP ACTION ARGUMENTS\n")
