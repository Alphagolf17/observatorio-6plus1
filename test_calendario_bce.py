from datetime import datetime, timezone
import unittest

from calendario_bce import agenda_bce, EVENTOS, TITLE

DECISION, RUEDA = EVENTOS
CAPTURA = datetime(2026, 12, 13, tzinfo=timezone.utc)


def fila(fecha, texto, hora=None):
    time = f"<strong>Time:</strong> {hora}<br>" if hora else ""
    return f"<dt>{fecha}</dt><dd><strong>Event:</strong> {texto}<br>{time}</dd>"


def agenda(filas, desde="Friday, 11 December 2026", hasta="Sunday, 20 December 2026"):
    return (f'<div><h1>{TITLE}</h1></div><div class="definition-list"><div class="header">'
            f'<div class="title">{desde} - {hasta}</div></div><dl>{filas}</dl></div>')


class TestCalendarioBCE(unittest.TestCase):
    def test_decision_y_rueda_sin_otros_eventos(self):
        day = "Thursday, 17 December 2026"
        rows = (fila(day, "Other speech", "10:00 CET") + fila(day, RUEDA, "14:45 CET")
                + fila(day, DECISION, "14:15 CET"))
        result = agenda_bce(agenda(rows), CAPTURA)
        self.assertEqual([x["tipo"] for x in result["eventos"]], ["decision", "rueda_de_prensa"])
        self.assertEqual(result["eventos"][0]["hora_programada_utc"], "2026-12-17T13:15:00+00:00")
        self.assertEqual(result["eventos"][1]["hora_programada_madrid"], "2026-12-17T14:45:00+01:00")

    def test_horario_de_verano_exige_zona_compatible(self):
        day = "Thursday, 10 September 2026"
        rows = fila(day, DECISION, "14:15 CEST") + fila(day, RUEDA, "14:45 CEST")
        html = agenda(rows, "Monday, 7 September 2026", "Sunday, 13 September 2026")
        capture = datetime(2026, 9, 8, tzinfo=timezone.utc)
        self.assertEqual(agenda_bce(html, capture)["eventos"][0]["hora_programada_utc"],
                         "2026-09-10T12:15:00+00:00")
        with self.assertRaisesRegex(ValueError, "Fráncfort"):
            agenda_bce(html.replace("CEST", "CET"), capture)

    def test_rechaza_pareja_incompleta_hora_ambigua_y_duplicado(self):
        day = "Thursday, 17 December 2026"
        d, p = fila(day, DECISION, "14:15 CET"), fila(day, RUEDA, "14:45 CET")
        marker = fila(day, "ECB: monetary policy meeting (Day 2), followed by press conference")
        for rows in (d, d + p + p, d + p.replace("14:45 CET", "14:45"), marker):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                agenda_bce(agenda(rows), CAPTURA)

    def test_semana_sin_decision_y_cobertura_expiradas(self):
        html = agenda(fila("Tuesday, 15 December 2026", "Other speech"))
        self.assertEqual(agenda_bce(html, CAPTURA)["eventos"], [])
        with self.assertRaisesRegex(ValueError, "desactualizada"):
            agenda_bce(html, datetime(2026, 12, 21, tzinfo=timezone.utc))


if __name__ == "__main__":
    unittest.main()
