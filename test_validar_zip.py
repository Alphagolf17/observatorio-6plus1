import copy
import json
import tempfile
import unittest
import warnings
from datetime import date, datetime
from pathlib import Path
from zipfile import ZipFile

from calendario_radar import independent_close
from universo_radar import ASSETS, WINDOWS
from validar_zip import BASIS, MACRO, MARKETS, InvalidBundle, verify, verify_independent_closes


SESSION = "2026-12-03"
PREV = "2026-12-02"
STAMP = "2026-12-04T00:37:00+00:00"


def sample():
    report = {"complete": True, "collected_at_utc": STAMP, "markets": {}, "macro": {}}
    manifest = {"schema_version": 1, "reference_date": SESSION,
                "reference_timezone": "America/New_York", "series": []}
    report["series_manifest"] = manifest
    assets = [{"symbol": symbol, "close_usd_or_native": 100, "sessions": 65,
               "return_pct": {str(n): 1 for n in WINDOWS},
               "relative_vs_spy_pp": {str(n): 0 for n in WINDOWS}} for symbol in ASSETS]
    rotation_assets = [{"symbol": symbol, **{f"relative_{n}_pp": 0 for n in WINDOWS}}
                       for symbol in ASSETS]
    results = {
        "output/report.json": report,
        "output/radar_6plus1.json": {"technical_common_last_date": SESSION,
                                   "market_data": {s: {"date": SESSION} for s in MARKETS}},
        "output/radar_multiactivo.json": {"reference_close_date": SESSION, "assets": assets,
            "price_basis": BASIS, "benchmark": "SPY", "coverage": {"expected": 20, "valid": 20},
            "generated_at_utc": STAMP, "independent_daily_closes": {
                ticker: independent_close(ticker, {date.fromisoformat(SESSION): 100},
                                          datetime.fromisoformat(STAMP))
                for ticker in ("GLD", "BTC-USD")}},
        "output/analisis_rotacion.json": {"reference_close_date": SESSION, "assets": rotation_assets,
            "previous_close_date": PREV, "comparison_status": "available",
            "rank_comparison": {"status": "available", "common_count": 20, "union_count": 20}},
        "output/diagnostico_mercado.json": {"reference_close_date": SESSION,
            "multi_asset_coverage": {"expected": 20, "valid": 20, "status": "complete"}},
        "output/registro_senales_resumen.json": {"latest_signal_date": SESSION},
        f"registro_senales/senal_{SESSION}.json": {"signal_date": SESSION},
    }
    for row in assets:
        row["date"] = SESSION
    results[f"historico_multiactivo/clasificacion_{SESSION}.json"] = copy.deepcopy(
        results["output/radar_multiactivo.json"])
    results[f"historico_multiactivo/clasificacion_{PREV}.json"] = {
        "reference_close_date": PREV, "benchmark": "SPY", "price_basis": BASIS,
        "coverage": {"expected": 20, "valid": 20},
        "assets": [dict(row, date=PREV) for row in assets],
    }
    for group, ids in (("markets", MARKETS), ("macro", MACRO)):
        for id in ids:
            market = group == "markets"
            obs = SESSION if market else PREV
            source = "Alpha Vantage" if market else "FRED"
            value = {"last_date": obs, "observations": 1}
            value["last_close" if market else "last_value"] = 100 if market else 7
            report[group][id] = value
            manifest["series"].append({
                "id": id, "group": group, "last_observation_date": obs,
                "collected_at_utc": STAMP, "source": source, "observations": 1,
                "observation_age_calendar_days": 0 if market else 1,
                "review_after_calendar_days": 5, "status": "within_review_window"})
            if market:
                csv = "date,open,high,low,close,volume,symbol,source\n"
                csv += f"{obs},99,104,97,100,10,{id},{source}\n"
                results[f"output/market_{id}.csv"] = csv
                results[f"historico/market_{id}.csv"] = csv
            else:
                results[f"output/fred_{id}.csv"] = f"date,value,series,source\n{obs},7,{id},{source}\n"
    return results


class ZipTests(unittest.TestCase):
    def run_bundle(self, transform=lambda p: None, duplicate=False):
        files = sample()
        transform(files)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bundle.zip"
            with ZipFile(p, "w") as z:
                for k, v in files.items():
                    z.writestr(k, v if isinstance(v, str) else json.dumps(v))
                if duplicate:
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        z.writestr("output/report.json", "{}")
            return verify(p, SESSION)

    def test_complete_candidate(self):
        self.assertEqual(self.run_bundle(), {"status": "verified_candidate", "session": SESSION,
                                             "series": 13, "covered_assets": 20})

    def test_v2_validates_same_day_and_rejects_shift_or_missing_file(self):
        def correct(files):
            files["output/registro_senales_resumen.json"].update(
                evaluation_version=2, results_file="resultados_v2.json", matured_outcomes=1)
            stamp = "2026-11-25T18:00:00Z"
            files["registro_senales/senal_2026-11-24.json"] = {
                "signal_date": "2026-11-24", "recorded_at_utc": stamp}
            files["registro_senales/resultados_v2.json"] = {"2026-11-24_5": {
                "signal_date": "2026-11-24", "recorded_at_utc": stamp,
                "evaluation_version": 2, "horizon_sessions": 5,
                "entry_date": "2026-11-25", "evaluation_date": SESSION}}

        self.assertEqual(self.run_bundle(correct)["session"], SESSION)

        def shifted(files):
            correct(files)
            files["registro_senales/resultados_v2.json"]["2026-11-24_5"]["entry_date"] = "2026-11-27"

        with self.assertRaisesRegex(InvalidBundle, "Ventana v2"):
            self.run_bundle(shifted)

        def missing(files):
            correct(files)
            del files["registro_senales/resultados_v2.json"]

        with self.assertRaises(InvalidBundle):
            self.run_bundle(missing)

    def test_rejects_inconsistent_independent_price_for_same_session(self):
        for ticker in ("GLD", "BTC-USD"):
            with self.subTest(ticker=ticker):
                def change(f):
                    f["output/radar_multiactivo.json"]["independent_daily_closes"][ticker]["close_usd"] = 100.01
                with self.assertRaisesRegex(InvalidBundle, "no coincide con el ranking: " + ticker):
                    self.run_bundle(change)

    def test_independent_newer_btc_not_compared_with_prior_equity_session(self):
        def change(f):
            multi = f["output/radar_multiactivo.json"]
            multi["generated_at_utc"] = "2026-12-05T00:37:00+00:00"
            for ticker in ("GLD", "BTC-USD"):
                multi["independent_daily_closes"][ticker] = independent_close(
                    ticker, {date(2026, 12, 4): 110}, datetime.fromisoformat(multi["generated_at_utc"]))
        self.assertEqual(self.run_bundle(change)["covered_assets"], 20)

    def test_rejects_stale_bitcoin_even_with_full_ranking(self):
        def stale(f):
            f["output/radar_multiactivo.json"]["independent_daily_closes"]["BTC-USD"].update(
                status="stale", observed_day=PREV)
        with self.assertRaisesRegex(InvalidBundle, "ausente o atrasado: BTC-USD"):
            self.run_bundle(stale)

    def test_rejects_wrong_timezone_and_early_equity_close(self):
        for ticker, field, value, error in (
            ("BTC-USD", "day_timezone", "America/New_York", "fuente independiente"),
            ("GLD", "scheduled_end_utc", "2026-12-03T18:00:00+00:00", "Hora de cierre"),
        ):
            with self.subTest(ticker=ticker):
                def change(f):
                    f["output/radar_multiactivo.json"]["independent_daily_closes"][ticker][field] = value
                with self.assertRaisesRegex(InvalidBundle, error):
                    self.run_bundle(change)

    def test_independent_dates_follow_midnight_not_equity_close(self):
        prices = {date(2026, 11, 26): 100, date(2026, 11, 27): 101}
        for stamp, expect_btc in (
            ("2026-11-27T23:59:59+00:00", "2026-11-26"),
            ("2026-11-28T00:00:00+00:00", "2026-11-27"),
        ):
            blocks = {ticker: independent_close(ticker, prices, datetime.fromisoformat(stamp))
                      for ticker in ("GLD", "BTC-USD")}
            self.assertEqual(blocks["GLD"]["expected_day"], "2026-11-27")
            self.assertEqual(blocks["GLD"]["scheduled_end_utc"], "2026-11-27T18:00:00+00:00")
            self.assertEqual(blocks["BTC-USD"]["expected_day"], expect_btc)
            verify_independent_closes({"generated_at_utc": stamp,
                                       "independent_daily_closes": blocks}, stamp)

    def test_rejects_full_ranking_before_btc_utc_end_even_with_valid_independent_closes(self):
        def before_midnight(files):
            stamp = "2026-12-03T23:59:59+00:00"
            multi = files["output/radar_multiactivo.json"]
            multi["generated_at_utc"] = stamp
            files["output/report.json"]["collected_at_utc"] = stamp
            for row in files["output/report.json"]["series_manifest"]["series"]:
                row["collected_at_utc"] = stamp
            for ticker in ("GLD", "BTC-USD"):
                multi["independent_daily_closes"][ticker] = independent_close(
                    ticker, {date.fromisoformat(PREV): 99, date.fromisoformat(SESSION): 100},
                    datetime.fromisoformat(stamp))
            self.assertEqual(multi["independent_daily_closes"]["BTC-USD"]["observed_day"], PREV)
            self.assertEqual(multi["independent_daily_closes"]["BTC-USD"]["status"], "expected_day_present")
        with self.assertRaisesRegex(InvalidBundle, "BTC-USD de la fecha del ranking"):
            self.run_bundle(before_midnight)

    def test_accepts_ranking_at_exact_btc_utc_end(self):
        def midnight(files):
            stamp = "2026-12-04T00:00:00+00:00"
            files["output/radar_multiactivo.json"]["generated_at_utc"] = stamp
            files["output/report.json"]["collected_at_utc"] = stamp
            for row in files["output/report.json"]["series_manifest"]["series"]:
                row["collected_at_utc"] = stamp
            files[f"historico_multiactivo/clasificacion_{SESSION}.json"]["generated_at_utc"] = stamp
        self.assertEqual(self.run_bundle(midnight)["covered_assets"], 20)

    def test_rejects_twenty_unique_but_wrong_symbols(self):
        def substitute(files):
            for name in ("output/radar_multiactivo.json",
                         f"historico_multiactivo/clasificacion_{SESSION}.json"):
                rows = files[name]["assets"]
                next(row for row in rows if row["symbol"] == "BTC-USD")["symbol"] = "DUMMY"
        with self.assertRaisesRegex(InvalidBundle, "distintos del universo"):
            self.run_bundle(substitute)

    def test_rejects_one_asset_from_another_day(self):
        def age(files):
            files["output/radar_multiactivo.json"]["assets"][0]["date"] = PREV
        with self.assertRaisesRegex(InvalidBundle, "histórica incoherente"):
            self.run_bundle(age)

    def test_rejects_nonpositive_close_with_correct_ticker_and_date(self):
        def change(files):
            files["output/radar_multiactivo.json"]["assets"][0]["close_usd_or_native"] = 0
        with self.assertRaisesRegex(InvalidBundle, "Precio multiactivo inválido"):
            self.run_bundle(change)

    def test_rotation_must_use_the_canonical_values(self):
        def change(files):
            files["output/analisis_rotacion.json"]["assets"][0]["relative_20_pp"] = 9
        with self.assertRaisesRegex(InvalidBundle, "Rotación contradice la fotografía"):
            self.run_bundle(change)

    def test_rerun_current_values_may_differ_when_rotation_uses_original(self):
        def change(files):
            multi = files["output/radar_multiactivo.json"]
            multi["generated_at_utc"] = "2026-12-04T00:38:00+00:00"
            next(row for row in multi["assets"] if row["symbol"] == "QQQ")["relative_vs_spy_pp"]["20"] = 1
        self.run_bundle(change)

    def test_complete_report_cannot_hide_partial_current_snapshot(self):
        def partial(files):
            current = files[f"historico_multiactivo/clasificacion_{SESSION}.json"]
            current["assets"].pop()
            current["coverage"]["valid"] = 19
        with self.assertRaisesRegex(InvalidBundle, "sesión parcial"):
            self.run_bundle(partial)

    def test_historical_complete_snapshot_may_precede_current_run(self):
        def earlier(files):
            current = files[f"historico_multiactivo/clasificacion_{SESSION}.json"]
            current["generated_at_utc"] = "2026-12-04T00:05:00+00:00"
        self.run_bundle(earlier)

    def test_rotation_cannot_use_partial_previous_snapshot(self):
        def partial(files):
            prior = files[f"historico_multiactivo/clasificacion_{PREV}.json"]
            prior["assets"].pop()
            prior["coverage"]["valid"] = 19
        with self.assertRaisesRegex(InvalidBundle, "Referencia histórica de rotación parcial"):
            self.run_bundle(partial)

    def test_previous_snapshot_disagrees_with_declared_union(self):
        def changed(files):
            prior = files[f"historico_multiactivo/clasificacion_{PREV}.json"]
            prior["assets"][0]["symbol"] = "OTHER"
        with self.assertRaisesRegex(InvalidBundle, "Universo histórico de rotación"):
            self.run_bundle(changed)

    def test_rotation_reference_must_be_in_archive(self):
        with self.assertRaisesRegex(InvalidBundle, "Falta la fotografía histórica"):
            self.run_bundle(lambda files: files.pop(f"historico_multiactivo/clasificacion_{PREV}.json"))

    def test_smh_stale_even_if_report_says_complete(self):
        def stale(f):
            r = f["output/report.json"]
            r["markets"]["SMH"]["last_date"] = PREV
            for row in r["series_manifest"]["series"]:
                if row["id"] == "SMH":
                    row.update(last_observation_date=PREV, observation_age_calendar_days=1)
        with self.assertRaisesRegex(InvalidBundle, "sesión esperada: SMH"):
            self.run_bundle(stale)

    def test_no_multi_after_spy_failure(self):
        with self.assertRaisesRegex(InvalidBundle, "Miembros ausentes: .*radar_multiactivo"):
            self.run_bundle(lambda f: f.pop("output/radar_multiactivo.json"))

    def test_stale_multiactive(self):
        with self.assertRaisesRegex(InvalidBundle, "Fecha incorrecta de multiactivo"):
            self.run_bundle(lambda f: f["output/radar_multiactivo.json"].update(reference_close_date=PREV))

    def test_noncomparable_rotation(self):
        with self.assertRaisesRegex(InvalidBundle, "Rotación no comparable"):
            self.run_bundle(lambda f: f["output/analisis_rotacion.json"]["rank_comparison"].update(common_count=14))

    def test_wrong_basis(self):
        with self.assertRaisesRegex(InvalidBundle, "Base de precios"):
            self.run_bundle(lambda f: f["output/radar_multiactivo.json"].update(price_basis="unadjusted"))

    def test_legacy_is_not_new_production(self):
        with self.assertRaisesRegex(InvalidBundle, "series_manifest"):
            self.run_bundle(lambda f: f["output/report.json"].pop("series_manifest"))

    def test_bad_csv(self):
        for old, new, marker in [(",100,", ",nan,", "no finito"), (",104,", ",98,", "OHLCV inválido")]:
            with self.subTest(marker=marker), self.assertRaisesRegex(InvalidBundle, marker):
                self.run_bundle(lambda f: f.update({"output/market_SPY.csv":
                    f["output/market_SPY.csv"].replace(old, new)}))

    def test_bad_history(self):
        with self.assertRaisesRegex(InvalidBundle, "Histórico no concuerda"):
            self.run_bundle(lambda f: f.update({"historico/market_SPY.csv":
                f["historico/market_SPY.csv"].replace(SESSION, PREV)}))

    def test_duplicate_members_and_series(self):
        with self.assertRaisesRegex(InvalidBundle, "Rutas ZIP duplicadas"):
            self.run_bundle(duplicate=True)
        with self.assertRaisesRegex(InvalidBundle, "series faltantes o duplicadas"):
            self.run_bundle(lambda f: f["output/report.json"]["series_manifest"]["series"].append(
                f["output/report.json"]["series_manifest"]["series"][0]))

    def test_review_age_for_macro_is_not_always_invalid(self):
        def old_macro(f):
            r = f["output/report.json"]
            target = "2026-11-25"
            r["macro"]["WALCL"]["last_date"] = target
            for row in r["series_manifest"]["series"]:
                if row["id"] == "WALCL":
                    row.update(last_observation_date=target, observation_age_calendar_days=8,
                               status="review_age")
            f["output/fred_WALCL.csv"] = f"date,value,series,source\n{target},7,WALCL,FRED\n"
        self.assertEqual(self.run_bundle(old_macro)["status"], "verified_candidate")

    def test_path_escape_without_extraction(self):
        with self.assertRaisesRegex(InvalidBundle, "Ruta ZIP no segura"):
            self.run_bundle(lambda f: f.update({"../part.json": "{}"}))

    def test_corrupt_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "broken.zip"
            p.write_bytes(b"not a zip")
            with self.assertRaises(InvalidBundle):
                verify(p, SESSION)
