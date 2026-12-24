import unittest
from aevum.score_diagnostics import summarize_stratum_metrics


class MetricExtremaTests(unittest.TestCase):
    def test_rare_error_is_reported_even_when_pooled_mean_is_small(self):
        rows = [{"mae_e0": 0., "wis_e0": 0., "bias_e0": 0.} for _ in range(99)]
        rows.append({"mae_e0": 10., "wis_e0": 20., "bias_e0": -10.})
        result = summarize_stratum_metrics(rows)
        self.assertAlmostEqual(result["mae_e0"], .1)
        self.assertAlmostEqual(result["wis_e0"], .2)
        self.assertAlmostEqual(result["bias_e0"], -.1)
        self.assertEqual(result["max_mae_e0"], 10.)
        self.assertEqual(result["max_wis_e0"], 20.)

    def test_constant_and_single_row_controls(self):
        row = {"mae_e0": 2., "wis_e0": 3., "bias_e0": -2.}
        for n in (1, 12):
            result = summarize_stratum_metrics([row] * n)
            self.assertEqual(result["mae_e0"], result["max_mae_e0"])
            self.assertEqual(result["wis_e0"], result["max_wis_e0"])
        with self.assertRaises(ValueError):
            summarize_stratum_metrics([])
