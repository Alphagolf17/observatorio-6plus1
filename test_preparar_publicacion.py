import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from preparar_publicacion import expected_session
from test_validar_zip import PREV, SESSION, STAMP, sample
from validar_zip import InvalidBundle

ENTRY = Path(__file__).with_name("preparar_publicacion.py")


class PublicacionTests(unittest.TestCase):
    def execute(self, transform=lambda files: None, accepted=False, alias=False):
        files = sample()
        files["historico_multiactivo/fixture.json"] = {}
        transform(files)
        encoded = {k: v if isinstance(v, str) else json.dumps(v) for k, v in files.items()}
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            source, dest = folder / "checkout", folder / "publishable"
            for name, value in encoded.items():
                target = source / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(value, encoding="utf-8")
            if alias:
                (source / "output" / "enlace.csv").symlink_to(source / "output" / "market_SPY.csv")
            before = {p.relative_to(source): p.read_bytes() for p in source.rglob("*") if p.is_file()}
            run = subprocess.run(
                [sys.executable, ENTRY, "--origen", source, "--destino", dest, "--corte", STAMP],
                capture_output=True, text=True, check=False,
            )
            after = {p.relative_to(source): p.read_bytes() for p in source.rglob("*") if p.is_file()}
            self.assertEqual(before, after)
            self.assertEqual(run.returncode, 0 if accepted else 2, run.stderr)
            if accepted:
                self.assertEqual(json.loads(run.stdout)["session"], SESSION)
                self.assertEqual(
                    {p.relative_to(dest): p.read_bytes() for p in dest.rglob("*") if p.is_file()},
                    before,
                )
                (source / "output" / "report.json").write_text("modificado")
                self.assertEqual((dest / "output" / "report.json").read_bytes(),
                                 before[Path("output/report.json")])
            else:
                self.assertFalse(dest.exists())
                self.assertEqual(set(folder.iterdir()), {source})
            return run.stderr

    def test_complete_replay_is_the_only_publishable_snapshot(self):
        self.execute(accepted=True)

    def test_stale_smh_no_persist_or_upload(self):
        def stale(files):
            files["output/report.json"]["markets"]["SMH"]["last_date"] = PREV
        self.assertIn("sesión esperada: SMH", self.execute(stale))

    def test_raw_only_spy_failure_no_persist_or_upload(self):
        def missing(files):
            for name in ("radar_multiactivo", "analisis_rotacion", "diagnostico_mercado"):
                files.pop(f"output/{name}.json")
        self.assertIn("Miembros ausentes", self.execute(missing))

    def test_links_cannot_be_staged(self):
        self.assertIn("Enlace no permitido", self.execute(alias=True))

    def test_ny_holiday_partial_session_and_utc_rollover(self):
        for cutoff, session in (
            ("2026-12-03T20:59:59Z", "2026-12-02"),
            ("2026-12-03T21:00:00Z", "2026-12-03"),
            ("2026-12-04T00:37:00Z", "2026-12-03"),
            ("2026-11-26T23:37:00Z", "2026-11-25"),
            ("2026-11-27T17:59:59Z", "2026-11-25"),
            ("2026-11-27T18:00:00Z", "2026-11-27"),
        ):
            with self.subTest(cutoff=cutoff):
                self.assertEqual(expected_session(datetime.fromisoformat(cutoff)), session)

    def test_naive_cutoff_and_calendar_outside_coverage_fail_closed(self):
        for cutoff in ("2026-12-03T22:00:00", "2029-01-01T22:00:00Z"):
            with self.subTest(cutoff=cutoff), self.assertRaises(InvalidBundle):
                expected_session(datetime.fromisoformat(cutoff))
