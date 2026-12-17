import subprocess
import tempfile
import unittest
from pathlib import Path

from preparar_publicacion import expected_session
from seleccionar_zip import REPO, WORKFLOW
from validar_zip import InvalidBundle, utc
from verificar_estabilidad import reviewed_code, summarize


def run(rid, cutoff, event="schedule", state="success", valid=True):
    r = dict(id=rid, run_started_at=cutoff, event=event,
             conclusion=state, status="completed" if state != "pending" else "in_progress",
             path=WORKFLOW, head_branch="main", repository={"full_name": REPO})
    v = dict(run_id=rid, event=event, status="verified_candidate", artifact_id=950+rid, sha256="d"*64,
             session=expected_session(utc(cutoff))) if valid else {}
    return {"run": r, "verification": v}


class StabilityTests(unittest.TestCase):
    def setUp(self):
        self.base = run(1, "2026-12-04T11:39:43Z")
        self.friday = run(2, "2026-12-05T00:05:00Z")
        self.monday = run(3, "2026-12-08T01:00:00Z")

    def test_calendar_crosses_midnight_and_weekend(self):
        r=summarize([self.monday,self.base,self.friday],1)
        self.assertTrue(r["stable"])
        self.assertEqual(r["confirmations"],[2,3])
        self.assertEqual(r["last_session_in_streak"],"2026-12-07")

    def test_manual_and_duplicate_not_counted(self):
        self.friday["run"]["event"]="workflow_dispatch"
        dup=run(4,"2026-12-04T12:15:00Z")
        r=summarize([self.base,dup,self.friday,self.monday],1)
        self.assertFalse(r["stable"])
        self.assertEqual(r["audit"][1]["state"],"duplicate_session")
        self.assertEqual(r["audit"][-1]["state"],"gap_new_anchor")

    def test_failed_even_with_valid_zip_resets_baseline(self):
        self.friday["run"]["conclusion"]="failure"
        r=summarize([self.base,self.friday,self.monday],1)
        self.assertFalse(r["stable"])
        self.assertEqual(r["anchor_run_id"],3)
        self.assertEqual(r["confirmations"],[])

    def test_metadata_success_without_verified_zip_not_counted(self):
        self.monday["verification"]={}
        r=summarize([self.base,self.friday,self.monday],1)
        self.assertEqual(r["confirmations"],[])
        self.assertFalse(r["stable"])

    def test_pending_does_not_count_or_advance(self):
        pending=run(4,"2026-12-05T01:50:00Z",state="pending")
        r=summarize([self.base,self.friday,pending,self.monday],1)
        self.assertEqual(r["confirmations"],[2])
        self.assertEqual(r["audit"][-1]["state"],"pending")

    def test_unknown_or_duplicated_baseline_not_eligible(self):
        with self.assertRaises(InvalidBundle):
            summarize([self.base],7)
        with self.assertRaises(InvalidBundle):
            summarize([self.base,self.base],1)

    def test_reviewed_streak_rejects_mixed_version_and_stops(self):
        for row, sha in ((self.base, "base"), (self.friday, "data"), (self.monday, "new_code")):
            row["run"]["head_sha"] = sha
        r = summarize([self.base, self.friday, self.monday], 1,
                      lambda sha: sha in ("base", "data"))
        self.assertFalse(r["stable"])
        self.assertIsNone(r["anchor_run_id"])
        self.assertEqual(r["audit"][-1]["state"], "version_not_verified")
        with self.assertRaisesRegex(InvalidBundle, "versión del run inicial"):
            summarize([self.base], 1, lambda _: False)

    def test_git_evidence_distinguishes_data_descendant_from_changed_code(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)

            def git(*args):
                return subprocess.check_output(
                    ("git", "-C", d, "-c", "user.name=Test", "-c",
                     "user.email=fixture@example.com", *args), text=True).strip()

            def change(name, content):
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content)
                git("add", name)
                git("commit", "-qm", "Fixture")
                return git("rev-parse", "HEAD")

            git("init", "-q")
            before = change("colector.py", "print(0)")
            reviewed = change("colector.py", "print(1)")
            data = change("historico/market_SPY.csv", "fecha,precio")
            v2 = change("registro_senales/resultados_v2.json", "{}")
            self.assertTrue(reviewed_code(root, reviewed, v2))
            code = change("historico/colector.py", "print(2)")
            self.assertTrue(reviewed_code(root, reviewed, reviewed))
            self.assertTrue(reviewed_code(root, reviewed, data))
            self.assertFalse(reviewed_code(root, reviewed, code))
            self.assertFalse(reviewed_code(root, reviewed, before))
            self.assertFalse(reviewed_code(root, reviewed, "f" * 40))
