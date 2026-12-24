import math
import unittest
from aevum.score_diagnostics import positive_rate_log_diagnostics
from aevum.verify import verify_rate_floor

class RateFloorTests(unittest.TestCase):
    def test_floor_can_reverse_correct_positive_forecast(self):
        a=positive_rate_log_diagnostics([1e-20],[1e-20])
        b=positive_rate_log_diagnostics([1e-20],[1e-12])
        self.assertEqual(a["unfloored_positive_log_rmse"],0)
        self.assertAlmostEqual(b["unfloored_positive_log_rmse"],8*math.log(10))
        self.assertEqual(a["floored_positive_rates"],1)
        self.assertEqual(a["zero_rates"],0)
        verify_rate_floor([1e-20],[1e-20],a)
        with self.assertRaises(ValueError):
            verify_rate_floor([1e-20],[1e-20],dict(a,floored_positive_rates=True))
        with self.assertRaises(ValueError):
            verify_rate_floor([1e-20],[1e-20],b)

    def test_explicit_zero_and_ordinary_positive_control(self):
        result=positive_rate_log_diagnostics([0,0.01],[0.01,0.01])
        self.assertEqual(result["zero_rates"],1)
        self.assertEqual(result["floored_positive_rates"],0)
        self.assertEqual(result["unfloored_positive_log_rmse"],0)
        verify_rate_floor([0,0.01],[0.01,0.01],result)
        only=positive_rate_log_diagnostics([0],[0.01])
        self.assertIsNone(only["unfloored_positive_log_rmse"])
        verify_rate_floor([0],[0.01],only)
