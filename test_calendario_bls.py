from datetime import datetime, timezone
from unittest import TestCase
from unittest.mock import patch

from calendario_bls import FUENTE, agenda, descargar, eventos_ics


def ics(*eventos):
    return "\n".join(("BEGIN:VCALENDAR", "PRODID:-//Department of Labor//Bureau of Labor Statistics//EN", *eventos, "END:VCALENDAR"))


def evento(uid, local, tz="US-Eastern"):
    return f"BEGIN:VEVENT\nUID:{uid}\nDTSTART;TZID={tz}:{local}\nSUMMARY:Release\n test\nEND:VEVENT"


class CalendarioBLS(TestCase):
    @patch("calendario_bls.urlopen")
    def test_identifica_el_cliente_y_rechaza_redirecciones(self, get):
        response = get.return_value.__enter__.return_value
        response.read.return_value = b"calendar"
        response.geturl.return_value = FUENTE
        self.assertEqual(descargar(), "calendar")
        request = get.call_args.args[0]
        self.assertEqual(request.full_url, FUENTE)
        self.assertIn("Observatorio-6plus1", request.get_header("User-agent"))
        response.geturl.return_value = "https://example.com/otro"
        with self.assertRaises(ValueError):
            descargar()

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


def bea_ics(fecha, etiqueta="DTSTART"):
    return "\n".join(("BEGIN:VCALENDAR", "PRODID://BEA-Release-Calendar-Subscription//",
                      "BEGIN:VEVENT", "UID:10", etiqueta + ":" + fecha,
                      r"SUMMARY:GDP\, Q4", "END:VEVENT", "END:VCALENDAR"))


class CalendarioBEA(TestCase):
    def test_feed_utc_explicito_y_desfase_dst(self):
        desde = datetime(2026, 3, 10, tzinfo=timezone.utc)
        for campo in ("DTSTART", "DTSTART;VALUE=DATE-TIME"):
            with self.subTest(campo=campo):
                r = agenda(bea_ics("20260310T123000Z", campo), desde, 1, "bea")
                fila, = r["eventos"]
                self.assertEqual(fila["hora_programada_utc"], "2026-03-10T12:30:00+00:00")
                self.assertEqual(fila["hora_programada_madrid"], "2026-03-10T13:30:00+01:00")
                self.assertEqual(fila["publicacion"], "GDP, Q4")

    def test_no_asigna_utc_a_una_hora_sin_zona_y_no_confunde_feeds(self):
        for texto, fuente in (
            (bea_ics("20260310T123000"), "bea"),
            (bea_ics("20260310T123000Z"), "bls"),
            (ics(evento("1", "20260310T083000")), "bea"),
        ):
            with self.subTest(texto=texto, fuente=fuente), self.assertRaises(ValueError):
                eventos_ics(texto, fuente)
