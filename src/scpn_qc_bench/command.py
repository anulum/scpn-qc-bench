# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN-QC-BENCH — the scpn-qc-bench command
"""Run the ``scpn-qc-bench`` command: one entry point, one subcommand group per capability.

The command carries the project's name. Each group has one action:

.. code-block:: text

    scpn-qc-bench decode-timing audit TRACE CLOCK [--logical LOGICAL]
    scpn-qc-bench cooldown score FORECAST OUTCOMES --frozen-sha256 DIGEST --registered-ns NS
    scpn-qc-bench garnet score DIRECTORY
    scpn-qc-bench garnet-mixed compare DIRECTORY RECEIPTS
    scpn-qc-bench garnet-lag evaluate DIRECTORY

Everything after the action goes unchanged to the capability's own entry point, which
writes the report and chooses the exit code. Each capability also stays runnable as a
module, for example ``python -m scpn_qc_bench.garnet_score DIRECTORY``.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable, Sequence
from typing import TextIO

from scpn_qc_bench import (
    cooldown_score,
    decode_timing,
    garnet_lag_score,
    garnet_mixed_score,
    garnet_score,
)

__all__ = ["main"]

_GROUPS: dict[str, tuple[str, Callable[..., int]]] = {
    "decode-timing": ("audit", decode_timing.main),
    "cooldown": ("score", cooldown_score.main),
    "garnet": ("score", garnet_score.main),
    "garnet-mixed": ("compare", garnet_mixed_score.main),
    "garnet-lag": ("evaluate", garnet_lag_score.main),
}

_USAGE = (
    "usage: scpn-qc-bench GROUP ACTION ARGUMENTS\n"
    "groups:\n"
    "  decode-timing  audit TRACE CLOCK [--logical LOGICAL]\n"
    "  cooldown       score FORECAST OUTCOMES --frozen-sha256 DIGEST --registered-ns NS\n"
    "  garnet         score DIRECTORY\n"
    "  garnet-mixed   compare DIRECTORY RECEIPTS\n"
    "  garnet-lag     evaluate DIRECTORY\n"
    "Run 'scpn-qc-bench GROUP ACTION --help' for a group's usage.\n"
    "Exit 0 report written, 2 inadmissible input or arguments, 4 invalid invocation.\n"
)


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run one subcommand group and return its exit code.

    Parameters
    ----------
    argv : sequence of str or None, optional
        The group name, its action and that action's arguments, for example
        ``garnet score DIRECTORY``. Defaults to the process arguments. ``--help``
        prints the groups.
    output : text stream or None, optional
        Report destination, defaulting to standard output. It is passed on to the group.

    Returns
    -------
    int
        The group's exit code. 4, with a JSON ``invalid_invocation`` report, when no
        known group and action are named. Help exits zero.

    Examples
    --------
    An unknown action is refused with a stated code:

    >>> import io
    >>> stream = io.StringIO()
    >>> main(["garnet", "submit"], output=stream)
    4
    >>> stream.getvalue().splitlines()
    ['{"code": "invalid_arguments", "status": "invalid_invocation"}']
    """
    stream = sys.stdout if output is None else output
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments in (["--help"], ["-h"]):
        stream.write(_USAGE)
        return 0
    group = _GROUPS.get(arguments[0]) if arguments else None
    if group is None or arguments[1:2] != [group[0]]:
        report = {"code": "invalid_arguments", "status": "invalid_invocation"}
        stream.write(json.dumps(report, sort_keys=True, ensure_ascii=False) + "\n")
        return 4
    return group[1](arguments[2:], output=stream)
