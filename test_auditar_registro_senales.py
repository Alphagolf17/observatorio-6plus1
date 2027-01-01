import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from auditar_registro_senales import auditar, _cobertura_sesiones

DAY = "2026-10-27"
STAMP = "2026-10-28T18:17:53+00:00"
KEY = f"{DAY}_5"


def archive(path, **changes):
    path.mkdir(exist_ok=True)
    (path / f"senal_{DAY}.json").write_text(json.dumps({
        "signal_date": DAY, "recorded_at_utc": STAMP, "type": "observacion_no_operativa",
    }))
    row = {
        "signal_date": DAY, "recorded_at_utc": STAMP, "entry_date": "2026-10-29",
        "evaluation_date": "2026-11-05", "horizon_sessions": 5,
    }
    (path / "resultados.json").write_text(json.dumps({KEY: row | changes}))


class TestAudit(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.old = Path(tmp.name) / "old"
        self.new = Path(tmp.name) / "new"
        archive(self.old)
        archive(self.new)

    def test_existing_rows_preserved_and_additions_allowed(self):
        new = self.new / "senal_2026-11-09.json"
        new.write_text(json.dumps({
            "signal_date": "2026-11-09", "recorded_at_utc": "2026-11-09T22:00:00Z",
        }))
        result = auditar(self.new, anterior=self.old)
        self.assertTrue(result["ok"])
        self.assertEqual((result["fotografias"], result["resultados"]), (2, 1))
        self.assertEqual((result["fotografias_anteriores"], result["resultados_anteriores"]), (1, 1))

    def test_rejects_mismatched_timestamp_and_date_order(self):
        archive(self.new, recorded_at_utc="2026-10-28T19:00:00Z")
        self.assertIn("sello distinto", str(auditar(self.new)["errores"]))
        archive(self.new, entry_date="2026-10-28")
        self.assertIn("incoherentes", str(auditar(self.new)["errores"]))

    def test_rejects_orphan_and_duplicate_keys(self):
        (self.new / f"senal_{DAY}.json").unlink()
        self.assertIn("sin fotografía", str(auditar(self.new)["errores"]))
        (self.new / "resultados.json").write_text('{"same": {}, "same": {}}')
        self.assertIn("clave JSON duplicada", str(auditar(self.new)["errores"]))

    def test_compares_bytes_of_original_and_preserves_old_outcome(self):
        archive(self.new, evaluation_date="2026-11-06")
        photo = self.new / f"senal_{DAY}.json"
        photo.write_text(photo.read_text() + "\n")
        self.assertTrue(auditar(self.new)["ok"])
        result = auditar(self.new, anterior=self.old)
        self.assertFalse(result["ok"])
        self.assertEqual(len(result["errores"]), 2)
        self.assertIn("fotografía anterior modificada", str(result["errores"]))
        self.assertIn("resultado anterior modificado", str(result["errores"]))


    def test_cobertura_no_duplica_ventanas_y_agrupa_extremos_inclusivos(self):
        outcome_path = self.new / "resultados.json"
        outcomes = json.loads(outcome_path.read_text())
        for day, recorded, color, entry, end in (
            ("2026-10-28", "2026-10-28", "rojo", "2026-10-29", "2026-11-05"),
            ("2026-11-02", "2026-11-02", "verde", "2026-11-05", "2026-11-12"),
            ("2026-11-10", "2026-11-10", "amarillo", "2026-11-13", "2026-11-20"),
            ("2026-11-16", "2026-11-16", "rojo", None, None),
        ):
            stamp = recorded + "T18:17:53+00:00"
            (self.new / f"senal_{day}.json").write_text(json.dumps({
                "signal_date": day, "recorded_at_utc": stamp,
                "risk_assessment": {"traffic_light": color},
            }))
            if entry is not None:
                outcomes[f"{day}_5"] = {
                    "signal_date": day, "recorded_at_utc": stamp, "horizon_sessions": 5,
                    "entry_date": entry, "evaluation_date": end,
                }
        outcome_path.write_text(json.dumps(outcomes))
        report = auditar(self.new, horizonte=5)["cobertura_semaforo"]
        self.assertEqual(report["ventanas_distintas"], 3)
        self.assertEqual(report["resultados_en_ventana_repetida_adicionales"], 1)
        self.assertEqual(report["grupos_de_ventanas_solapadas"], 2)
        self.assertEqual(report["por_color"]["rojo"], {
            "fotografias": 2, "con_resultado": 1, "sin_resultado": 1,
        })
        self.assertEqual(report["por_color"]["no_clasificado"]["con_resultado"], 1)
        other = auditar(self.new, horizonte=10)["cobertura_semaforo"]
        self.assertEqual(other["ventanas_distintas"], 0)

    def test_cobertura_no_informa_si_el_vinculo_es_invalido(self):
        archive(self.new, recorded_at_utc="2026-10-28T19:00:00Z")
        self.assertIsNone(auditar(self.new, horizonte=5)["cobertura_semaforo"])
        with self.assertRaisesRegex(ValueError, "Horizonte"):
            auditar(self.new, horizonte=7)


class TestSessionCoverage(unittest.TestCase):
    def test_holidays_early_closes_and_missing(self):
        dates = {"2026-11-25","2026-11-26","2026-11-27","2026-12-24","2026-12-25"}
        result = _cobertura_sesiones(dict.fromkeys(dates))
        self.assertEqual(result["sesiones_esperadas"],21)
        self.assertEqual(result["sesiones_con_foto"],3)
        self.assertEqual(result["fotos_fuera_calendario"],["2026-11-26","2026-12-25"])
        self.assertEqual(result["sesiones_ausentes_count"],18)
        self.assertEqual(result["fotos_fuera_calendario_count"],2)
        self.assertEqual(len(result["sesiones_ausentes"]),18)
        self.assertIn("2026-11-30",result["sesiones_ausentes"])
        self.assertNotIn("2026-11-27",result["sesiones_ausentes"])
        self.assertNotIn("2026-12-24",result["sesiones_ausentes"])

    def test_unverified_year_abstains_without_partial_counts(self):
        result = _cobertura_sesiones({"2025-12-31":None,"2026-01-02":None})
        self.assertEqual(result,{"estado":"calendario_no_verificado",
                                 "anios_sin_calendario":[2025]})

    def test_audit_invalid_does_not_report_sessions(self):
        with TemporaryDirectory() as where:
            path = Path(where)
            archive(path, recorded_at_utc="2026-10-28T19:00:00Z")
            self.assertIsNone(auditar(path,sesiones=True)["cobertura_sesiones"])
            archive(path)
            self.assertNotIn("cobertura_sesiones",auditar(path))
            result = auditar(path,sesiones=True)["cobertura_sesiones"]
            self.assertEqual((result["sesiones_esperadas"],result["sesiones_con_foto"]),(1,1))


if __name__ == "__main__":
    unittest.main()
