"""Describe the observed rate floor separately from the protocol score."""
import numpy as np


def positive_rate_log_diagnostics(actual, predicted):
    a, p = np.asarray(actual, dtype=float), np.asarray(predicted, dtype=float)
    if (a.shape != p.shape or a.ndim != 1 or not a.size or not np.isfinite(a).all()
            or not np.isfinite(p).all() or np.any(a < 0) or np.any(p <= 0)):
        raise ValueError("expected matching finite nonnegative rates and positive predictions")
    positive = a > 0
    error = np.log(a[positive]) - np.log(p[positive])
    return {
        "floored_positive_rates": int(np.sum(positive & (a < 1e-12))),
        "zero_rates": int(np.sum(~positive)),
        "unfloored_positive_log_rmse": float(np.sqrt(np.mean(error**2))) if error.size else None,
    }
