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
