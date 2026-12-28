"""Las comprobaciones de publicación nunca consultan la red."""
from datetime import date, datetime, timezone
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

import informe_diario
from test_validar_zip import sample, SESSION as SYNTHETIC_DAY
from amplitud_etf import required_sessions
import riesgo_ciber as r

SESSION = date(2026, 12, 16)
NOW = datetime(2026, 12, 17, 15, tzinfo=timezone.utc)


def frame():
    dates = pd.DatetimeIndex(required_sessions(SESSION, 61, NOW))
    return pd.DataFrame({("Close", symbol): [100.] * 60 + [price] for symbol, price in
                         {"QQQ": 85, "HACK": 90, "SPY": 95, "KRE": 94, "CIBR": 96,
                          "CVLT": 97, "RBRK": 92, "^MOVE": 101}.items()}, index=dates)


def filings():
    return {"cik": "0000019617", "filings": {"recent": {
        "form": ["8-K", "8-K", "8-K", "8-K/A", "8-K", "8-K", "10-Q"],
        "filingDate": ["2026-12-17", "2026-12-16", "2026-12-10", "2026-12-09",
                       "2026-12-05", "2026-12-02", "2026-11-30"],
        "items": ["1.05", "1.05", "1.03, 1.05", "1.05", "11.05", "1.05", ""],
    }}}


class CyberTests(unittest.TestCase):
    def test_archived_differences_do_not_equate_outperformance_with_a_gain(self):
        rows = {s: {"return_pct": {"5": p, "20": True, "60": float("inf")}}
                for s, p in {"CIBR": -3, "QQQ": -5, "GLD": -1, "BTC-USD": 2}.items()}
        text = "\n".join(r.archived_lines(rows))
        self.assertIn("CIBR menos QQQ | +2,00 | — | —", text)
        self.assertIn("GLD menos BTC-USD | -3,00", text)

    def test_aligned_returns_coverage_and_no_forward_filling(self):
        data = frame()
        data.loc[data.index[-10], ("Close", "KRE")] = 0
        data.loc[data.index[-3], ("Close", "RBRK")] = float("nan")
        text = "\n".join(r.market_lines(data, SESSION, NOW))
        self.assertIn("HACK menos QQQ | +5,00 | +5,00 | +5,00", text)
        self.assertIn("KRE menos SPY | -1,00 | — | —", text)
        self.assertIn("KBE menos SPY | — | — | —", text)
        self.assertIn("CVLT | -3,00 | +1,00", text)
        self.assertIn("Superan a CIBR · 1/1", text)
        missing = "\n".join(r.market_lines(data.iloc[:-1], SESSION, NOW))
        self.assertIn("0/12", missing)
        self.assertNotIn("Superan a CIBR", missing)
        self.assertIn("MOVE · sin ventana", missing)

    def test_rejects_future_close_and_ambiguous_prices(self):
        for data, day in ((frame(), date(2026, 12, 17)), (pd.concat([frame(), frame()], axis=1), SESSION)):
            with self.assertRaises(ValueError):
                r.market_lines(data, day, NOW)

    def test_declared_events_are_unique_per_issuer_and_period(self):
        data = filings()
        self.assertEqual(r.disclosures(data, 19617, NOW.date()), [True, False])
        data["filings"]["recent"]["items"][4] = "1.05"
        self.assertEqual(r.disclosures(data, 19617, NOW.date()), [True, True])
        with self.assertRaises(ValueError):
            r.disclosures(data, 831001, NOW.date())
        data["filings"]["recent"]["form"].pop()
        with self.assertRaises(ValueError):
            r.disclosures(data, 19617, NOW.date())

    @patch("riesgo_ciber.time.sleep")
    @patch("riesgo_ciber.get_json", side_effect=TimeoutError)
    def test_absence_of_reports_is_not_zero_incidents(self, network, delay):
        text = "\n".join(r.incidents(SESSION, NOW))
        self.assertIn("cobertura 0/8", text)
        self.assertNotIn(" al 2026", text)
        self.assertIn("sin verificar", "\n".join(r.services(SESSION, NOW)))

    def test_service_identity_and_impact(self):
        payload = {"page": {"name": "Cloudflare Status"}, "incidents": [
            {"id": "a", "impact": "minor", "status": "identified"},
            {"id": "b", "impact": "critical", "status": "investigating"}]}
        self.assertIn("2 abiertas, 1 de impacto", r.service_state("Cloudflare", payload))
        with self.assertRaises(ValueError):
            r.service_state("Wise", payload)
        payload["incidents"][1]["id"] = "a"
        with self.assertRaises(ValueError):
            r.service_state("Cloudflare", payload)

    def test_latest_common_date_and_stale_rate(self):
        def payload(kind, pairs):
            return {"refRates": [{"type": kind, "effectiveDate": f"2026-12-{day}", "percentRate": value}
                                 for day, value in pairs]}
        a = payload("SOFR", [(16, 5), (15, 4.1)])
        b = payload("EFFR", [(15, 4.05)])
        with patch("riesgo_ciber.get_json", side_effect=[a, b]):
            result = r.funding(SESSION, NOW)[0]
            self.assertIn("2026-12-15", result)
            self.assertIn("+5 puntos básicos", result)
        with patch("riesgo_ciber.get_json", side_effect=[a, b]), self.assertRaises(ValueError):
            r.funding(SESSION, NOW.replace(day=21))
        for bad in (14, True):
            with self.assertRaises(ValueError):
                r.rates(payload("EFFR", [(19 if bad == 14 else 15, bad)]), "EFFR", NOW.date())

    def test_eps_can_cross_zero(self):
        data = pd.DataFrame({"current": [.1], "30daysAgo": [-.1]}, index=["+1y"])
        self.assertIn("+0.200", r.earnings_line("CVLT", data))
        data.iloc[0, 0] = float("nan")
        with self.assertRaises(ValueError):
            r.earnings_line("CVLT", data)

    def test_full_daily_command_places_live_data_only_in_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = sample()["output/radar_multiactivo.json"]
            signal = {"market_data": {"SPY": {"date": SYNTHETIC_DAY}}, "signals": [],
                      "risk_assessment": {"available_signals": 6, "traffic_light": "verde"}}
            source = {"radar_multiactivo": data, "radar_6plus1": signal, "registro_senales_resumen": {}}
            for key, value in source.items():
                (root / f"{key}.json").write_text(json.dumps(value), encoding="utf-8")
            with patch.multiple(informe_diario, OUT=root, HISTORY=root, SIGNALS=root), \
                 patch("actividad_oficial.context", return_value=["Subastas de prueba"]), \
                 patch("opciones.context", return_value=["Opciones de prueba"]) as derivatives, \
                 patch("preapertura.context", return_value=["Pulso de prueba"]), \
                 patch("informe_diario.context", return_value=["Balance BCE"]), \
                 patch("riesgo_ciber.context", return_value=["Panel de prueba"]) as live, \
                 patch("sys.argv", ["informe_diario.py", "--diario", "--consultas"]):
                informe_diario.main()
                live.assert_called_once_with(SYNTHETIC_DAY)
                derivatives.assert_called_once_with(SYNTHETIC_DAY)
                text = (root / "informe_diario.md").read_text(encoding="utf-8")
                for fragment in ("verde", "Pulso de prueba", "CIBR menos QQQ", "Balance BCE", "Panel de prueba", "Opciones de prueba", "Subastas de prueba"):
                    self.assertIn(fragment, text)
                for key, value in source.items():
                    self.assertEqual((root / f"{key}.json").read_text(encoding="utf-8"), json.dumps(value))

    def test_incident_never_runs_the_optional_panel(self):
        with patch("sys.argv", ["informe_diario.py", "--incidencia", "--consultas"]), \
             patch("informe_diario.incident", return_value=["Publicación incompleta"]), \
             patch("riesgo_ciber.context") as live, patch("sys.stdout", new_callable=io.StringIO):
            informe_diario.main()
            live.assert_not_called()

    def test_group_failures_are_independent(self):
        def loader(group, session, stamp):
            if group == "Mercado":
                raise TimeoutError("detalle interno")
            return ["Disponible " + group]
        text = "\n".join(r.context(SESSION.isoformat(), loader))
        self.assertIn("Sin verificar.", text)
        self.assertIn("Disponible Beneficios", text)
        self.assertNotIn("detalle interno", text)

    def test_large_sec_filing_index_and_explicit_size_ceiling(self):
        url = "https://data.sec.gov/submissions/CIK0000019617.json"
        # Los espacios permiten probar el límite sin generar datos de emisores.
        large = b'{"ok":1}' + b' ' * 4_100_000
        with patch.object(r, "urlopen", return_value=io.BytesIO(large)):
            self.assertEqual(r.get_json(url), {"ok": 1})
        for address, size in [(url,12_000_001), ("https://status.wise.com/",4_000_001)]:
            extra = b'{}' + b' ' * (size - 2)
            with patch.object(r, "urlopen", return_value=io.BytesIO(extra)):
                with self.assertRaisesRegex(ValueError, "límite"):
                    r.get_json(address)

    @patch("riesgo_ciber.time.sleep")
    @patch("riesgo_ciber.get_json")
    def test_expired_sec_budget_makes_no_more_requests(self, network, delay):
        with patch.object(r, "ISSUERS", {"JPM": 19617}), \
             patch.object(r.time, "monotonic", side_effect=[100, 114]):
            text = "\n".join(r.incidents(SESSION, NOW))
            network.assert_not_called()
            self.assertIn("cobertura 0/1",text)
