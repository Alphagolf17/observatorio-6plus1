import json
from pathlib import Path
import unittest
from estudio_eventos import medir

SOURCE = "https://example.test/fixture"


def price(time, value, **change):
    return dict(dict(hora=time, valor=value, serie="SYN", plaza="SYN", moneda="USD",
                     tipo="cierre_diario", fuente=SOURCE), **change)


class Eventos(unittest.TestCase):
    def setUp(self):
        self.event = dict(hora="2025-04-09T13:18:00-04:00", clase="anuncio_medida", fuente=SOURCE)
        self.a = price("2025-04-08T16:00:00-04:00", 100)
        self.b = price("2025-04-09T16:00:00-04:00", 110)
        self.c = price("2025-04-10T16:00:00-04:00", 99)

    def test_reaccion_y_reversion(self):
        d = medir(self.event, self.a, self.b, self.c)
        self.assertEqual((d["reaccion_pct"], d["cambio_posterior_pct"], d["acumulado_pct"]), (10., -10., -1.))
        self.assertEqual(d["interpretacion"], "coincidencia_temporal_no_causalidad")

    def test_contrasta_tramo_previo(self):
        d = medir(self.event, self.a, self.b, anterior_ancla=price("2025-04-07T16:00:00-04:00", 125))
        self.assertEqual(d["tramo_previo_pct"], -20.)

    def test_rechaza_horas_o_precios_no_comparables(self):
        for bad in (dict(self.b, moneda="EUR"), dict(self.b, tipo="intradia"),
                    dict(self.b, hora="2025-04-09T10:00:00-04:00"),
                    dict(self.b, hora="2025-04-09T16:00:00")):
            with self.assertRaises(ValueError):
                medir(self.event, self.a, bad)

    def test_no_disfraza_cierre_de_reaccion_inmediata(self):
        with self.assertRaises(ValueError):
            medir(self.event, dict(self.a, tipo="intradia"), dict(self.b, tipo="intradia"))

    def test_ejemplos_historicos_primer_cierre_y_persistencia(self):
        for file, event_date, next_session, expected in (
            ("ejemplo_acuerdo_reino_unido_20250508.json",
             "2025-05-08", "2025-05-08", (0.580, -0.071, 0.508)),
            ("ejemplo_arancel_acero_20250530.json",
             "2025-05-30", "2025-06-02", (0.410, 0.580, 0.993)),
        ):
            with self.subTest(file=file):
                data = json.loads(Path(__file__).with_name(file).read_text(encoding="utf-8"))
                self.assertEqual(data["evento"]["hora"][:10], event_date)
                self.assertEqual(data["despues"]["hora"][:10], next_session)
                out = medir(data["evento"], data["antes"], data["despues"], data["control_siguiente"])
                keys = ("reaccion_pct", "cambio_posterior_pct", "acumulado_pct")
                self.assertEqual(tuple(out[k] for k in keys), expected)


if __name__ == "__main__":
    unittest.main()
