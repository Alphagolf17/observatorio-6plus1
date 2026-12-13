import random
import unittest

from lab_paired_bootstrap import paired_mean_interval


class PairedBootstrapTests(unittest.TestCase):
    def test_constant_pair_difference_cancels_common_shocks(self):
        rows = [(i, 1_000_000 * i + 2, 1_000_000 * i) for i in range(12)]
        result = paired_mean_interval(rows, block_size=3)
        self.assertEqual((result.estimate, result.lower, result.upper), (2, 2, 2))

    def test_same_seed_and_explicit_reconstruction_with_partial_block(self):
        values = [0, 0, 0, 1, 1, 1, -3, -3, -3, 5, 5, 5, 9]
        rows = [(20 + i, y, 0) for i, y in enumerate(values)]
        kwargs = dict(block_size=3, seed=42, repetitions=201, confidence=0.75)
        actual = paired_mean_interval(rows, **kwargs)
        rng = random.Random(42)
        samples = []
        for _ in range(201):
            starts = [rng.randrange(11) for _ in range(5)]
            path = [v for i in starts for v in values[i:i + 3]]
            samples.append(sum(path[:13]) / 13)
        samples.sort()
        self.assertEqual((actual.lower, actual.upper), (samples[25], samples[175]))
        self.assertEqual(actual.estimate, sum(values) / 13)
        self.assertEqual(actual, paired_mean_interval(rows, **kwargs))

    def test_rejects_gaps_duplicates_and_out_of_order_sessions(self):
        for bad_index in (14, 4, 3):
            rows = [(i if i != 5 else bad_index, 0, 1) for i in range(12)]
            with self.subTest(bad_index=bad_index), self.assertRaisesRegex(ValueError, "consecutivos"):
                paired_mean_interval(rows, block_size=3)

    def test_rejects_invalid_scores_and_insufficient_history(self):
        for bad in (None, float("nan"), float("inf")):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "finitos"):
                paired_mean_interval([(0, 0, bad)], block_size=2)
        with self.assertRaisesRegex(ValueError, "cuatro"):
            paired_mean_interval([(i, 0, 0) for i in range(7)], block_size=2)
        with self.assertRaisesRegex(ValueError, "block_size"):
            paired_mean_interval([], block_size=1)


if __name__ == "__main__":
    unittest.main()
