"""Registro de investigación local separado de las señales de producción."""
from copy import deepcopy
from datetime import datetime, date, timezone
from pathlib import Path
import sqlite3
import tempfile
import unittest

import estados_empresas as e
import radar_empresas as r
from test_radar_empresas import chart, NOW, DAY


def data():
    report = r.run(DAY,NOW,"ia",chart)
    report["completed_utc"] = NOW.isoformat()
    return report


def advance(snapshot):
    stamp = datetime(2026,12,28,21,30,tzinfo=timezone.utc)
    out = dict(deepcopy(snapshot),reference="2026-12-28",
               session_end=r.session_end("SPY",stamp.date()).isoformat(),
               requested_utc=stamp.isoformat(), completed_utc=stamp.isoformat())
    return out,stamp


class StateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def test_baseline_same_day_repeated_and_revision(self):
        snap = data()
        first = e.record(snap,self.folder,lambda:NOW)
        self.assertEqual((first["initial"],first["changes"]),(10,[]))
        self.assertEqual(first["next_open"],"2026-12-29T14:30:00+00:00")
        snap["rows"]["MU"]["state"]="invalidada"
        again = e.record(snap,self.folder,lambda:NOW)
        self.assertEqual((again["repeated"],again["revisions"],again["changes"]),(10,["MU"],[]))
        with sqlite3.connect(self.folder/e.FILE) as db:
            n, = db.execute("SELECT COUNT(*) FROM observation").fetchone()
            status, = db.execute("SELECT state FROM observation WHERE symbol='MU'").fetchone()
        self.assertEqual(n,10)
        self.assertNotEqual(status,"invalidada")

    def test_missing_coverage_initializes_on_first_observation(self):
        snap = data()
        absent = deepcopy(snap)
        absent["rows"]["MU"]=dict(state="descartada",reason="sin sesión")
        a=e.record(absent,self.folder,lambda:NOW)
        self.assertEqual((a["initial"],a["missing"]),(9,1))
        b=e.record(snap,self.folder,lambda:NOW)
        self.assertEqual((b["initial"],b["repeated"],b["changes"]),(1,9,[]))

    def test_change_in_new_session_once(self):
        snap = data()
        e.record(snap,self.folder,lambda:NOW)
        nextday,stamp = advance(snap)
        nextday["rows"]["MSFT"]["state"]="invalidada"
        result = e.record(nextday,self.folder,lambda:stamp)
        self.assertEqual(result["unchanged"],9)
        self.assertEqual(result["changes"],[dict(symbol="MSFT",since="2026-12-24",
                                                 **{"from":"vigilancia","to":"invalidada"})])
        self.assertFalse(e.record(nextday,self.folder,lambda:stamp)["changes"])
        with self.assertRaises(ValueError):
            e.record(snap,self.folder,lambda:NOW)

    def test_prevent_backfill_and_rollback(self):
        snap = data()
        with self.assertRaises(ValueError):
            e.record(snap,self.folder,lambda:NOW.replace(hour=22))
        with self.assertRaises(ValueError):
            e.record(dict(snap,latest=False),self.folder,lambda:NOW)
        with self.assertRaises(ValueError):
            e.record(snap,Path(__file__).parent,lambda:NOW)
        bad = deepcopy(snap)
        bad["rows"]["ORCL"]["state"] = "entrada"
        with self.assertRaises(ValueError):
            e.record(bad,self.folder,lambda:NOW)
        self.assertEqual(e.record(snap,self.folder,lambda:NOW)["initial"],10)

    def test_open_must_be_later_and_respect_holidays(self):
        self.assertEqual(e.next_open(datetime(2026,12,24,14,30,tzinfo=timezone.utc)),
                         "2026-12-28T14:30:00+00:00")
        self.assertIsNone(e.next_open(datetime(2028,12,31,tzinfo=timezone.utc)))

    def test_new_detector_does_not_invent_transitions_in_an_existing_log(self):
        snap = data()
        e.record(snap, self.folder, lambda: NOW)
        with sqlite3.connect(self.folder/e.FILE) as db:
            db.execute("UPDATE observation SET observation_json='{}' WHERE symbol='MU'")
        repeated = e.record(snap, self.folder, lambda: NOW)
        self.assertEqual(repeated["new_version"], ["MU"])
        self.assertEqual(repeated["repeated"], 10)
        self.assertFalse(repeated["revisions"])
        latest, stamp = advance(snap)
        latest["rows"]["MU"]["state"] = "invalidada"
        result = e.record(latest, self.folder, lambda: stamp)
        self.assertEqual(result["new_version"], ["MU"])
        self.assertEqual(result["changes"], [])
        self.assertIn("Nueva versión", " ".join(e.markdown(result)))
        with sqlite3.connect(self.folder/e.FILE) as db:
            rows = db.execute("SELECT changed, observation_json FROM observation "
                              "WHERE symbol='MU' ORDER BY session_day").fetchall()
        self.assertEqual(rows[0], (0, "{}"))
        self.assertEqual(rows[1][0], 0)
        self.assertIn(r.PATTERN_VERSION, rows[1][1])
