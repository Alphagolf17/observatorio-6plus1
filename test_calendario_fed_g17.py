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


    def test_incluye_fomc_con_etiqueta_exacta_y_hora_local(self):
        base = html("December 2026")
        rows = [html("December 2026", "2:00 p.m.", "30",
                     "FOMC Minutes</p><p>Meeting of December 8-9"),
                html("December 2026", "2:00 p.m.", "9",
                     "FOMC Meeting</p><p>Two-day meeting"),
                html("December 2026", "2:30 p.m.", "9",
                     '<a href="/live-broadcast.htm">FOMC Press Conference</a>'),
                html("December 2026", "1:00 p.m.", "11", "Speech about FOMC Minutes")]
        raw = base + "".join(r[r.index("<div"):] for r in rows)
        result = agenda_g17(raw, date(2026, 12, 1), incluir_fomc=True)
        self.assertEqual([(e["publicacion"], e["hora_programada_madrid"][8:16])
                          for e in result["eventos"]],
                         [("FOMC Meeting", "09T20:00"), ("FOMC Press Conference", "09T20:30"),
                          (RELEASE, "16T15:15"), ("FOMC Minutes", "30T20:00")])
        self.assertEqual(len(agenda_g17(raw, date(2026, 12, 1))["eventos"]), 1)

    def test_actas_ambiguas_no_eliminan_g17_ni_rueda(self):
        base = html("December 2026")
        minutes = html("December 2026", day="30", title="FOMC Minutes")
        conf = html("December 2026", "2:30 p.m.", "9", "FOMC Press Conference")
        raw = base + minutes[minutes.index("<div"):] * 2 + conf[conf.index("<div"):]
        result = agenda_g17(raw, date(2026, 12, 1), incluir_fomc=True)
        self.assertEqual([e["publicacion"] for e in result["eventos"]], ["FOMC Press Conference", RELEASE])
        self.assertEqual(result["cobertura_fomc"]["FOMC Minutes"], "no_verificada")
        self.assertEqual(result["cobertura_fomc"]["FOMC Meeting"], "sin_fila_reconocida")
