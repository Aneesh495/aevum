"""Regression coverage for forecast uncertainty input validation."""

import unittest

import numpy as np

from aevum.uncertainty import Calibration, interval_score, weighted_interval_score


class CalibrationTests(unittest.TestCase):
    def setUp(self):
        self.fitted = np.full((2, 12, 3), -4.0)
        self.deaths = np.full_like(self.fitted, 20.0)
        self.exposure = np.full_like(self.fitted, 1000.0)

    def test_fit_rejects_invalid_counts_exposures_and_predictions(self):
        bad_inputs = (
            ("fitted", np.nan),
            ("fitted", np.inf),
            ("deaths", -1.0),
            ("deaths", np.nan),
            ("exposure", 0.0),
            ("exposure", -1.0),
            ("exposure", np.inf),
        )
        for name, invalid in bad_inputs:
            with self.subTest(name=name, invalid=invalid):
                inputs = {key: getattr(self, key).copy() for key in ("fitted", "deaths", "exposure")}
                inputs[name][0, 0, 0] = invalid
                with self.assertRaises(ValueError):
                    Calibration.from_fit(**inputs)

    def test_paths_reject_invalid_predictions_and_empty_horizon(self):
        calibration = Calibration.from_fit(self.fitted, self.deaths, self.exposure)
        for log_rate in (np.full((2, 3, 3), np.nan),
                         np.full((2, 3, 3), np.inf),
                         np.empty((2, 0, 3))):
            with self.subTest(shape=log_rate.shape, first=log_rate.flat[0] if log_rate.size else None):
                with self.assertRaises(ValueError):
                    calibration.paths(log_rate, draws=8, seed=123)

    def test_zero_deaths_still_produce_reproducible_finite_draws(self):
        self.deaths[0, 0, 0] = 0
        calibration = Calibration.from_fit(self.fitted, self.deaths, self.exposure)
        draws = calibration.paths(self.fitted[:, :3, :], draws=8, seed=123)
        self.assertEqual(draws.shape, (8, 2, 3, 3))
        self.assertTrue(np.isfinite(draws).all())
        self.assertTrue((draws > 0).all())
        np.testing.assert_array_equal(
            draws, calibration.paths(self.fitted[:, :3, :], draws=8, seed=123),
        )


class IntervalScoreTests(unittest.TestCase):
    def test_rejects_broadcasted_or_empty_outcomes(self):
        low, high = np.zeros((2, 3)), np.ones((2, 3))
        for truth in (np.zeros((3,)), np.zeros((2, 1))):
            with self.subTest(shape=truth.shape, metric="interval"):
                with self.assertRaises(ValueError):
                    interval_score(low, high, truth, 0.8)
            with self.subTest(shape=truth.shape, metric="weighted"):
                with self.assertRaises(ValueError):
                    weighted_interval_score(np.zeros((5, 2, 3)), truth)
        with self.assertRaises(ValueError):
            weighted_interval_score(np.empty((0, 2)), np.zeros(2))
        with self.assertRaises(ValueError):
            interval_score(np.empty(0), np.empty(0), np.empty(0), 0.8)

    def test_matching_scalar_and_multiaxis_support(self):
        self.assertEqual(interval_score(np.array(1.), np.array(3.), np.array(4.), 0.5), 6.)
        draws = np.ones((5, 2, 3))
        np.testing.assert_array_equal(weighted_interval_score(draws, np.ones((2, 3))), np.zeros((2, 3)))


if __name__ == "__main__":
    unittest.main()


class VectorizedInputContractTests(unittest.TestCase):
    def test_integer_rates_promote_to_finite_float_results(self):
        from aevum.ages import Age
        from aevum.uncertainty import expectancy, survival
        ages=(Age(0,1),Age(1,None))
        rates=np.array([[0,1],[1,2]],dtype=np.int64)
        actual=expectancy(ages,rates)
        self.assertAlmostEqual(actual[0],2.)
        self.assertAlmostEqual(actual[1],1.-np.exp(-1)/2)
        self.assertEqual(survival(ages,rates).dtype,np.float64)

    def test_scalar_and_empty_rate_arrays_fail_explicitly(self):
        from aevum.ages import Age
        from aevum.uncertainty import expectancy, survival, interval
        ages=(Age(0,1),Age(1,None))
        for bad in (np.array(.2),np.empty((0,2)),np.array([])):
            for reader in (expectancy,survival):
                with self.subTest(reader=reader,bad=bad.shape),self.assertRaises(ValueError):
                    reader(ages,bad)
        with self.assertRaises(ValueError):
            interval(np.array(1.),.95)

class CalibrationCalendarBlockTests(unittest.TestCase):
    def test_requested_block_longer_than_history_does_not_repeat_boundary_inside_block(self):
        # Eleven annual transitions are supported by a twelve-year calibration.
        # A requested 12-step block must be clipped to 11, not wrap inside it.
        innovations = np.arange(1,12,dtype=float).reshape(1,11,1) * 0.001
        calibration = Calibration(innovations,np.zeros((1,1)),0.0)
        paths = calibration.paths(np.zeros((1,24,1)),draws=1,seed=4,block=12)
        expected = np.tile(innovations.reshape(-1),3)[:24]
        np.testing.assert_allclose(np.diff(np.r_[0.,np.log(paths[0,0,:,0])]),expected,atol=1e-14)


class ExtremeLogRatioTests(unittest.TestCase):
    def test_finite_log_ratio_survives_intermediate_underflow_and_overflow(self):
        deaths = np.full((1, 12, 2), 1e-250)
        exposure = np.full_like(deaths, 1e250)
        # Opposite scale on the second synthetic dimension; no real life-table claim.
        deaths[..., 1] = 1e250
        exposure[..., 1] = 1e-250
        fitted = np.log(deaths) - np.log(exposure)
        with np.errstate(all="ignore"):
            calibration = Calibration.from_fit(fitted, deaths, exposure)
        np.testing.assert_array_equal(calibration.innovations, np.zeros((1, 11, 2)))
        self.assertTrue(np.isfinite(calibration.paths(np.zeros((1, 2, 2)), draws=2, seed=1)).all())
        # Ordinary representable ratios retain the original residual arithmetic.
        ordinary = Calibration.from_fit(np.full((1, 12, 1), -4.),
                                        np.full((1, 12, 1), 20.), np.full((1, 12, 1), 1000.))
        np.testing.assert_array_equal(ordinary.innovations, np.zeros((1, 11, 1)))


class IntervalScoreArithmeticTests(unittest.TestCase):
    def test_unsigned_and_signed_intervals_score_in_float_domain(self):
        # Ordinary unsigned outcomes must not underflow in the inactive tail.
        low = np.array([10, 10, 10], dtype=np.uint64)
        high = np.array([20, 20, 20], dtype=np.uint64)
        truth = np.array([5, 15, 25], dtype=np.uint64)
        np.testing.assert_array_equal(interval_score(low, high, truth, 0.5),
                                      np.array([30., 10., 30.]))
        # Signed integer width would overflow before the score's float penalty.
        score = interval_score(np.array([-9_000_000_000_000_000_000]),
                               np.array([9_000_000_000_000_000_000]),
                               np.array([0]), 0.8)
        np.testing.assert_allclose(score, [1.8e19], rtol=1e-15)

    def test_unrepresentable_interval_score_is_explicit_failure(self):
        with np.errstate(all="ignore"):
            with self.assertRaisesRegex(ValueError, "finite binary64"):
                interval_score(np.array([-1e308]), np.array([1e308]), np.array([0.]), 0.8)
