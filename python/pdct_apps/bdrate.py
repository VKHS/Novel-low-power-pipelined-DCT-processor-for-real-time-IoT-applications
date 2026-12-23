"""Bjoentegaard differences between two rate-distortion curves (ITU-T VCEG-M33), with piecewise
cubic interpolation of log-rate over quality."""
from __future__ import annotations

import numpy as np


def bd_rate(rate_a, q_a, rate_b, q_b) -> float:
    """Average rate difference of curve b against curve a at equal quality, in per cent."""
    from scipy.interpolate import PchipInterpolator
    ia, ib = np.argsort(q_a), np.argsort(q_b)
    qa, qb = np.asarray(q_a, float)[ia], np.asarray(q_b, float)[ib]
    la, lb = np.log(np.asarray(rate_a, float)[ia]), np.log(np.asarray(rate_b, float)[ib])
    lo, hi = max(qa[0], qb[0]), min(qa[-1], qb[-1])
    if hi <= lo or np.any(np.diff(qb) <= 0) or np.any(np.diff(qa) <= 0):
        return float("nan")
    d = (PchipInterpolator(qb, lb).integrate(lo, hi) - PchipInterpolator(qa, la).integrate(lo, hi)) / (hi - lo)
    return float(100 * (np.exp(d) - 1))


def bd_quality(rate_a, q_a, rate_b, q_b) -> float:
    """Average quality difference of curve b against curve a at equal rate."""
    from scipy.interpolate import PchipInterpolator
    ia, ib = np.argsort(rate_a), np.argsort(rate_b)
    la, lb = np.log(np.asarray(rate_a, float)[ia]), np.log(np.asarray(rate_b, float)[ib])
    qa, qb = np.asarray(q_a, float)[ia], np.asarray(q_b, float)[ib]
    lo, hi = max(la[0], lb[0]), min(la[-1], lb[-1])
    return float((PchipInterpolator(lb, qb).integrate(lo, hi) - PchipInterpolator(la, qa).integrate(lo, hi)) / (hi - lo))
