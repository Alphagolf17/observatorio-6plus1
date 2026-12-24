from datetime import datetime, timezone
import unittest
from unittest.mock import patch

from agenda_macro import _fed, agenda_macro

START = datetime(2026, 12, 13, tzinfo=timezone.utc)


def doc(*stamps, **metadata):
    return {"fuente": "oficial", "eventos": [
        {"hora_programada_utc": s, "publicacion": "Dato previsto"} for s in stamps
    ], **metadata}


def no_response(*args):
    raise TimeoutError("sin respuesta")


class TestAgendaMacro(unittest.TestCase):
    def test_orders_filters_and_keeps_source_coverage_distinct(self):
        loaders = {
            "bls": lambda a, d: [doc("2026-12-14T12:00:00+00:00", "2026-12-15T00:00:00+00:00")],
            "bce": lambda a, d: [doc("2026-12-13T00:00:00+00:00",
                                     cobertura_hasta_fecha_frankfurt_incluida="2026-12-20")],
            "bea": lambda a, d: [doc()],
        }
        result = agenda_macro(START, 2, loaders=loaders)
        self.assertEqual([e["origen"] for e in result["eventos"]], ["bce", "bls"])
        self.assertEqual(result["estado"], "fuentes_consultadas")
        self.assertEqual(result["fuentes"]["bce"]["documentos"][0]["cobertura_hasta_fecha_frankfurt_incluida"],
                         "2026-12-20")
        self.assertEqual(result["fuentes"]["bea"]["estado"], "consultada")

    def test_one_failure_keeps_others(self):
        result = agenda_macro(START, 2, loaders={
            "bea": no_response,
            "bls": lambda a, d: [doc("2026-12-14T12:00:00+00:00")],
        })
        self.assertEqual(result["estado"], "parcial")
        self.assertEqual(result["fuentes"]["bea"]["estado"], "no_verificada")
        self.assertEqual(len(result["eventos"]), 1)
        self.assertEqual(agenda_macro(START, 2, loaders={"bea": no_response})["estado"], "sin_fuentes")

    def test_invalid_source_clock_discards_only_its_events(self):
        result = agenda_macro(START, 2, loaders={
            "bce": lambda a, d: [doc("2026-12-13T12:00:00+00:00", "2026-12-13T12:00:00")],
            "bls": lambda a, d: [doc()],
        })
        self.assertEqual(result["estado"], "parcial")
        self.assertEqual(result["eventos"], [])

    @patch("agenda_macro.agenda_g17", return_value={"eventos": []})
    @patch("agenda_macro.descargar_g17", return_value="html")
    def test_fed_queries_months_touched_in_new_york(self, download, parse):
        jan = datetime(2027, 1, 1, 1, tzinfo=timezone.utc)
        self.assertEqual([x["mes_calendario_nueva_york"] for x in _fed(jan, 1)],
                         ["2026-12", "2027-01"])
        self.assertEqual(download.call_count, 2)
        self.assertTrue(all(call.kwargs == {"incluir_fomc": True, "incluir_h41": True} for call in parse.call_args_list))


if __name__ == "__main__":
    unittest.main()
