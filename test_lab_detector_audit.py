from datetime import date
from unittest import TestCase

from lab_trajectory import trajectory_label
from lab_detector_audit import audit_detector
from lab_price_basis import ADJUSTED


class DetectorTest(TestCase):
    def setUp(self):
        self.days = [date(2019, 1, i) for i in range(1, 9)]
        self.params = dict(horizon=1, holdout_start=date(2020, 1, 1),
                           recovery_pct=5, adverse_pct=5, price_basis=ADJUSTED)
        self.cohort = self.days[:6]
        self.labels = {d: trajectory_label(d, self.days,
            {next_day: (100, close)}, **self.params)
            for d, next_day, close in zip(self.cohort, self.days[1:], [106, 99, 99, 106, 106, 106])}

    def test_matrix_missing_and_baseline(self):
        signals = dict(zip(self.cohort[:5], [True, True, False, False, None]))
        self.labels.pop(self.cohort[5])
        r = audit_detector("SPY", self.cohort, signals, self.labels, **self.params)
        self.assertEqual(r["matrix"], dict(true_positive=1, false_positive=1,
                                          true_negative=1, false_negative=1))
        self.assertEqual(r["excluded"], dict(signal=1, label=0, both=1))
        self.assertEqual(r["valid_count"], 4)
        self.assertEqual(r["prevalence_pct"], 50)
        self.assertEqual(r["never_alert_reference"]["false_negative"], 2)
        self.assertEqual(r["window_overlap"], dict(components=1, max_disjoint=2))

    def test_unavailable_not_negative(self):
        self.labels[self.cohort[0]] = trajectory_label(self.cohort[0], self.days, {}, **self.params)
        r = audit_detector("SPY", self.cohort[:1], {self.cohort[0]: True},
                           {self.cohort[0]: self.labels[self.cohort[0]]}, **self.params)
        self.assertEqual(r["valid_count"], 0)
        self.assertEqual(r["excluded"]["label"], 1)
        self.assertIsNone(r["prevalence_pct"])

    def test_protocol_and_holdout(self):
        d = self.cohort[0]
        with self.assertRaises(ValueError):
            audit_detector("SPY", [d], {d: True}, {d: self.labels[d] | {"horizon_closes": 2}}, **self.params)
        with self.assertRaises(ValueError):
            audit_detector("SPY", [date(2020, 1, 1)], {}, {}, **self.params)

    def test_adverse_objective_not_complement_of_recovery(self):
        days = self.cohort[:3]
        labels = {d: trajectory_label(d,self.days,{n:(100,close)},**self.params)
                  for d,n,close in zip(days,self.days[1:], [94,106,100])}
        signals = {d:True for d in days}
        out = audit_detector("SPY",days,signals,labels,**self.params,
                             objective="adverse_before_recovery_at_closes")
        self.assertEqual(out["matrix"]["true_positive"],1)
        self.assertEqual(out["matrix"]["false_positive"],2)
        self.assertEqual(out["prevalence_pct"],33.3333)
        self.assertEqual(out["objective"],"adverse_before_recovery_at_closes")
