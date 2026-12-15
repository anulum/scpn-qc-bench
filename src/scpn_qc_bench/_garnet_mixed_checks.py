# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# SCPN-QC-BENCH — historical IQM parity benchmark
"""Independent numerical and wire checks for a registered four-cell mixed forecast."""

from __future__ import annotations

import hashlib
import math
from statistics import NormalDist
from typing import Any

from ._garnet_common import canonical_hash, decode
from ._timing_records import is_array, is_integers, is_number, is_numbers, is_object
from .garnet_score import CELLS

POLICY = "aa603034077d3d8e6cb21300bce7f44001c6165a914a84e3721b5436cc4412a9"
IMPLEMENTATION = "2747387c663b8a6eee958c28f40d74a960c89a6036dba6f82068aa562d86fae0"
X = [(1.0, d, s, d * s) for d in (-1.0, 1.0) for s in (-1.0, 1.0)]


def _fields(value: object, keys: str) -> dict[str, Any]:
    if not is_object(value) or set(value) != set(keys.split()):
        raise ValueError("invalid mixed forecast fields")
    return value


def _vector(value: object, length: int) -> list[float]:
    if not is_numbers(value) or len(value) != length or any(not -100 <= v <= 100 for v in value):
        raise ValueError("invalid numeric state vector")
    return [float(v) for v in value]


def _sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def _fit_receipt(
    state: object, history: list[dict[str, Any]]
) -> tuple[list[float], list[float], list[list[float]]]:
    """Read the fit receipt: convergence, coefficients, training intercepts and a 4 x 4 covariance."""
    fit = _fields(state, "beta training_intercepts covariance iterations")
    if type(fit["iterations"]) is not int or not 1 <= fit["iterations"] <= 100:
        raise ValueError("invalid convergence receipt")
    beta = _vector(fit["beta"], 4)
    offsets = _vector(fit["training_intercepts"], len(history))
    raw = fit["covariance"]
    if not is_array(raw) or len(raw) != 4:
        raise ValueError("invalid covariance shape")
    return beta, offsets, [_vector(r, 4) for r in raw]


def _precision(
    beta: list[float], offsets: list[float], history: list[dict[str, Any]]
) -> tuple[list[list[float]], list[float]]:
    """Accumulate the marginal precision and the coefficient gradient; each epoch's score equation holds."""
    prior = [1 / 4, 4.0, 4.0, 1 / 0.15**2]
    precision = [[prior[i] if i == j else 0.0 for j in range(4)] for i in range(4)]
    gradient = [-b * w for b, w in zip(beta, prior, strict=True)]
    for offset, row in zip(offsets, history, strict=True):
        cross = [0.0] * 4
        diagonal = 1 / 0.15**2
        score = -offset * diagonal
        for cell, x in zip(CELLS, X, strict=True):
            p = _sigmoid(sum(a * b for a, b in zip(beta, x, strict=True)) + offset)
            error = row["cells"][cell]["leaked"] - 12288 * p
            score += error
            w = 12288 * p * (1 - p)
            diagonal += w
            for i in range(4):
                gradient[i] += x[i] * error
                cross[i] += w * x[i]
                for j in range(4):
                    precision[i][j] += w * x[i] * x[j]
        if abs(score) > 2e-4:
            raise ValueError("epoch score equation failed")
        for i in range(4):
            for j in range(4):
                precision[i][j] -= cross[i] * cross[j] / diagonal
    return precision, gradient


def _check_fit(
    state: object, history: list[dict[str, Any]]
) -> tuple[list[float], list[list[float]]]:
    """Verify the score equations and marginal covariance via a Schur complement."""
    beta, offsets, cov = _fit_receipt(state, history)
    precision, gradient = _precision(beta, offsets, history)
    if max(map(abs, gradient)) > 2e-4:
        raise ValueError("coefficient score equation failed")
    for i in range(4):
        for j in range(4):
            unit = sum(precision[i][k] * cov[k][j] for k in range(4))
            if abs(unit - float(i == j)) > 1e-7:
                raise ValueError("marginal covariance differs from precision")
    return beta, cov


def count_cdf(k: int, mean: float, sd: float) -> float:
    """Return the probability of at most ``k`` excitations of 12,288 shots under the logit-normal mixture.

    It integrates P(p <= U) for U ~ Beta(k + 1, n - k) in logit coordinates. The distribution is closed:
    0 below zero counts and 1 at the shot count.
    """
    if k < 0:
        return 0.0
    if k >= 12288:
        return 1.0
    a, b = k + 1, 12288 - k
    center = math.log(a / b)
    scale = math.sqrt(1 / a + 1 / b)
    weights: list[float] = []
    weighted: list[float] = []
    mode = a * math.log(a / (a + b)) + b * math.log(b / (a + b))
    for i in range(-768, 769):
        t = center + i * scale / 16
        softplus = max(t, 0.0) + math.log1p(math.exp(-abs(t)))
        weight = math.exp(a * t - (a + b) * softplus - mode)
        weights.append(weight)
        weighted.append(weight * 0.5 * math.erfc((mean - t) / (sd * math.sqrt(2))))
    return math.fsum(weighted) / math.fsum(weights)


def _bundle(
    raw: bytes, registration: str, common: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Read the registered bundle and check its digest, implementation, lineage and interval companion."""
    if hashlib.sha256(raw).hexdigest() != registration:
        raise ValueError("bundle differs from retained digest")
    bundle = _fields(decode(raw), "profile prediction hashes fit intervals")
    hashes = _fields(bundle["hashes"], "policy fit implementation")
    if bundle["profile"] != "garnet-mixed-bundle.v1" or hashes != {
        "policy": POLICY,
        "fit": canonical_hash(bundle["fit"]),
        "implementation": IMPLEMENTATION,
    }:
        raise ValueError("unknown implementation, policy or fit")
    pred = bundle["prediction"]
    if (
        not is_object(pred)
        or "output" not in pred
        or canonical_hash({k: v for k, v in pred.items() if k != "output"})
        != canonical_hash({**common, "model_sha256": canonical_hash(hashes)})
    ):
        raise ValueError("candidate training or target lineage mismatch")
    side = _fields(bundle["intervals"], "profile prediction_sha256 level shots cells")
    if (
        side["profile"] != "garnet-intervals.v1"
        or side["prediction_sha256"] != canonical_hash(pred)
        or side["level"] != 0.9
        or type(side["shots"]) is not int
        or side["shots"] != 12288
    ):
        raise ValueError("interval companion mismatch")
    return bundle, pred, side


def _check_cell(
    p: object, ranges: object, x: tuple[float, ...], beta: list[float], cov: list[list[float]]
) -> None:
    """Check one cell's predictive mean, latent risk interval and binomial mixture count bounds."""
    mean = sum(a * b for a, b in zip(beta, x, strict=True))
    sd = math.sqrt(0.15**2 + sum(x[i] * x[j] * cov[i][j] for i in range(4) for j in range(4)))
    if not is_number(p) or not 0 < p < 1:
        raise ValueError("invalid risk")
    # Fine midpoint integral with independent nodes and normal density normalization.
    expected = math.fsum(
        math.exp(-0.5 * ((i + 0.5) / 40) ** 2) * _sigmoid(mean + sd * (i + 0.5) / 40)
        for i in range(-400, 400)
    ) / (40 * math.sqrt(2 * math.pi))
    if abs(expected - p) > 1e-10:
        raise ValueError("incorrect predictive mean")
    interval = _fields(ranges, "latent_risk observed_count")
    risk = _vector(interval["latent_risk"], 2)
    for bound, q in zip(risk, (0.05, 0.95), strict=True):
        if abs(_sigmoid(mean + NormalDist().inv_cdf(q) * sd) - bound) > 1e-10:
            raise ValueError("incorrect latent risk interval")
    obs = interval["observed_count"]
    if (
        not is_integers(obs)
        or len(obs) != 2
        or any(not 0 <= k <= 12288 for k in obs)
        or obs[0] > obs[1]
    ):
        raise ValueError("invalid observed count bounds")
    for k, q in zip(obs, (0.05, 0.95), strict=True):
        if count_cdf(k - 1, mean, sd) >= q + 1e-10 or count_cdf(k, mean, sd) < q - 1e-10:
            raise ValueError("incorrect binomial mixture quantile")


def verify(
    raw: bytes, registration: str, common: dict[str, Any], history: list[dict[str, Any]]
) -> tuple[dict[str, float] | None, dict[str, Any]]:
    bundle, pred, side = _bundle(raw, registration, common)
    beta, cov = _check_fit(bundle["fit"], history)
    out = pred["output"]
    if out == {"status": "abstain", "reason": "model_withdrawn"} and side["cells"] == {}:
        return None, {}
    fields = _fields(out, "status probabilities")
    if fields["status"] != "forecast":
        raise ValueError("invalid candidate status")
    ps = _fields(fields["probabilities"], " ".join(CELLS))
    ranges = _fields(side["cells"], " ".join(CELLS))
    for cell, x in zip(CELLS, X, strict=True):
        _check_cell(ps[cell], ranges[cell], x, beta, cov)
    return ps, ranges
