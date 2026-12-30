"""Recorrido aislado de publicación con scripts reales y subida local simulada.

Modela las condiciones success() y el nombre de artefacto de main; no ejecuta
GitHub Actions de producción ni presume atomicidad con el servicio de artefactos.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZIP_DEFLATED, ZipFile

from seleccionar_zip import verified
from test_seleccionar_zip import NOW, records
from test_validar_zip import PREV, SESSION, STAMP, sample
from validar_zip import InvalidBundle, verify


ROOT = Path(__file__).resolve().parent
TRACKED = ("historico", "historico_multiactivo", "registro_senales")
ARTIFACT_DIRS = ("output", *TRACKED)


class PublicationIntegrationTests(unittest.TestCase):
    def command(self, *args, cwd=None, status=0):
        result = subprocess.run(args, cwd=cwd or self.work, capture_output=True, text=True)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result

    def git(self, *args, cwd=None):
        return self.command("git", *args, cwd=cwd).stdout.strip()

    def write_fixture(self, prior=False, partial=False):
        files = sample()
        if partial:
            multi = files["output/radar_multiactivo.json"]
            multi["assets"].pop()
            multi["coverage"]["valid"] = 19
        for name, value in files.items():
            body = value if isinstance(value, str) else json.dumps(value)
            if prior:
                # Dos sesiones distintas; reutilizamos la misma muestra contractual.
                for old, new in (("2026-12-02", "2026-12-01"),
                                 ("2026-12-03", "2026-12-02"),
                                 ("2026-12-04", "2026-12-03")):
                    name, body = name.replace(old, new), body.replace(old, new)
            target = self.work / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body.encode())

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.remote, self.work, self.store = (self.root / p for p in ("remote.git", "checkout", "artifacts"))
        self.work.mkdir()
        self.store.mkdir()
        self.git("init", "--bare", "--initial-branch=main", str(self.remote))
        self.git("init", "--initial-branch=main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.com")
        self.git("remote", "add", "origin", str(self.remote))
        self.git("commit", "--allow-empty", "-m", "Inicial")
        self.git("push", "origin", "main")
        self.successful_artifacts = []
        self.trace = []
        self.write_fixture(prior=True)
        self.previous = self.publish("2026-12-03T00:37:00+00:00", PREV)
        self.baseline = self.remote_head()
        self.baseline_bytes = self.previous.read_bytes()
        self.baseline_histories = self.remote_files()
        self.trace.clear()

    def remote_head(self):
        return self.git("rev-parse", "refs/heads/main", cwd=self.remote)

    def remote_files(self):
        files = self.git("ls-tree", "-r", "--name-only", "refs/heads/main", cwd=self.remote)
        return {p: self.command("git", "show", f"refs/heads/main:{p}",
                                cwd=self.remote).stdout for p in files.splitlines()}

    def publish(self, cutoff, day, *, partial=False, fail_upload=False, after_upload=None):
        stage = self.root / ("stage-" + day)
        self.trace.append("preparar")
        result = self.command(sys.executable, ROOT / "preparar_publicacion.py",
                              "--origen", self.work, "--corte", cutoff, "--destino", stage,
                              status=2 if partial else 0)
        if partial:
            self.assertIn("Cobertura multiactivo", result.stderr)
            self.assertFalse(stage.exists())
            return None

        self.trace.append("comprobar")
        self.command("bash", ROOT / "persistir_publicacion.sh", "comprobar", stage)
        self.trace.append("upload")
        candidate = self.store / (day + ".zip")
        provisional = self.store / (day + ".part")
        if fail_upload:
            # Una transferencia interrumpida no produce un artefacto elegible.
            provisional.write_bytes(b"PK transferencia interrumpida")
            return None
        with ZipFile(provisional, "w", ZIP_DEFLATED) as z:
            for d in ARTIFACT_DIRS:
                for p in sorted((stage / d).rglob("*")):
                    if p.is_file():
                        z.write(p, p.relative_to(stage).as_posix())
        provisional.replace(candidate)
        self.assertEqual(verify(candidate, day)["session"], day)
        with ZipFile(candidate) as z:
            self.assertEqual(set(z.namelist()), {
                p.relative_to(stage).as_posix() for p in stage.rglob("*") if p.is_file()
            })
            for path in z.namelist():
                self.assertEqual(z.read(path), (stage / path).read_bytes())
        self.trace.append("persistir")
        if after_upload is not None:
            after_upload()
            result = self.command("bash", ROOT / "persistir_publicacion.sh", "persistir", stage, status=2)
            self.assertIn("main cambió desde el inicio", result.stderr)
            return candidate
        self.command("bash", ROOT / "persistir_publicacion.sh", "persistir", stage)
        # Simula el consumidor: solo un job exitoso hace elegible el ZIP.
        self.successful_artifacts.append(candidate)
        return candidate

    def assert_previous_intact(self):
        self.assertEqual(self.remote_head(), self.baseline)
        self.assertEqual(self.remote_files(), self.baseline_histories)
        self.assertEqual(self.successful_artifacts, [self.previous])
        self.assertEqual(self.previous.read_bytes(), self.baseline_bytes)
        self.assertEqual(verify(self.previous, PREV)["session"], PREV)

    def test_valid_zip_published_before_remote_histories_and_signals(self):
        self.write_fixture()
        candidate = self.publish(STAMP, SESSION)
        self.assertEqual(self.trace, ["preparar", "comprobar", "upload", "persistir"])
        self.assertEqual(self.successful_artifacts, [self.previous, candidate])
        self.assertNotEqual(self.remote_head(), self.baseline)
        self.assertEqual(self.previous.read_bytes(), self.baseline_bytes)
        remote = self.remote_files()
        with ZipFile(candidate) as z:
            self.assertEqual(set(remote), {p for p in z.namelist() if p.startswith(TRACKED)})
            for path, body in remote.items():
                self.assertEqual(body, z.read(path).decode())
        self.assertIn(f"registro_senales/senal_{SESSION}.json", remote)
        self.assertIn(f"registro_senales/senal_{PREV}.json", remote)

    def test_partial_zip_never_uploaded_or_persisted(self):
        self.write_fixture(partial=True)
        self.assertIsNone(self.publish(STAMP, SESSION, partial=True))
        self.assertEqual(self.trace, ["preparar"])
        self.assertEqual(set(self.store.iterdir()), {self.previous})
        self.assert_previous_intact()

    def test_interrupted_upload_does_not_persist_or_replace_last_good(self):
        self.write_fixture()
        self.assertIsNone(self.publish(STAMP, SESSION, fail_upload=True))
        self.assertEqual(self.trace, ["preparar", "comprobar", "upload"])
        self.assertFalse((self.store / (SESSION + ".zip")).exists())
        self.assert_previous_intact()

    def test_uploaded_zip_not_eligible_if_main_moves_before_persist(self):
        other = self.root / "other"
        self.git("clone", str(self.remote), str(other))
        self.git("config", "user.name", "Fixture paralelo", cwd=other)
        self.git("config", "user.email", "fixture-paralelo@example.com", cwd=other)
        (other / "independent.txt").write_text("cambio concurrente")
        self.git("add", "independent.txt", cwd=other)
        self.git("commit", "-m", "Cambio independiente", cwd=other)

        self.write_fixture()
        candidate = self.publish(STAMP, SESSION, after_upload=lambda: self.git("push", "origin", "main", cwd=other))
        self.assertEqual(self.trace, ["preparar", "comprobar", "upload", "persistir"])
        self.assertEqual(self.remote_head(), self.git("rev-parse", "HEAD", cwd=other))
        self.assertEqual(self.remote_files(), {**self.baseline_histories, "independent.txt": "cambio concurrente"})
        self.assertEqual(self.successful_artifacts, [self.previous])
        self.assertEqual(self.previous.read_bytes(), self.baseline_bytes)
        self.assertEqual(verify(self.previous, PREV)["session"], PREV)

        # Mismo ZIP íntegro y metadatos de artefacto: solo cambia la conclusión.
        run, artifacts = records()
        artifacts[0].update(size_in_bytes=candidate.stat().st_size,
                            digest="sha256:" + hashlib.sha256(candidate.read_bytes()).hexdigest())
        self.assertEqual(verified(run, artifacts, NOW, candidate)["session"], SESSION)
        run["conclusion"] = "failure"
        with self.assertRaisesRegex(InvalidBundle, "no terminó correctamente"):
            verified(run, artifacts, NOW, candidate)

    def test_workflow_requires_success_and_preflight_before_upload_and_persist(self):
        workflow = (ROOT / ".github/workflows/observatorio.yml").read_text()
        prepare = workflow.index("python preparar_publicacion.py")
        preflight = workflow.index("bash persistir_publicacion.sh comprobar", prepare)
        upload = workflow.index("uses: actions/upload-artifact@v4", preflight)
        persist = workflow.index("bash persistir_publicacion.sh persistir", upload)
        guards = ("if: ${{ success() && github.ref == 'refs/heads/main' && steps.parte.outputs.tipo == 'completo' }}",
                  "if: ${{ success() && steps.parte.outputs.tipo == 'completo' }}")
        self.assertIn(guards[0], workflow[prepare:preflight])
        self.assertIn(guards[1], workflow[preflight:upload])
        self.assertIn(guards[0], workflow[upload:persist])
        for directory in ARTIFACT_DIRS:
            self.assertIn(f"/observatorio_publicable/{directory}/", workflow[upload:persist])
