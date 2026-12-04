"""Simula la persistencia contra un remoto temporal; nunca usa GitHub ni claves."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("persistir_publicacion.sh")


class PersistenciaTests(unittest.TestCase):
    def command(self, cwd, *args, ok=True):
        result = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def git(self, *args, cwd=None):
        return self.command(cwd or self.work, "git", *args).stdout.strip()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.remote, self.work, self.snapshot = (
            self.root / k for k in ("remote.git", "checkout", "approved")
        )
        self.work.mkdir()
        self.git("init", "--bare", "--initial-branch=main", str(self.remote))
        self.git("init", "--initial-branch=main")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.com")
        self.git("remote", "add", "origin", str(self.remote))
        for d in ("output", "historico", "historico_multiactivo", "registro_senales"):
            (self.work / d).mkdir()
            (self.work / d / "fixture").write_text("anterior")
        self.git("add", "historico", "historico_multiactivo", "registro_senales")
        self.git("commit", "-m", "Inicio")
        self.git("push", "origin", "main")
        self.baseline = self.remote_head()
        for d in ("output", "historico", "historico_multiactivo", "registro_senales"):
            (self.work / d / "fixture").write_text("validado")
        shutil.copytree(self.work, self.snapshot, ignore=shutil.ignore_patterns(".git"))

    def remote_head(self):
        return self.git("rev-parse", "refs/heads/main", cwd=self.remote)

    def call(self, kind, ok=True):
        return self.command(self.work, "bash", SCRIPT, kind, self.snapshot, ok=ok)

    def test_preflight_has_no_side_effects_and_persist_saves_only_validated_contents(self):
        self.call("comprobar")
        self.assertEqual(self.remote_head(), self.baseline)
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "")
        self.call("persistir")
        self.assertNotEqual(self.remote_head(), self.baseline)
        self.assertEqual(self.git("show", "HEAD:historico/fixture", cwd=self.remote), "validado")
        self.assertNotIn("output", self.git("ls-tree", "--name-only", "HEAD", cwd=self.remote))
        self.call("persistir")  # Idempotente con archivos iguales.
        self.assertEqual(self.remote_head(), self.git("rev-parse", "HEAD"))

    def test_worktree_mutation_after_preflight_does_not_push(self):
        self.call("comprobar")
        (self.work / "historico" / "fixture").write_text("posterior")
        self.assertNotEqual(self.call("persistir", ok=False).returncode, 0)
        self.assertEqual(self.remote_head(), self.baseline)

    def test_missing_snapshot_does_not_push(self):
        shutil.rmtree(self.snapshot)
        self.assertNotEqual(self.call("persistir", ok=False).returncode, 0)
        self.assertEqual(self.remote_head(), self.baseline)

    def test_remote_moved_after_preflight_does_not_push(self):
        self.call("comprobar")
        other = self.root / "other"
        self.git("clone", str(self.remote), str(other))
        self.git("-c", "user.name=Other", "-c", "user.email=other@example.com",
                 "commit", "--allow-empty", "-m", "Otro commit", cwd=other)
        self.git("push", "origin", "main", cwd=other)
        moved = self.remote_head()
        self.assertNotEqual(moved, self.baseline)
        result = self.call("persistir", ok=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("main cambió", result.stderr)
        self.assertEqual(self.remote_head(), moved)

    def test_do_not_push_unrelated_staged_changes(self):
        self.git("add", "output")
        self.assertNotEqual(self.call("persistir", ok=False).returncode, 0)
        self.assertEqual(self.remote_head(), self.baseline)
