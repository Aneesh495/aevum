"""Descriptive design-rank and ridge-effective degrees, not validation scores."""
import numpy as np


def design_support(design: np.ndarray, penalty: np.ndarray) -> dict:
    x = np.asarray(design, dtype=float)
    p = np.asarray(penalty, dtype=float)
    if (x.ndim != 2 or min(x.shape) == 0 or p.shape != (x.shape[1],)
            or not np.isfinite(x).all() or not np.isfinite(p).all() or np.any(p <= 0)):
        raise ValueError('expected nonempty finite design and positive diagonal penalty')
    rank = int(np.linalg.matrix_rank(x))
    # Scaling by sqrt(p) reduces an anisotropic penalty to isotropic ridge.
    # The singular spectrum yields tr(X (X^T X + P)^-1 X^T) without building
    # an observations-square hat matrix. The ratio is stable for large values.
    singular = np.linalg.svd(x / np.sqrt(p), compute_uv=False)
    effective = np.sum((singular / np.hypot(singular, 1.0)) ** 2)
    return {'observations': x.shape[0], 'columns': x.shape[1], 'numerical_rank': rank,
            'algebraic_residual_rows': x.shape[0] - rank,
            'sample_saturated': rank == x.shape[0], 'ridge_effective_df': float(effective)}
