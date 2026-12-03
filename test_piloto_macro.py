from datetime import date
import unittest
import numpy as np
import pandas as pd
from piloto_macro import COST, evaluate, macro_feature, market_rows, year_split


class TestPilot(unittest.TestCase):
    def test_execution_next_open_and_exit(self):
        dates = pd.bdate_range("2018-01-01", periods=100)
        frame = pd.DataFrame({"date": dates.strftime("%Y-%m-%d"),
                              "open": 100. + np.arange(100),
                              "close": 200. + np.arange(100)})
        first = market_rows(frame, 10).iloc[0]
        self.assertEqual(first.session, dates[49])
        self.assertEqual(first.exit, dates[59])
        self.assertAlmostEqual(first.net, 259*(1-COST)/(150*(1+COST))-1)

    def test_training_purges_exit_equal_to_boundary(self):
        rows = pd.DataFrame({"session": pd.to_datetime(["2019-12-19","2019-12-20","2020-01-02"]),
                             "exit": pd.to_datetime(["2019-12-31","2020-01-01","2020-01-13"])})
        train, test = year_split(rows, 2020)
        self.assertEqual(train.index.tolist(), [0])
        self.assertEqual(test.index.tolist(), [2])

    def test_old_value_uses_same_knowledge_cutoff(self):
        class FakeArchive:
            def at(self, session, max_age=None, on_or_before=None):
                self.seen.append((session,max_age,on_or_before))
                return ({"status":"available","observation_date":"2020-02-05","value":"120"}
                        if on_or_before is None else
                        {"status":"available","observation_date":"2020-01-08","value":"100"})
        fake = FakeArchive()
        fake.seen = []
        current = date(2020,2,10)
        self.assertAlmostEqual(macro_feature(fake,current), .2)
        self.assertEqual(fake.seen,[(current,12,None),(current,None,date(2020,1,8))])

    def test_constant_macro_adds_no_advantage_only_reduces_coverage(self):
        days = pd.bdate_range("2016-01-01", periods=1400)
        rng = np.random.default_rng(42)
        rows = pd.DataFrame(rng.normal(size=(len(days),3)),columns=["r5","r20","sma50"])
        rows = rows.assign(session=days, exit=days+pd.offsets.BDay(10),
                           y=(rng.normal(size=len(days))>0).astype(float), macro=0.)
        rows.loc[100,"macro"] = np.nan
        out = evaluate(rows)
        self.assertAlmostEqual(out["scored"]["delta"],0.,places=12)
        self.assertEqual(out["eligible_paired_rows"],len(days)-1)
        self.assertEqual(out["scored"]["n"],int((days.year>=2019).sum()))
