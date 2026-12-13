import unittest

from lab_walk_forward import Fold, OverlapAudit, audit_validation_overlap, walk_forward


class WalkForwardTests(unittest.TestCase):
    def plan(self, ends, **kwargs):
        config = dict(first_validation=5, validation_size=3, holdout_start=13)
        config.update(kwargs)
        return walk_forward(ends, **config)

    def test_purge_at_equal_boundary(self):
        ends = [i + 2 if i < 13 else None for i in range(15)]
        fold = self.plan(ends)[0]
        self.assertEqual(fold.train, (0, 1, 2))
        self.assertEqual(fold.purged, (3, 4))
        self.assertEqual(fold.validation, (5, 6, 7))

    def test_embargo_excludes_recent_even_with_known_outcomes(self):
        ends = list(range(15))
        fold = self.plan(ends, embargo=2)[0]
        self.assertEqual(fold.train, (0, 1, 2))
        self.assertEqual(fold.embargoed, (3, 4))
        self.assertFalse(fold.purged)

    def test_delayed_and_missing_labels_purged(self):
        ends = list(range(15))
        ends[0], ends[1] = None, 7
        first, second, _ = self.plan(ends)
        self.assertEqual(first.purged, (0, 1))
        self.assertIn(1, second.train)
        self.assertNotIn(0, second.train)

    def test_validation_never_touches_holdout_even_at_equal_boundary(self):
        ends = list(range(15))
        ends[10], ends[11], ends[12] = 12, 13, None
        folds = self.plan(ends)
        self.assertEqual(folds[1].validation, (8, 9, 10))
        self.assertFalse(folds[-1].validation)
        self.assertEqual(folds[-1].validation_crossing_holdout, (11, 12))

    def test_invariants_across_horizons_and_embargoes(self):
        for horizon in (1, 5, 10, 20, 60, 120):
            for embargo in (0, 5, 20):
                ends = [i + horizon if i + horizon < 600 else None
                        for i in range(600)]
                folds = self.plan(ends, first_validation=180, validation_size=31,
                                  holdout_start=500, embargo=embargo)
                seen = set()
                for fold in folds:
                    before = fold.validation + fold.validation_crossing_holdout
                    start = min(before)
                    self.assertTrue(all(i < start - embargo and ends[i] < start
                                        for i in fold.train))
                    self.assertTrue(all(ends[i] < 500 for i in fold.validation))
                    self.assertFalse(seen.intersection(fold.validation))
                    seen.update(fold.validation)

    def test_rejects_bad_configuration_and_labels(self):
        ends = list(range(15))
        for opts in (dict(holdout_start=15), dict(embargo=True), dict(embargo=-1),
                     dict(first_validation=13), dict(validation_size=0),
                     dict(min_train=6)):
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                self.plan(ends, **opts)
        ends[4] = 3
        with self.assertRaises(ValueError):
            self.plan(ends)

    def test_wholly_purged_validation_errors(self):
        ends = list(range(5)) + [None] * 10
        with self.assertRaisesRegex(ValueError, "No hay validación"):
            self.plan(ends)


def validation(*indices):
    return Fold((), indices, (), (), ())


class OverlapAuditTest(unittest.TestCase):
    def test_components_across_folds_and_inclusive_endpoint(self):
        ends = [None, 4, None, None, 6, 7, None, None, 9, None]
        self.assertEqual(audit_validation_overlap((validation(1, 4), validation(5, 8)), ends),
                         OverlapAudit(4, 2, 9, 3))

    def test_maximum_is_not_earliest_start_when_windows_differ(self):
        ends = [8, 2, None, 4, None, 7, None, None, None]
        self.assertEqual(audit_validation_overlap((validation(0, 1, 3, 5),), ends),
                         OverlapAudit(4, 1, 9, 3))

    def test_rejects_duplicate_and_unobservable_results(self):
        for folds, ends in (
            ((validation(1), validation(1)), [None, 2, None]),
            ((validation(1),), [None, None, None]),
            ((validation(-1),), [1, None]),
        ):
            with self.subTest(folds=folds), self.assertRaises(ValueError):
                audit_validation_overlap(folds, ends)
