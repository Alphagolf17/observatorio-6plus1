from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from recuperar_cierre import check_recovery
from validar_zip import InvalidBundle


class RecuperacionTrasReparacion(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.event = {"ref": "refs/heads/main", "after": "abc",
                      "head_commit": {"id": "abc", "message": "[recuperar-radar 2026-12-24] Reparación"}}
        self.cutoff = datetime.fromisoformat("2026-12-26T14:52:17+00:00")
        for folder, name in (("historico_multiactivo", "clasificacion"), ("registro_senales", "senal")):
            (self.root / folder).mkdir()
            (self.root / folder / f"{name}_2026-12-16.json").touch()

    def test_solo_recupera_ultimo_cierre_real_en_navidad(self):
        self.assertEqual(check_recovery(self.root, self.event, self.cutoff), "2026-12-24")
        for message in ("Integrar arreglo", "Texto [recuperar-radar 2026-12-24]",
                        "[recuperar-radar 2026-12-23]", "[recuperar-radar 2026-12-25]"):
            self.event["head_commit"]["message"] = message
            with self.subTest(message=message), self.assertRaises(InvalidBundle):
                check_recovery(self.root, self.event, self.cutoff)

    def test_impide_duplicados_y_retrocesos(self):
        for path in ("historico_multiactivo/clasificacion_2026-12-24.json",
                     "registro_senales/senal_2026-12-24.json", "registro_senales/senal_2026-12-28.json"):
            (self.root / path).touch()
            with self.subTest(path=path), self.assertRaises(InvalidBundle):
                check_recovery(self.root, self.event, self.cutoff)
            (self.root / path).unlink()

    def test_impide_btc_abierto_rama_ajena_o_commit_distinto(self):
        with self.assertRaisesRegex(InvalidBundle, "BTC"):
            check_recovery(self.root, self.event, datetime.fromisoformat("2026-12-24T19:00:00+00:00"))
        for change in ({"ref": "refs/heads/prueba"}, {"after": "def"}):
            with self.assertRaises(InvalidBundle):
                check_recovery(self.root, {**self.event, **change}, self.cutoff)
