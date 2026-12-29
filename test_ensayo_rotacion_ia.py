"""Escenarios artificiales para ROTACION-IA-LAB-001. Sin red ni series publicadas."""
from dataclasses import replace
from datetime import datetime, time, timezone
import json
import unittest
from unittest.mock import Mock

import ensayo_rotacion_ia as lab
from radar_empresas import Bar, GROUPS
from test_radar_empresas import chart

NOW = datetime(2026, 12, 29, tzinfo=timezone.utc)
DAYS = lab.required_sessions(lab.END, 260, NOW, years={2026})
CUT = DAYS.index(lab.FIRST)


def synthetic(symbol):
    payload = chart(symbol)
    result, = payload["chart"]["result"]
    result["timestamp"] = [int(datetime.combine(day, time(9, 30), lab.NY).timestamp()) for day in DAYS]
    for group in result["indicators"].values():
        for key, values in group[0].items():
            group[0][key] = [values[0]] * len(DAYS)
    return payload


def sample():
    return {s: ([Bar(d, 104, 100, 102, 150, 102) for d in DAYS], [101.] * len(DAYS))
            for s in ("MU", "SMH", "SPY")}


def setup(key="a"):
    return dict(state="preparación", pattern="prueba", event=key,
                level=100, max_price=102, invalidation=99, target=110)


def sequence(rules):
    return lambda bars: rules.get(DAYS.index(bars[-1].day)-CUT, {"state": "vigilancia"})


class Boundaries(unittest.TestCase):
    def test_end_to_end_real_detector_synthetic_retest(self):
        def loader(symbol):
            payload = synthetic(symbol)
            if symbol == "MU":
                item, = payload["chart"]["result"]
                quote, = item["indicators"]["quote"]
                quote["high"][CUT-50] = 118
                for i, values in ((CUT-1, (100, 106, 99, 105, 250)),
                                  (CUT, (103, 105, 102, 103, 100)),
                                  (CUT+1, (103, 104, 100, 101, 100))):
                    for field, value in zip(("open", "high", "low", "close", "volume"), values):
                        quote[field][i] = value
                    item["indicators"]["adjclose"][0]["adjclose"][i] = values[3] / 2
            return payload
        r = lab.run(NOW, loader)
        event, = r["events"]
        self.assertEqual((event["symbol"], event["observed"]), ("MU", str(lab.FIRST)))
        self.assertEqual((event["entry"], event["adjusted_open"]), (str(DAYS[CUT+1]), 51.5))
        self.assertEqual(event["outcome"], "invalidación")
        self.assertEqual(r["summary"][10]["losses"], 1)

    def test_calendar_and_frozen_universe(self):
        fetch = Mock()
        with self.assertRaises(ValueError):
            lab.run(NOW.replace(day=24, hour=17), fetch)
        fetch.assert_not_called()
        self.assertEqual(len(lab.GROUP), 19)
        self.assertEqual(len(set(lab.GROUP.values())), 5)
        self.assertEqual({s: GROUPS["ampliado"][s] for s in lab.GROUP}, lab.GROUP)
        result = lab.run(NOW, synthetic)
        self.assertEqual(result["coverage"], 19)
        self.assertEqual(result["counts"]["cuts"], 2033)
        self.assertEqual(len(result["series_sha256"]), 25)
        self.assertEqual(result["summary"][10]["cases"], 0)
        self.assertIsNone(result["summary"][25]["means"])
        self.assertIn("no estimables", " ".join(lab.markdown(result)))
        json.dumps(result, allow_nan=False)

    def test_missing_data_only_excludes_dependent_companies(self):
        def partial(s):
            if s == "XLK":
                raise TimeoutError("detalle privado")
            p = synthetic(s)
            if s == "MU":
                t = p["chart"]["result"][0]["timestamp"]
                t[CUT+1] = t[CUT]
            return p
        r = lab.run(NOW, partial)
        self.assertEqual(r["coverage"], 13)
        self.assertEqual(r["missing"]["MU"], ["MU"])
        self.assertEqual(r["missing"]["ORCL"], ["XLK"])
        self.assertNotIn("detalle privado", str(r))
        self.assertEqual(r["counts"]["cuts"], 13*107)
        no_spy = lab.run(NOW, lambda s: None if s == "SPY" else synthetic(s))
        self.assertEqual(no_spy["coverage"], 0)
        self.assertIn("Sin empresas evaluables", " ".join(lab.markdown(no_spy)))

    def test_opens_adjusted_once_and_fingerprint_tracks_revisions(self):
        payload = synthetic("MU")
        bars, opens = lab.adjusted(payload, "MU", DAYS)
        self.assertEqual(opens[CUT], 50)
        self.assertEqual(bars[CUT].high, 51)
        digest = lab.fingerprint(bars, opens)
        opens[CUT] += .01
        self.assertNotEqual(digest, lab.fingerprint(bars, opens))

    def test_lookback_costs_matching_dates_and_alternative_exit(self):
        calls = []
        def detector(window):
            i = CUT + len(calls)
            self.assertEqual([x.day for x in window], DAYS[i-120:i+1])
            calls.append(i)
            return setup() if i == CUT else {"state": "vigilancia"}
        data = sample()
        bars, opens = data["MU"]
        opens[CUT+1] = 102
        bars[CUT+1] = replace(bars[CUT+1], low=98)
        bars[CUT+10] = replace(bars[CUT+10], high=112, close=111)
        data["SPY"][1][CUT+1] = 100
        data["SMH"][0][CUT+10] = replace(data["SMH"][0][CUT+10], high=107, close=106)
        events, rejected, counts, states = lab.evaluate("MU", "SMH", data, detector)
        self.assertEqual(len(calls), 107)
        self.assertEqual(counts["cuts"], sum(states.values()))
        self.assertFalse(rejected)
        e, = events
        self.assertEqual((e["entry"], e["end"]), (str(DAYS[CUT+1]), str(DAYS[CUT+10])))
        self.assertEqual((e["outcome"], e["sessions"]), ("invalidación", 1))
        for bp in (10, 25):
            row = e["costs"][bp]
            multiplier = (10_000-bp)/(10_000+bp)
            self.assertAlmostEqual(row["net"], 100*(111/102*multiplier-1))
            self.assertAlmostEqual(row["vs_spy"], 100*(111/102-102/100)*multiplier)
            self.assertAlmostEqual(row["vs_sector"], 100*(111/102-106/101)*multiplier)
            self.assertAlmostEqual(row["managed"], 100*(99/102*multiplier-1))
            self.assertAlmostEqual(row["drawdown"], 100*(multiplier-1))
        self.assertIn("única fecha", " ".join(lab.markdown(dict(
            counts=counts, as_of="UTC", coverage=1, expected=1, days=len(DAYS), events=events,
            excluded=[], missing={}, summary={10: lab.summary(events, 10)}))))

    def test_strict_bounds_first_attempt_and_ten_days_without_overlap(self):
        data = sample()
        data["MU"][1][CUT+1] = 100
        data["MU"][1][CUT+3] = 102.01
        rules = {0: setup("a"), 1: setup("a"), 2: setup("b"), 3: setup("c"),
                 12: setup("d"), 13: setup("e")}
        events, rejected, counts, _ = lab.evaluate("MU", "SMH", data, sequence(rules))
        self.assertEqual([x["event"] for x in events], ["c", "e"])
        self.assertEqual([x["reason"] for x in rejected], ["below", "repeats", "above", "overlap"])
        self.assertEqual(len(events)+len(rejected), counts["setups"])
        self.assertEqual(events[0]["outcome"], "plazo")
        self.assertEqual(events[0]["sessions"], 10)

    def test_no_incomplete_window(self):
        data = {s: (b[:CUT+10], o[:CUT+10]) for s, (b, o) in sample().items()}
        events, rejected, *_ = lab.evaluate("MU", "SMH", data, sequence({0: setup()}))
        self.assertFalse(events)
        self.assertEqual(rejected[0]["reason"], "incomplete")

    def test_gap_and_ambiguous_barrier_order(self):
        both = Bar(DAYS[CUT], 120, 87, 107, 100, 107)
        for op, outcome, price in ((101, "invalidación", 99), (90, "invalidación", 90),
                                   (111, "objetivo", 110), (110, "objetivo", 110)):
            self.assertEqual(lab.barriers([both], [op], 99, 110), (outcome, price, 1))
        self.assertEqual(lab.barriers([replace(both, low=100)], [101], 99, 110),
                         ("objetivo", 110, 1))

    def test_leave_out_all_symbols_on_same_date(self):
        def event(day, result):
            costs = dict(net=result, vs_spy=result, vs_sector=result-1, managed=2, drawdown=-4)
            return dict(entry=day, costs={10: costs}, outcome="plazo")
        rows = [event("a", 9), event("a", -3), event("b", 1)]
        self.assertIsNone(lab.summary(rows[:2], 10)["leave_date_out"])
        stats = lab.summary(rows, 10)
        self.assertEqual(stats["leave_date_out"], {"vs_spy": [1, 3], "vs_sector": [0, 2]})
        self.assertEqual((stats["losses"], stats["beats_both"], stats["dates"]), (1, 1, 2))
