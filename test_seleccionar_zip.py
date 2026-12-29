import copy
import hashlib
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile

from seleccionar_zip import (NAME, REPO, REPORT, SYMBOLS, WORKFLOW, check_signal, eligible,
                             report_evidence, verified)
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


def add_signal(files, day):
    radar = files["output/radar_6plus1.json"]
    signal = files[f"registro_senales/senal_{day}.json"]
    summary = files["output/registro_senales_resumen.json"]
    radar["signals"] = [dict(signal=f"prueba_{i}", risk=i == 0) for i in range(6)]
    radar["risk_assessment"] = dict(traffic_light="verde", expected_signals=6, available_signals=6,
                                    active_signals=1, risk_score_0_100=17)
    signal.update(evaluation_version=2, schema_version=2, signals=copy.deepcopy(radar["signals"]),
                  risk_assessment=radar["risk_assessment"].copy(),
                  market_data={s: radar["market_data"][s].copy() for s in SYMBOLS})
    summary.update(traffic_light="verde", risk_score=17)
    return radar, signal, summary


class EvidenceTests(unittest.TestCase):
    def test_inconsistent_signal_or_market_data(self):
        for field in ("duplicate", "mismatch", "coverage", "missing", "score", "market", "version"):
            with self.subTest(field=field):
                radar, signal, summary = add_signal(sample(), "2026-12-03")
                if field == "duplicate":
                    for obj in (radar, signal):
                        obj["signals"][2] = obj["signals"][1]
                elif field == "mismatch":
                    signal["signals"][5]["risk"] = True
                elif field == "coverage":
                    signal["risk_assessment"]["available_signals"] = 5
                elif field == "missing":
                    signal.pop("signals")
                elif field == "score":
                    summary["risk_score"] = 0
                elif field == "market":
                    signal["market_data"]["SPY"]["date"] = "2026-12-02"
                else:
                    signal["evaluation_version"] = 1
                with self.assertRaises(InvalidBundle):
                    check_signal(radar, signal, summary)

    def test_optional_report_is_independent_of_core_validation(self):
        day = "2026-12-03"
        signals = check_signal(*add_signal(sample(), day))
        heading = f"# Observatorio 6+1 · Cierre de Nueva York del {day}"
        summary = "Semáforo **verde** · 1/6 señales adversas · 20/20 referencias."
        good = "\n".join([heading, "", summary, "## Fortaleza frente a SPY",
                         "## Riesgo y liquidez observados", "## Seguimiento de señales",
                         "## Opciones del S&P 500 · contexto del cierre"])
        for data, status in ((None, "missing"), (b"\xff", "unreadable"), (" \n", "empty"),
                             (good.replace(day, "2026-12-02"), "wrong_header"),
                             (good.replace("verde", "rojo"), "inconsistent_summary"),
                             (good + "\n" + summary, "inconsistent_summary"),
                             (heading + "\n" + summary, "missing_core_headings"), (good, "header_matches")):
            with self.subTest(status=status), tempfile.TemporaryFile() as f:
                with ZipFile(f, "w") as z:
                    if data is not None:
                        z.writestr(REPORT, data)
                with ZipFile(f) as z:
                    result = report_evidence(z, day, signals, 20)
                self.assertEqual(result["status"], status)
                if status == "header_matches":
                    self.assertTrue(result["supplement_headings"]["opciones"])
                    self.assertFalse(result["supplement_headings"]["preapertura"])


class ConsecutiveTests(unittest.TestCase):
    def test_scheduled_requires_first_attempt_and_new_signal(self):
        from seleccionar_zip import scheduled
        run, artifacts = records()
        run.update(run_number=12, run_attempt=1)
        record = {"run": run, "artifacts": artifacts}
        files = sample()
        day = files["output/radar_multiactivo.json"]["reference_close_date"]
        add_signal(files, day)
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
        checked = check()
        self.assertEqual(checked["session"], day)
        self.assertEqual(checked["signals"]["count"], 6)
        self.assertEqual(checked["report"]["status"], "missing")
        self.assertEqual(checked["status"], "scheduled_verified")
        self.assertLessEqual(checked["minutes_to_upload"], checked["minutes_after_close"])
        files[REPORT] = "   "
        empty = check()
        self.assertTrue(empty["has_report"])
        self.assertFalse(empty["report_header_ok"])
        self.assertEqual(empty["report"]["status"], "empty")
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
