import copy
import tempfile
import unittest
from pathlib import Path

from fotografia_radar import save_session_snapshot
from test_validar_zip import sample, SESSION


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.target = self.root / f"clasificacion_{SESSION}.json"
        self.full = sample()["output/radar_multiactivo.json"]
        self.partial = copy.deepcopy(self.full)
        self.partial["assets"].pop()
        self.partial["coverage"]["valid"] = 19
        self.partial["generated_at_utc"] = "2026-12-04T00:15:00+00:00"

    def test_first_complete_replaces_partial_and_keeps_original_bytes(self):
        save_session_snapshot(self.root, self.partial, 20)
        original = self.target.read_bytes()
        self.assertIn("completada", save_session_snapshot(self.root, self.full, 20))
        partials = list(self.root.glob("parciales/*.json"))
        self.assertEqual(len(partials), 1)
        self.assertEqual(partials[0].read_bytes(), original)
        self.assertNotEqual(self.target.read_bytes(), original)
        self.assertEqual(list(self.root.glob("clasificacion_????-??-??.json")), [self.target])
        complete_bytes = self.target.read_bytes()
        self.assertEqual(save_session_snapshot(self.root, self.partial, 20), "conservada")
        self.assertEqual(save_session_snapshot(self.root, self.full, 20), "conservada")
        self.assertEqual(self.target.read_bytes(), complete_bytes)

    def test_not_older_or_different_universe(self):
        save_session_snapshot(self.root, self.partial, 20)
        original = self.target.read_bytes()
        earlier = copy.deepcopy(self.full)
        earlier["generated_at_utc"] = "2026-12-04T00:05:00+00:00"
        with self.assertRaisesRegex(ValueError, "no es posterior"):
            save_session_snapshot(self.root, earlier, 20)
        self.full["assets"][0]["symbol"] = "OTHER"
        with self.assertRaisesRegex(ValueError, "universo"):
            save_session_snapshot(self.root, self.full, 20)
        self.assertEqual(self.target.read_bytes(), original)
        self.assertFalse((self.root / "parciales").exists())
