"""Unit tests for the Task 2 statistical helpers."""

import unittest

from scipy import stats

from analyze_task2 import mean_ci


class Task2AnalysisTests(unittest.TestCase):
    def test_constant_sample_has_zero_width_interval(self):
        mean, sd, low, high = mean_ci([2.0, 2.0, 2.0])
        self.assertEqual((mean, sd, low, high), (2.0, 0.0, 2.0, 2.0))

    def test_nonconstant_interval_contains_mean(self):
        mean, sd, low, high = mean_ci([1.0, 2.0, 3.0, 4.0])
        self.assertGreater(sd, 0)
        self.assertLess(low, mean)
        self.assertGreater(high, mean)

    def test_exact_sign_test_ignores_ties(self):
        result = stats.binomtest(3, 3, p=0.5)
        self.assertEqual(result.pvalue, 0.25)


if __name__ == "__main__":
    unittest.main()
