"""Dependence-preserving forecast uncertainty and interval scoring."""

from dataclasses import dataclass
from numpy.typing import NDArray

import numpy as np

from .ages import Age, validate_grid
Float = NDArray[np.float64]

LEVELS = (0.50, 0.80, 0.95)


def expectancy(ages: tuple[Age, ...], rates: Float) -> Float:
    """Vectorized constant-force e0 recurrence for Monte Carlo arrays."""
    validate_grid(ages)
    rates = np.asarray(rates, dtype=np.float64)
    if rates.ndim == 0 or rates.size == 0 or rates.shape[-1] != len(ages) or not np.isfinite(rates).all() or np.any(rates < 0):
        raise ValueError("invalid sampled rate or age-grid shape")
    if np.any(rates[..., -1] <= 0):
        raise ValueError("forecast terminal rate must be positive")
    remaining = 1 / rates[..., -1]
    for i in range(len(ages) - 2, -1, -1):
        width = ages[i].width
        rate = rates[..., i]
        force = width * rate
        lived = np.full_like(rate, width)
        np.divide(-np.expm1(-force), rate, out=lived, where=rate != 0)
        remaining = lived + np.exp(-force) * remaining
    if not np.isfinite(remaining).all():
        raise ValueError("nonfinite sampled expectancy")
    return remaining


def survival(ages: tuple[Age, ...], rates: Float) -> Float:
    validate_grid(ages)
    rates = np.asarray(rates, dtype=np.float64)
    if rates.ndim == 0 or rates.size == 0 or rates.shape[-1] != len(ages) or not np.isfinite(rates).all() or np.any(rates < 0):
        raise ValueError("invalid rate for sampled survival")
    width = np.array([age.width for age in ages[:-1]])
    elapsed = np.cumsum(rates[..., :-1] * width, axis=-1)
    return np.concatenate((np.ones_like(rates[..., :1]), np.exp(-elapsed)), axis=-1)


@dataclass(frozen=True, slots=True)
class Calibration:
    innovations: Float
    endpoint_count_sd: Float
    endpoint_exposure_sd: float

    @classmethod
    def from_fit(
        cls, fitted: Float, deaths: Float, exposure: Float,
        *, exposure_cv: float = 0.02,
    ) -> "Calibration":
        if fitted.shape != deaths.shape or exposure.shape != fitted.shape or fitted.ndim != 3:
            raise ValueError("calibration arrays must match by population, year and age")
        if 0 in fitted.shape or fitted.shape[1] < 12 or not 0 <= exposure_cv <= 0.5:
            raise ValueError("calibration history or denominator sensitivity outside supported limits")
        if not np.isfinite(fitted).all():
            raise ValueError("calibration requires finite fitted log rates")
        if not np.isfinite(deaths).all() or np.any(deaths < 0):
            raise ValueError("calibration requires finite nonnegative death counts")
        if not np.isfinite(exposure).all() or np.any(exposure <= 0):
            raise ValueError("calibration requires finite positive exposure")
        positive = np.where(deaths > 0, deaths, 0.5)
        # Preserve the ordinary computation while avoiding intermediate ratio
        # underflow/overflow for finite synthetic units.
        with np.errstate(over="ignore", under="ignore", divide="ignore"):
            ratio = positive / exposure
        usable = np.isfinite(ratio) & (ratio > 0)
        pseudo = np.log(np.where(usable, ratio, 1.0))
        pseudo = np.where(usable, pseudo, np.log(positive) - np.log(exposure))
        residual = pseudo - fitted
        innovations = np.diff(residual, axis=1)
        innovations -= innovations.mean(axis=1, keepdims=True)
        # This cap limits single-year register anomalies from defining every future step.
        innovations = np.clip(innovations, -0.65, 0.65)
        innovations -= innovations.mean(axis=1, keepdims=True)
        sampling_sd = 1 / np.sqrt(deaths[:, -3:, :].sum(axis=1) + 1)
        return cls(innovations, np.minimum(sampling_sd, 0.75), exposure_cv)

    def paths(self, log_rate: Float, *, draws: int, seed: int, block: int = 3) -> Float:
        if log_rate.ndim != 3 or not 1 <= draws <= 512 or not 1 <= block <= 12:
            raise ValueError("invalid forecast shape or draw budget")
        groups, steps, ages = log_rate.shape
        if 0 in log_rate.shape or not np.isfinite(log_rate).all():
            raise ValueError("forecast log rates require nonempty axes and finite values")
        if self.innovations.shape[0] != groups or self.innovations.shape[-1] != ages:
            raise ValueError("calibration and target axes differ")
        rng = np.random.default_rng(seed)
        history = self.innovations.shape[1]
        if history == 0:
            raise ValueError("calibration history must contain annual innovations")
        effective_block = min(block, history)
        starts = rng.integers(0, history - effective_block + 1,
                              size=(draws, (steps + effective_block - 1) // effective_block))
        time = (starts[..., None] + np.arange(effective_block)).reshape(draws, -1)[:, :steps]
        # Synchronized calendar blocks preserve cross-age and cross-population dependence.
        residual_steps = self.innovations[:, time, :].transpose(1, 0, 2, 3)
        trajectory = np.cumsum(residual_steps, axis=2)
        count_noise = rng.normal(size=(draws, groups, 1, ages)) * self.endpoint_count_sd[None, :, None, :]
        exposure_noise = rng.normal(size=(draws, groups, 1, 1)) * self.endpoint_exposure_sd
        return np.exp(np.clip(log_rate[None, ...] + trajectory + count_noise - exposure_noise, -25, 8))


def interval(values: Float, level: float) -> tuple[Float, Float]:
    values = np.asarray(values, dtype=np.float64)
    if level not in LEVELS or values.ndim == 0 or values.size == 0 or not np.isfinite(values).all():
        raise ValueError("invalid predictive draw set or nominal level")
    alpha = (1 - level) / 2
    low, high = np.quantile(values, [alpha, 1 - alpha], axis=0)
    return low, high


def interval_score(low: Float, high: Float, truth: Float, level: float) -> Float:
    # Scores use the same binary64 domain as predictive draws; promote before
    # subtraction so unsigned counts and signed integer bounds cannot wrap.
    low = np.asarray(low, dtype=np.float64)
    high = np.asarray(high, dtype=np.float64)
    truth = np.asarray(truth, dtype=np.float64)
    if low.shape != high.shape or low.shape != truth.shape or truth.size == 0:
        raise ValueError("interval bounds and outcomes must have identical nonempty support")
    if not np.isfinite(low).all() or not np.isfinite(high).all() or not np.isfinite(truth).all():
        raise ValueError("interval scores require finite outcomes and bounds")
    if np.any(low > high) or not 0 < level < 1:
        raise ValueError("invalid prediction interval")
    penalty = 2 / (1 - level)
    with np.errstate(over="ignore", invalid="ignore"):
        score = high - low + penalty * (np.maximum(low - truth, 0) + np.maximum(truth - high, 0))
    if not np.isfinite(score).all():
        raise ValueError("interval score exceeds finite binary64 range")
    return score


def weighted_interval_score(draws: Float, truth: Float) -> Float:
    if draws.ndim < 1 or draws.shape[0] == 0 or draws.shape[1:] != truth.shape or truth.size == 0:
        raise ValueError("predictive draws and outcomes must have identical nonempty support")
    if not np.isfinite(draws).all() or not np.isfinite(truth).all():
        raise ValueError("interval scores require finite draws and outcomes")
    median = np.median(draws, axis=0)
    value = 0.5 * np.abs(median - truth)
    for level in LEVELS:
        low, high = interval(draws, level)
        value += (1 - level) / 2 * interval_score(low, high, truth, level)
    return value / (len(LEVELS) + 0.5)
