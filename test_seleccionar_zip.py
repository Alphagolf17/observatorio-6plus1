import copy
import hashlib
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile

from seleccionar_zip import NAME, REPO, WORKFLOW, eligible, verified
from test_validar_zip import sample
from validar_zip import InvalidBundle

NOW = datetime.fromisoformat("2026-12-04T20:30:00Z")


def records():
    run = dict(repository={"full_name": REPO}, path=WORKFLOW, head_branch="main",
               head_sha="a" * 40, status="completed", conclusion="success",
               run_started_at="2026-12-04T11:39:43Z", updated_at="2026-12-04T11:40:26Z",
               id=10, event="schedule")
    artifact = dict(name=NAME, expired=False, created_at="2026-12-04T11:40:22Z",
                    expires_at="2027-01-03T11:40:21Z", size_in_bytes=0,
                    digest="sha256:" + "0" * 64, id=22,
                    workflow_run={"id": 10, "head_branch": "main", "head_sha": run["head_sha"]})
    return run, [artifact]


class SelectorTests(unittest.TestCase):
    def test_completed_success_and_actual_calendar(self):
        run, artifacts = records()
        self.assertEqual(eligible(run, artifacts, NOW), (artifacts[0], "2026-12-03"))

    def test_failed_even_with_identical_production_name(self):
        run, artifacts = records()
        run["conclusion"] = "failure"
        with self.assertRaisesRegex(InvalidBundle, "no terminó correctamente"):
            eligible(run, artifacts * 2, NOW)

    def test_mismatch_and_expiration(self):
        for run_edit, artifact_edit in (
            ({"head_branch": "test"}, {}), ({"status": "in_progress"}, {}),
            ({}, {"expires_at": "2026-12-04T15:00:00Z"}),
            ({}, {"expired": True}), ({}, {"created_at": "2026-12-04T10:00:00Z"}),
            ({}, {"workflow_run": {"id": 9, "head_branch": "main", "head_sha": "a" * 40}}),
            ({}, {"digest": None}), ({}, {"name": NAME + "-no-produccion"}),
        ):
            with self.subTest(run_edit=run_edit, artifact_edit=artifact_edit):
                run, artifacts = records()
                run.update(run_edit)
                artifacts[0].update(artifact_edit)
                with self.assertRaises(InvalidBundle):
                    eligible(run, artifacts, NOW)

    def test_two_matching_artifacts_are_ambiguous(self):
        run, artifacts = records()
        other = copy.deepcopy(artifacts[0])
        other["id"] = 23
        with self.assertRaisesRegex(InvalidBundle, "único"):
            eligible(run, artifacts + [other], NOW)

    def test_checks_digest_and_contents(self):
        run, artifacts = records()
        a = artifacts[0]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "fixture.zip"
            with ZipFile(path, "w") as z:
                for k, v in sample().items():
                    z.writestr(k, v if isinstance(v, str) else json.dumps(v))
            a["size_in_bytes"] = path.stat().st_size
            with self.assertRaisesRegex(InvalidBundle, "SHA-256 no coincide"):
                verified(run, artifacts, NOW, path)
            a["digest"] = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(verified(run, artifacts, NOW, path)["artifact_id"], 22)
            run.update(run_started_at="2026-12-04T21:15:00Z",
                       updated_at="2026-12-04T21:17:00Z")
            a["created_at"] = "2026-12-04T21:16:00Z"
            with self.assertRaisesRegex(InvalidBundle, "sesión esperada"):
                verified(run, artifacts, datetime.fromisoformat("2026-12-04T22:00:00Z"), path)


class ConsecutiveTests(unittest.TestCase):
    def test_scheduled_requires_first_attempt_and_new_signal(self):
        from seleccionar_zip import scheduled
        run, artifacts = records()
        run.update(run_number=12, run_attempt=1)
        record = {"run": run, "artifacts": artifacts}
        files = sample()
        day = files["output/radar_multiactivo.json"]["reference_close_date"]
        stamp = "2026-12-04T11:40:00Z"
        files["output/registro_senales_resumen.json"].update(evaluation_version=2, new_snapshot_created=True,
                                                           results_file="resultados_v2.json", matured_outcomes=0)
        files["registro_senales/resultados_v2.json"] = {}
        files["output/radar_6plus1.json"].update(generated_at_utc=stamp)
        files["registro_senales/senal_" + day + ".json"].update(radar_generated_at_utc=stamp, recorded_at_utc=stamp)
        files["output/radar_multiactivo.json"].update(generated_at_utc=stamp)
        files["historico_multiactivo/clasificacion_" + day + ".json"].update(generated_at_utc=stamp)
        def check():
            with tempfile.TemporaryDirectory() as d:
                path = Path(d) / "bundle.zip"
                with ZipFile(path, "w") as z:
                    for k, v in files.items():
                        z.writestr(k, v if isinstance(v, str) else json.dumps(v))
                artifacts[0].update(size_in_bytes=path.stat().st_size,
                                    digest="sha256:" + hashlib.sha256(path.read_bytes()).hexdigest())
                return scheduled(record, path, NOW)
        for event, attempt in (("schedule", 2), ("push", 1), ("workflow_dispatch", 1)):
            run.update(event=event, run_attempt=attempt)
            with self.assertRaises(InvalidBundle):
                check()
        run.update(event="schedule", run_attempt=1)
        self.assertEqual(check()["session"], day)
        files["output/registro_senales_resumen.json"]["new_snapshot_created"] = False
        with self.assertRaises(InvalidBundle):
            check()

    def test_holiday_and_distinct_consecutive_publications(self):
        from seleccionar_zip import consecutive
        first = dict(session="2026-12-24", run_number=10, run_id=11, artifact_id=12,
                     finished="2026-12-25T09:00:00Z")
        second = dict(session="2026-12-28", run_number=11, run_id=12, artifact_id=13,
                      started="2026-12-29T09:00:00Z")
        self.assertEqual(consecutive(first, second)["status"], "consecutive_verified")
        for change in (dict(session="2026-12-24"), dict(session="2026-12-29"),
                       dict(run_id=11), dict(artifact_id=12), dict(run_number=12)):
            with self.assertRaises(InvalidBundle):
                consecutive(first, {**second, **change})
