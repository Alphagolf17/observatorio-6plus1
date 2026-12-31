from datetime import datetime, timezone
from unittest import TestCase

from calendario_tesoro import agenda_tesoro, SCHEDULE, ANNOUNCED, markdown, context
from unittest.mock import patch

NOW = datetime(2026, 12, 27, 16, tzinfo=timezone.utc)
COMMON = dict(cusip="912797WM5", security_type="Bill", announcemt_date="2026-12-29",
              comp_auction_close_date="2026-12-30", issue_date="2027-01-05")
TENTATIVE = dict(COMMON, record_date="2026-12-24", security_term="13-Week Bill")
ANN = dict(COMMON, announcemt_date="2026-12-23", security_desc="13-Week Bill",
           comp_auction_close_time="01:00 PM", pdf_filenm_announcemt="A_20261223_2.pdf")


class TreasuryTest(TestCase):
    def test_tentative_dates_no_time_and_announced_precedence(self):
        plan = agenda_tesoro(NOW, 7, loader=lambda e, d: [TENTATIVE] if e == SCHEDULE else [])
        self.assertEqual(len(plan["eventos"]), 2)
        self.assertTrue(all(x["estado"] == "programado_no_confirmado" and x["hora_programada_utc"] is None
                            for x in plan["eventos"]))
        official = agenda_tesoro(NOW, 14, loader=lambda e, d: [TENTATIVE] if e == SCHEDULE else [ANN])
        self.assertEqual(len(official["eventos"]), 2)
        self.assertEqual(official["eventos"][0]["hora_programada_utc"], "2026-12-30T18:00:00+00:00")
        self.assertEqual(official["eventos"][1]["tipo"], "emision_liquidacion")
        self.assertTrue(all(x["estado"] == "anunciado" for x in official["eventos"]))

    def test_partial_preserves_scheduled_no_false_confirmation(self):
        def loader(endpoint, day):
            if endpoint == ANNOUNCED:
                raise TimeoutError()
            return [TENTATIVE]
        r = agenda_tesoro(NOW, 14, loader=loader)
        self.assertEqual(r["estado"], "parcial")
        self.assertEqual(len(r["eventos"]), 3)
        self.assertTrue(all(e["estado"] == "programado_no_confirmado" for e in r["eventos"]))

    def test_stale_calendar_keeps_announced_and_no_inferred_hour(self):
        r = agenda_tesoro(NOW, 14, loader=lambda e, d: [dict(TENTATIVE, record_date="2026-12-10")]
                          if e == SCHEDULE else [dict(ANN, comp_auction_close_time="null")])
        self.assertEqual(r["estado"], "parcial")
        self.assertEqual(r["fuentes"][SCHEDULE]["estado"], "no_verificada")
        self.assertTrue(all(x["hora_programada_utc"] is None for x in r["eventos"]))

    def test_latest_weekly_snapshot_does_not_merge_old_conflicts(self):
        old = dict(TENTATIVE, record_date="2026-12-18")
        r = agenda_tesoro(NOW, 14, loader=lambda e, d:
                          [old, dict(old, announcemt_date="2026-12-28"), TENTATIVE]
                          if e == SCHEDULE else [])
        self.assertEqual(r["estado"], "fuentes_consultadas")
        self.assertEqual(len(r["eventos"]), 3)
        self.assertTrue(all(x["fecha_registro_calendario"] == "2026-12-24" for x in r["eventos"]))

    def test_context_announced_and_partial_without_inventing_hours(self):
        r = agenda_tesoro(NOW,14,loader=lambda e,d:[TENTATIVE] if e==SCHEDULE else [ANN])
        r["capturado_utc"]=NOW.isoformat()
        with patch("calendario_tesoro.capture_agenda",return_value=r) as capture:
            text="\n".join(context())
        capture.assert_called_once_with()
        for fragment in ("2/2 fuentes", "18:00 / 30/12 19:00", "PDF oficial",
                         "Emisión/liquidación", "no son flujos netos"):
            self.assertIn(fragment,text)
        def fail_announcement(e,d):
            if e==ANNOUNCED:
                raise TimeoutError()
            return [TENTATIVE]
        partial=agenda_tesoro(NOW,7,loader=fail_announcement)
        partial["capturado_utc"]=NOW.isoformat()
        self.assertIn("1/2 fuentes","\n".join(markdown(partial)))
        self.assertIn("Tentativo","\n".join(markdown(partial)))
        self.assertNotIn("18:00","\n".join(markdown(partial)))

    def test_no_sources_and_unexpected_failure_are_safe(self):
        def fail(e,d):
            raise OSError()
        r=agenda_tesoro(NOW,7,loader=fail)
        r["capturado_utc"]=NOW.isoformat()
        self.assertIn("0/2 fuentes","\n".join(markdown(r)))
        with patch("calendario_tesoro.capture_agenda",side_effect=ValueError("privado")):
            text="\n".join(context())
            self.assertIn("Sin verificar",text)
            self.assertNotIn("privado",text)
