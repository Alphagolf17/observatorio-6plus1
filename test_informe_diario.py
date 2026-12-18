"""Pruebas del informe sin consultas a proveedores ni acceso a credenciales."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from contexto_oficial import context
import informe_diario as report
from test_validar_zip import sample, SESSION


class DailyTests(unittest.TestCase):
    def setUp(self):
        self.multi = sample()["output/radar_multiactivo.json"]
        for row in self.multi["assets"]:
            if row["symbol"] == "SMH":
                row["relative_vs_spy_pp"].update({"5": 1.5, "20": -6})
        self.signal = {
            "signal_date": SESSION, "signals": [{"signal": "a", "risk": True, "detail": "Riesgo nuevo"}],
            "risk_assessment": {"available_signals": 6, "traffic_light": "amarillo"},
        }

    def test_comparison_partial_supplements_and_different_date(self):
        old = {**self.signal, "signal_date": "2026-12-01",
               "signals": [{"signal": "b", "risk": True, "detail": "Riesgo anterior"}]}
        self.multi["supplemental_etf_breadth"] = {
            "reference_close_date": SESSION, "quote_currency": "USD", "pairs": {"SOXX/SPY": {"windows": {
                "5": {"status": "available", "difference_pp": -0.5, "end_date": SESSION},
                "20": {"status": "available", "difference_pp": 99, "end_date": "2026-12-01"}}}}}
        text = "\n".join(report.report(self.multi, self.signal, old))
        self.assertIn("Se activa la alerta «Riesgo nuevo»", text)
        self.assertIn("Deja de activarse la alerta «Riesgo anterior»", text)
        self.assertIn("| SOXX | -0,50 | — | — |", text)
        self.assertIn("| INDA | — | — | — |", text)
        self.assertIn("SMH supera a SPY a 5", text)
        with self.assertRaises(ValueError):
            report.report(self.multi, old)
        self.multi["assets"].pop()
        with self.assertRaises(ValueError):
            report.report(self.multi, self.signal)

    def test_supplements_reject_foreign_currency_and_invalid_values(self):
        def point(value):
            return {"status": "available", "difference_pp": value, "end_date": SESSION}

        block = {"reference_close_date": SESSION, "quote_currency": "EUR", "pairs": {
            "RSP/SPY": {"windows": {"5": point(-0.2)}},
            "SOXX/SPY": {"windows": {"5": point(float("inf")), "20": point(True),
                                     "60": point("3.0")}},
        }}
        self.multi["supplemental_etf_breadth"] = block
        self.assertEqual(report.pair(self.multi, "supplemental_etf_breadth", "RSP"), {})
        block.pop("quote_currency")
        self.assertEqual(report.pair(self.multi, "supplemental_etf_breadth", "RSP"), {})
        block["quote_currency"] = "USD"
        text = "\n".join(report.report(self.multi, self.signal))
        self.assertIn("| RSP | -0,20 | — | — |", text)
        self.assertIn("| SOXX | — | — | — |", text)

    def test_changed_clock_failed_source_and_independent_balances(self):
        def loader(name):
            ts = "2026-12-17T10:00:00Z"
            if name == "Tesoro de EE. UU.":
                return {"observations": [{"statement_date": "2026-12-15", "balance": 10}],
                        "retrieved_at": ts}
            if name == "Eurosistema":
                return {"latest": {"iso_week": "2026-W50"}, "weekly_change": -25, "retrieved_at": ts}
            if name == "Banco Popular de China":
                return {"periodo": "2026-11", "variacion_mes_anterior": "10", "capturado_utc": ts}
            if name == "Agenda":
                return {"fuentes": {"bce": {"estado": "consultada"}}, "desde_utc": ts, "eventos": [{
                    "hora_programada_utc": "2026-12-17T13:15:00Z", "origen": "bce",
                    "publicacion": "Decisión | <a> @usuario"}]}
            raise TimeoutError("detalle interno")

        text = "\n".join(context(loader))
        for fragment in ("sin comparación", "disminuye", "aumenta", "Banco de Japón | — | sin verificar",
                         "17/12/2026 14:15", "1/5"):
            self.assertIn(fragment, text)
        for fragment in ("detalle interno", "<a>", "@usuario"):
            self.assertNotIn(fragment, text)

    def test_daily_output_and_incident_are_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = {**self.signal, "market_data": {"SPY": {"date": SESSION}}}
            for name, value in {
                "radar_6plus1": data, "radar_multiactivo": self.multi,
                "registro_senales_resumen": {"evaluation_version": 2, "latest_signal_date": SESSION,
                    "pending": 2, "missing_price_windows": [], "by_horizon": {"5": 8, "10": 3, "20": 1}},
                "estado_descargas": {"reference_close_date": SESSION, "missing": ["BTC-USD"],
                                     "independent_closes": {}, "retries": {"BTC-USD": 2}},
            }.items():
                (root / (name + ".json")).write_text(json.dumps(value))
            with patch.multiple(report, OUT=root, HISTORY=root, SIGNALS=root), \
                 patch("sys.argv", ["informe_diario.py", "--diario"]):
                report.main()
                result = (root / "informe_diario.md").read_text()
                self.assertIn("8, 3 y 1", result)
                status = "\n".join(report.incident())
                self.assertIn("BTC-USD", status)
                self.assertNotIn("amarillo", status)
                self.assertNotIn("Riesgo nuevo", status)

    def test_summary_never_precedes_persistence(self):
        workflow = (Path(__file__).parent / ".github/workflows/observatorio.yml").read_text()
        self.assertLess(workflow.index("python informe_diario.py --diario"),
                        workflow.index("python preparar_publicacion.py"))
        self.assertLess(workflow.index("persistir_publicacion.sh persistir"), workflow.index("GITHUB_STEP_SUMMARY"))
        self.assertIn("failure()", workflow)
