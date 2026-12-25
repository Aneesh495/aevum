import unittest
import numpy as np
from aevum.design_support import design_support

class DesignSupportTests(unittest.TestCase):
    def test_rank_and_ridge_degrees_are_distinct(self):
        x=np.array([[1.,1.,0.],[0.,0.,2.]])
        report=design_support(x,np.ones(3))
        self.assertEqual(report['observations'],2)
        self.assertEqual(report['columns'],3)
        self.assertEqual(report['numerical_rank'],2)
        self.assertEqual(report['algebraic_residual_rows'],0)
        self.assertTrue(report['sample_saturated'])
        # Nonzero eigenvalues of X^T X are 2 and 4.
        self.assertAlmostEqual(report['ridge_effective_df'], 2/3+4/5)

    def test_duplicate_columns_do_not_invent_independent_rank(self):
        x=np.array([[1.,1.],[2.,2.],[3.,3.],[4.,4.]])
        report=design_support(x,np.array([.1,.1]))
        self.assertEqual(report['numerical_rank'],1)
        self.assertEqual(report['algebraic_residual_rows'],3)
        self.assertFalse(report['sample_saturated'])
        self.assertAlmostEqual(report['ridge_effective_df'], 60/60.1)

    def test_invalid_shapes_or_penalty_fail_closed(self):
        for x,p in [(np.ones((2,2)),np.array([0.,1.])),(np.ones((2,2)),np.array([1.])),
                    (np.array([[np.nan]]),np.ones(1))]:
            with self.subTest(x=x,p=p), self.assertRaises(ValueError): design_support(x,p)

class DesignExtremeTests(unittest.TestCase):
    def test_large_finite_weighted_design_does_not_overflow(self):
        report=design_support(np.array([[1e308]]),np.array([1e-300]))
        self.assertEqual(report["numerical_rank"],1)
        self.assertEqual(report["ridge_effective_df"],1.0)

    def test_small_and_zero_design_remain_distinct(self):
        report=design_support(np.array([[1e-300]]),np.array([1e-300]))
        self.assertEqual(report["numerical_rank"],1)
        self.assertAlmostEqual(report["ridge_effective_df"]/1e-300,1.0,places=12)
        report=design_support(np.zeros((2,1)),np.array([1e-300]))
        self.assertEqual(report["numerical_rank"],0)
        self.assertEqual(report["ridge_effective_df"],0.0)

    def test_moderate_scaled_spectrum_matches_independent_hat_trace(self):
        rng=np.random.default_rng(505)
        for _ in range(32):
            x=rng.normal(size=(7,4))
            p=10**rng.uniform(-4,4,size=4)
            expected=np.trace(x@np.linalg.solve(x.T@x+np.diag(p),x.T))
            self.assertAlmostEqual(design_support(x,p)["ridge_effective_df"],expected,places=10)

    def test_unrepresentable_weighted_range_is_explicit(self):
        with self.assertRaisesRegex(ValueError, "dynamic range"):
            design_support(np.array([[1e308,1e-308]]),np.ones(2))
