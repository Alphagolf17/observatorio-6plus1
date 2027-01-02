import copy
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from anomalias_relativas import evaluate, WINDOW, SYMBOLS
from calendario_radar import session_end
from test_validar_zip import sample
from universo_radar import ASSETS


class ExtremeTests(TestCase):
    def setUp(self):
        day = date(2026,12,31)
        sessions = []
        while len(sessions) < WINDOW+3:
            if session_end("SPY",day) is not None:
                sessions.append(day)
            day -= timedelta(days=1)
        self.files = {}
        for i, d in enumerate(reversed(sessions)):
            photo = copy.deepcopy(sample()["output/radar_multiactivo.json"])
            photo["reference_close_date"] = d.isoformat()
            photo["generated_at_utc"] = (session_end("SPY",d)+timedelta(days=1)).isoformat()
            for row in photo["assets"]:
                row["date"] = d.isoformat()
                if row["symbol"] == "QQQ":
                    row["relative_vs_spy_pp"]["5"] = i
                elif row["symbol"] == "IWM":
                    row["relative_vs_spy_pp"]["5"] = -i
            self.files[Path("x")/f"clasificacion_{d}.json"] = photo
        self.latest = max(self.files)
        self.current = self.files[self.latest]
        older = sorted(self.files)[:-1]
        partial = self.files[older[-1]]
        partial["assets"].pop()
        partial["coverage"]["valid"] -= 1
        self.files[older[-2]]["generated_at_utc"] = self.current["generated_at_utc"]
        self.partial = older[-1]
        self.late = older[-2]

    def run_eval(self):
        with patch.object(Path,"glob",return_value=list(self.files)), \
             patch.object(Path,"read_text",lambda p,*a,**kw:json.dumps(self.files[p])):
            return evaluate(Path("x"),self.current)

    def test_strict_extremes_and_excludes_partial_late_and_btc(self):
        r=self.run_eval()
        self.assertEqual(r["eligible_count"],20)
        self.assertEqual(r["excluded_count"],2)
        self.assertEqual(len(r["reference_dates"]),20)
        by={x["symbol"]:x for x in r["rows"]}
        self.assertEqual(set(by),set(SYMBOLS))
        self.assertNotIn("SPY",by)
        self.assertNotIn("BTC-USD",by)
        self.assertEqual((by["QQQ"]["low"],by["QQQ"]["high"],by["QQQ"]["status"]),(0,19,"supera_maximo"))
        self.assertEqual(by["IWM"]["status"],"cae_bajo_minimo")
        self.assertTrue(all(by[s]["status"]=="dentro_rango" for s in ("SMH","ASML")))

    def test_no_fill_if_19_comparable(self):
        del self.files[min(self.files)]
        r=self.run_eval()
        self.assertEqual(r["eligible_count"],19)
        self.assertIsNone(r["rows"])

    def test_capture_invalid_and_future_file_ignored(self):
        future=Path("x/clasificacion_2027-01-04.json")
        self.files[future]={}
        self.assertEqual(self.run_eval()["eligible_count"],20)
        self.files[self.late]["generated_at_utc"]="2026-12-30T12:00:00"
        with self.assertRaises(ValueError):
            self.run_eval()

    def test_identity_current_and_incompatible_prior(self):
        self.current = copy.deepcopy(self.current)
        self.current["assets"][0]["relative_vs_spy_pp"]["5"]=999
        with self.assertRaises(ValueError):
            self.run_eval()
        self.current=self.files[self.latest]
        self.files[min(self.files)]["price_basis"]="otra"
        with self.assertRaises(ValueError):
            self.run_eval()
