"""Descriptive design-rank and ridge-effective degrees, not validation scores."""
import numpy as np


def design_support(design: np.ndarray, penalty: np.ndarray) -> dict:
    x = np.asarray(design, dtype=float)
    p = np.asarray(penalty, dtype=float)
    if (x.ndim != 2 or min(x.shape) == 0 or p.shape != (x.shape[1],)
            or not np.isfinite(x).all() or not np.isfinite(p).all() or np.any(p <= 0)):
        raise ValueError('expected nonempty finite design and positive diagonal penalty')
    scale = float(np.max(np.abs(x)))
    if scale == 0:
        rank, effective = 0, 0.0
    else:
        normalized = x / scale
        rank = int(np.linalg.matrix_rank(normalized))
        # Scale the penalty and design separately to keep the weighted
        # singular-value decomposition finite even for extreme units.
        root = np.sqrt(p)
        smallest = float(root.min())
        weighted = normalized * (smallest / root)
        if np.any((x != 0) & (weighted == 0)):
            raise ValueError("weighted design exceeds supported numerical dynamic range")
        singular = np.linalg.svd(weighted, compute_uv=False)
        positive = singular[singular > 0]
        logs = np.log(positive) + np.log(scale) - np.log(smallest)
        # sigma²/(1+sigma²) in the log domain, without overflow.
        effective = float(np.exp(-np.logaddexp(0.0, -2 * logs)).sum())
    return {'observations': x.shape[0], 'columns': x.shape[1], 'numerical_rank': rank,
            'algebraic_residual_rows': x.shape[0] - rank,
            'sample_saturated': rank == x.shape[0], 'ridge_effective_df': float(effective)}
