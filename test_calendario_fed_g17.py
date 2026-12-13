from datetime import date
from unittest import TestCase

from calendario_fed_g17 import RELEASE, agenda_g17


def html(month, hour="9:15 a.m.", day="16", title=RELEASE):
    return f"""<title>Federal Reserve Board - Calendar: {month}</title>
    <div class="row"><div class="col-xs-2"><p>{hour}</p></div>
    <div class="col-xs-7"><p>{title}</p></div>
    <div class="col-xs-3"><p>{day}</p></div></div>"""


class CalendarioG17(TestCase):
    def test_exactitud_utc_madrid_en_invierno_y_desfase_dst(self):
        for label, month, day, utc in (
            ("December 2026", 12, 16, "14:15"),
            ("March 2026", 3, 16, "13:15"),
        ):
            with self.subTest(month=month):
                fila, = agenda_g17(html(label), date(2026, month, day))["eventos"]
                self.assertEqual(fila["hora_programada_utc"][11:16], utc)
                self.assertEqual(fila["hora_programada_madrid"][11:16],
                                 "15:15" if month == 12 else "14:15")

    def test_rechaza_mes_incorrecto_ambiguedad_y_hora_ausente(self):
        correcto = html("December 2026")
        fila = correcto[correcto.index("<div"):]
        for raw in (html("November 2026"), correcto + fila, html("December 2026", hour=""),
                    html("December 2026", day="16, 23"), html("December 2026", title="G.17 annual revision")):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                agenda_g17(raw, date(2026, 12, 1))
