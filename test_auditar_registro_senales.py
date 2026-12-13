import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from auditar_registro_senales import auditar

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


if __name__ == "__main__":
    unittest.main()
