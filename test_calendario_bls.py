from datetime import datetime, timezone
from unittest import TestCase

from calendario_bls import agenda, eventos_ics


def ics(*eventos):
    return "\n".join(("BEGIN:VCALENDAR", "PRODID:-//Department of Labor//Bureau of Labor Statistics//EN", *eventos, "END:VCALENDAR"))


def evento(uid, local, tz="US-Eastern"):
    return f"BEGIN:VEVENT\nUID:{uid}\nDTSTART;TZID={tz}:{local}\nSUMMARY:Release\n test\nEND:VEVENT"


class CalendarioBLS(TestCase):
    def test_horas_de_invierno_y_semanas_dst_desfasadas(self):
        for dia, esperado_utc, esperado_madrid in (
            ("20261215", "13:30", "14:30"),
            ("20260310", "12:30", "13:30"),
        ):
            with self.subTest(dia=dia):
                ts = datetime.strptime(dia, "%Y%m%d").replace(tzinfo=timezone.utc)
                resultado = agenda(ics(evento("1", dia + "T083000")), ts, 1)
                fila, = resultado["eventos"]
                self.assertEqual(fila["hora_programada_utc"][11:16], esperado_utc)
                self.assertEqual(fila["hora_programada_madrid"][11:16], esperado_madrid)
                self.assertEqual(fila["publicacion"], "Releasetest")

    def test_ventana_y_orden(self):
        desde = datetime(2026, 12, 14, 13, 30, tzinfo=timezone.utc)
        resultado = agenda(ics(evento("3", "20261216T083000"), evento("2", "20261215T083000"),
                                evento("1", "20261214T083000")), desde, 2)
        self.assertEqual([x["uid"] for x in resultado["eventos"]], ["1", "2"])
        self.assertIn("programadas", resultado["estado"])

    def test_no_inventa_evento_ante_feed_malformado(self):
        uno = evento("1", "20261215T083000")
        for texto in (ics(uno, uno), ics(evento("2", "20261215T083000", "UTC")),
                      ics(uno).replace("END:VEVENT", "RRULE:FREQ=DAILY\nEND:VEVENT"),
                      ics(evento("3", "20260308T023000")), "<html>error</html>"):
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                eventos_ics(texto)
