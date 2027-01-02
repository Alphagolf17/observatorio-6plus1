"""Pruebas del informe sin consultas a proveedores ni acceso a credenciales."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from contexto_oficial import agenda, balance, context
import informe_diario as report
from test_validar_zip import sample, SESSION


class DailyTests(unittest.TestCase):
    def setUp(self):
        self.multi = sample()["output/radar_multiactivo.json"]
        for row in self.multi["assets"]:
            if row["symbol"] == "SMH":
                row["relative_vs_spy_pp"].update({"5": 1.5, "20": -6})
        self.signal = {
            "signal_date": SESSION, "signals": [{"signal": "a", "risk": True, "detail": "Riesgo nuevo"}],
            "risk_assessment": {"available_signals": 6, "traffic_light": "amarillo"},
        }

    def test_comparison_partial_supplements_and_different_date(self):
        old = {**self.signal, "signal_date": "2026-12-01",
               "signals": [{"signal": "b", "risk": True, "detail": "Riesgo anterior"}]}
        self.multi["supplemental_etf_breadth"] = {
            "reference_close_date": SESSION, "quote_currency": "USD", "pairs": {"SOXX/SPY": {"windows": {
                "5": {"status": "available", "difference_pp": -0.5, "end_date": SESSION},
                "20": {"status": "available", "difference_pp": 99, "end_date": "2026-12-01"}}}}}
        text = "\n".join(report.report(self.multi, self.signal, old))
        self.assertIn("Se activa la alerta «Riesgo nuevo»", text)
        self.assertIn("Deja de activarse la alerta «Riesgo anterior»", text)
        self.assertIn("| SOXX | -0,50 | — | — |", text)
        self.assertIn("| INDA | — | — | — |", text)
        self.assertIn("SMH supera a SPY a 5", text)
        with self.assertRaises(ValueError):
            report.report(self.multi, old)
        self.multi["assets"].pop()
        with self.assertRaises(ValueError):
            report.report(self.multi, self.signal)

    def test_supplements_reject_foreign_currency_and_invalid_values(self):
        def point(value):
            return {"status": "available", "difference_pp": value, "end_date": SESSION}

        block = {"reference_close_date": SESSION, "quote_currency": "EUR", "pairs": {
            "RSP/SPY": {"windows": {"5": point(-0.2)}},
            "SOXX/SPY": {"windows": {"5": point(float("inf")), "20": point(True),
                                     "60": point("3.0")}},
        }}
        self.multi["supplemental_etf_breadth"] = block
        self.assertEqual(report.pair(self.multi, "supplemental_etf_breadth", "RSP"), {})
        block.pop("quote_currency")
        self.assertEqual(report.pair(self.multi, "supplemental_etf_breadth", "RSP"), {})
        block["quote_currency"] = "USD"
        text = "\n".join(report.report(self.multi, self.signal))
        self.assertIn("| RSP | -0,20 | — | — |", text)
        self.assertIn("| SOXX | — | — | — |", text)

    def test_changed_clock_failed_source_and_independent_balances(self):
        def loader(name):
            ts = "2026-12-17T10:00:00Z"
            if name == "Tesoro de EE. UU.":
                return {"observations": [{"statement_date": "2026-12-15", "balance": 10}],
                        "retrieved_at": ts, "unit": "USD millions"}
            if name == "Eurosistema":
                return {"latest": {"iso_week": "2026-W50", "total_assets": 5898671}, "weekly_change": -25, "retrieved_at": ts, "unit": "EUR millions"}
            if name == "Banco Popular de China":
                return {"periodo": "2026-11", "valor": "1000", "variacion_mes_anterior": "10", "capturado_utc": ts, "unidad": "millones de CNY"}
            if name == "Agenda":
                return {"fuentes": {"bce": {"estado": "consultada"}}, "desde_utc": ts, "eventos": [{
                    "hora_programada_utc": "2026-12-17T13:15:00Z", "origen": "bce",
                    "publicacion": "Decisión | <a> @usuario"}]}
            raise TimeoutError("detalle interno")

        text = "\n".join(context(loader))
        for fragment in ("sin comparación", "disminuye", "aumenta", "Banco de Japón | — | sin verificar",
                         "17/12/2026 14:15", "1/5"):
            self.assertIn(fragment, text)
        for fragment in ("detalle interno", "<a>", "@usuario"):
            self.assertNotIn(fragment, text)

    def test_fomc_partial_coverage_preserves_verified_event(self):
        data = {"desde_utc": "2026-12-24T12:00:00Z",
                "fuentes": {"fed_g17": {"estado": "consultada", "documentos": [{
                    "mes_calendario_nueva_york": "2026-12",
                    "cobertura_h41": "no_verificada",
                    "cobertura_fomc": {"FOMC Meeting": "sin_fila_reconocida",
                                       "FOMC Minutes": "verificada",
                                       "FOMC Press Conference": "no_verificada"}}]}},
                "eventos": [{"hora_programada_utc": "2026-12-30T19:00:00+00:00",
                             "origen": "fed_g17", "publicacion": "FOMC Minutes"}]}
        text = "\n".join(agenda(data))
        self.assertIn("30/12/2026 20:00 · Fed G.17/FOMC/H.4.1 · FOMC Minutes", text)
        self.assertIn("Fila FOMC no verificada en 2026-12 · FOMC Press Conference", text)
        self.assertNotIn("FOMC Meeting", text)
        self.assertIn("Fila H.4.1 no verificada en 2026-12", text)

    def test_balance_amounts_units_and_missing_comparison(self):
        ts = "2026-12-23T12:00:00Z"
        tga = {"unit": "USD millions", "retrieved_at": ts, "observations": [
            {"statement_date": "2026-12-18", "balance": 901730},
            {"statement_date": "2026-12-21", "balance": 916207}]}
        self.assertIn("916.207; aumenta +14.477", balance("Tesoro de EE. UU.", tga))
        self.assertIn("millones USD", balance("Tesoro de EE. UU.", tga))
        tga["observations"] = tga["observations"][-1:]
        self.assertIn("916.207; sin comparación", balance("Tesoro de EE. UU.", tga))
        boj = {"unit": "JPY thousands", "latest": {"statement_date": "2026-12-10",
               "total_assets": 627647123456, "retrieved_at": ts}, "change_since_previous_statement": -1234567}
        self.assertIn("disminuye", balance("Banco de Japón", boj))
        self.assertNotIn("627.647", balance("Banco de Japón", boj))
        tga["unit"] = "USD billions"
        with self.assertRaises(ValueError):
            balance("Tesoro de EE. UU.", tga)
        bce = {"unit": "EUR millions", "latest": {"iso_week": "2026-W51", "total_assets": "NaN"},
               "weekly_change": 0, "retrieved_at": ts}
        with self.assertRaises(ValueError):
            balance("Eurosistema", bce)

    def test_daily_output_and_incident_are_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = {**self.signal, "market_data": {"SPY": {"date": SESSION}}}
            for name, value in {
                "radar_6plus1": data, "radar_multiactivo": self.multi,
                "registro_senales_resumen": {"evaluation_version": 2, "latest_signal_date": SESSION,
                    "pending": 2, "missing_price_windows": [], "by_horizon": {"5": 8, "10": 3, "20": 1}},
                "estado_descargas": {"reference_close_date": SESSION, "missing": ["BTC-USD"],
                                     "independent_closes": {}, "retries": {"BTC-USD": 2}},
            }.items():
                (root / (name + ".json")).write_text(json.dumps(value))
            with patch.multiple(report, OUT=root, HISTORY=root, SIGNALS=root), \
                 patch("sys.argv", ["informe_diario.py", "--diario"]):
                report.main()
                result = (root / "informe_diario.md").read_text()
                self.assertIn("8, 3 y 1", result)
                status = "\n".join(report.incident())
                self.assertIn("BTC-USD", status)
                self.assertNotIn("amarillo", status)
                self.assertNotIn("Riesgo nuevo", status)

    def test_summary_never_precedes_persistence(self):
        workflow = (Path(__file__).parent / ".github/workflows/observatorio.yml").read_text()
        self.assertLess(workflow.index("python informe_diario.py --diario"),
                        workflow.index("python preparar_publicacion.py"))
        self.assertLess(workflow.index("persistir_publicacion.sh persistir"), workflow.index("GITHUB_STEP_SUMMARY"))
        self.assertIn("failure()", workflow)

    def test_archived_company_accounts_can_fail_independently(self):
        import io
        args = ["informe_diario.py", "--archivo", "--consultas", "--empresas", "--cuentas"]
        with patch("sys.argv", args), patch("sys.stdout", new_callable=io.StringIO) as stdout, \
             patch.object(report, "archived", side_effect=[(self.multi, self.signal), (None, None)]), \
             patch.object(report, "context", return_value=[]), \
             patch.object(report.preapertura, "context", return_value=[]), \
             patch.object(report.actividad_oficial, "context", return_value=[]), \
             patch.object(report.opciones, "context", return_value=[]), \
             patch.object(report.riesgo_ciber, "context", return_value=["ciber vigente"]), \
             patch("radar_empresas.run", return_value={}), \
             patch("radar_empresas.markdown", return_value=["empresas vigentes"]), \
             patch("finanzas_ia.run", side_effect=TimeoutError("privado")):
            report.main()
            text = stdout.getvalue()
            for item in ("empresas vigentes", "Cuentas de la SEC sin verificar", "ciber vigente"):
                self.assertIn(item, text)
            self.assertNotIn("privado", text)

    def test_optional_sector_partial_and_reference_guard(self):
        block = {"reference_close_date": SESSION, "quote_currency":"USD",
                 "requested_at_utc":"2026-12-29T14:00:00Z",
                 "pairs":{"XSW/SPY":{"windows":{"20":{"status":"available",
                              "difference_pp":-1.25,"end_date":SESSION}}}}}
        text = "\n".join(report.sector_lines(block, SESSION, "industries"))
        self.assertIn("1/12", text)
        self.assertIn("| XSW | — | -1,25 | — |", text)
        self.assertIn("| KRE | — | — | — |", text)
        block["quote_currency"] = "EUR"
        self.assertIn("0/12", "\n".join(report.sector_lines(block, SESSION, "industries")))

    def test_sector_option_only_archive_consultas(self):
        for args in (["--archivo"], ["--diario","--consultas"], ["--incidencia","--consultas"]):
            with patch("sys.argv", ["informe_diario.py", *args, "--sectores"]), \
                 self.assertRaises(SystemExit):
                report.main()

    def test_sector_cli_explicit_and_partial(self):
        import io
        args = ["informe_diario.py","--archivo","--consultas","--sectores","industries"]
        result = {"reference_close_date": SESSION, "quote_currency":"USD","pairs":{}}
        with patch("sys.argv",args), patch("sys.stdout",new_callable=io.StringIO) as stdout, \
             patch.object(report,"archived",side_effect=[(self.multi,self.signal),(None,None)]), \
             patch.object(report,"context",return_value=[]), \
             patch.object(report.preapertura,"context",return_value=[]), \
             patch.object(report.actividad_oficial,"context",return_value=[]), \
             patch.object(report.opciones,"context",return_value=[]), \
             patch.object(report.riesgo_ciber,"context",return_value=[]), \
             patch("sectores_complementarios.run",return_value=result) as sector:
            report.main()
            self.assertIn("Industrias complementarias", stdout.getvalue())
            self.assertIn("0/12", stdout.getvalue())
            self.assertEqual(sector.call_count,1)
            self.assertEqual(sector.call_args.kwargs["group"],"industries")
            self.assertEqual(str(sector.call_args.args[0]),SESSION)

    def test_foreign_accounts_only_archive_consultas(self):
        for args in (["--archivo"], ["--diario","--consultas"], ["--incidencia","--consultas"]):
            with patch("sys.argv", ["informe_diario.py", *args, "--cuentas-extranjeras", "a.json"]), \
                 self.assertRaises(SystemExit):
                report.main()

    def test_foreign_accounts_cli_partial_and_sources(self):
        import io
        from test_finanzas_ia_extranjeras import sample as datos
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, b = root/"a.json", root/"private-name.json"
            a.write_text(json.dumps(datos("ASML")))
            b.write_text("invalid")
            # The fixture archive's session is earlier than the filings; use
            # the explicit archive date for this test instead of current time.
            ref = "2026-12-24"
            args = ["informe_diario.py","--archivo","--consultas","--cuentas-extranjeras",str(a),str(b)]
            with patch("sys.argv",args), patch("sys.stdout",new_callable=io.StringIO) as stdout, \
                 patch.object(report,"archived",side_effect=[({"reference_close_date":ref},self.signal),(None,None)]), \
                 patch.object(report,"report",return_value=["archivo válido"]), \
                 patch.object(report,"context",return_value=[]), \
                 patch.object(report.preapertura,"context",return_value=[]), \
                 patch.object(report.actividad_oficial,"context",return_value=[]), \
                 patch.object(report.opciones,"context",return_value=[]), \
                 patch.object(report.riesgo_ciber,"context",return_value=[]):
                report.main()
            text=stdout.getvalue()
            for item in ("archivo válido", "1/2 emisores", "ASML | 2026-09-30 | US-GAAP | EUR",
                         "TSM | —", "20-F presentado 2026-02-26", "FCF proxy", "Sin datos imputados"):
                self.assertIn(item.lower(),text.lower())
            self.assertNotIn("private-name",text)

    def test_foreign_accounts_future_duplicate_and_no_default(self):
        from test_finanzas_ia_extranjeras import sample as datos
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"a.json"
            p.write_text(json.dumps(datos("ASML")))
            self.assertIn("0/2 emisores", "\n".join(report.foreign_accounts_lines([p],"2026-11-13")))
            self.assertIn("0/2 emisores", "\n".join(report.foreign_accounts_lines([p,p],"2026-12-24")))
            with patch("sys.argv",["informe_diario.py","--archivo"]), \
                 patch.object(report,"archived",side_effect=[(self.multi,self.signal),(None,None)]), \
                 patch.object(report,"foreign_accounts_lines") as panel:
                report.main()
                panel.assert_not_called()

    def test_earnings_agenda_only_explicit_archive_consultas(self):
        for args in (["--archivo","--agenda-resultados"],
                     ["--diario","--consultas","--agenda-resultados"],
                     ["--archivo","--consultas","--asml-evidence","a.json"]):
            with patch("sys.argv",["informe_diario.py",*args]), self.assertRaises(SystemExit):
                report.main()

    def test_earnings_agenda_cli_manual_and_independent_degradation(self):
        import io
        from datetime import datetime, timezone
        from calendario_resultados_ia import run, ASML
        from test_calendario_resultados_ia import TSM_HTML
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"private-evidence-name.json"
            now=datetime(2026,12,30,5,tzinfo=timezone.utc)
            p.write_text(json.dumps(dict(source=ASML, period="Q4 2026",
                    event_type="quarterly_and_full_year_results_date",
                    date_announced="2027-01-27", captured_utc=now.isoformat())))
            def loader(url):
                if url==ASML:
                    raise OSError("ASML unavailable")
                return TSM_HTML
            args=["informe_diario.py","--archivo","--consultas","--agenda-resultados","--asml-evidence",str(p)]
            with patch("sys.argv",args), patch("sys.stdout",new_callable=io.StringIO) as stdout, \
                 patch.object(report,"archived",side_effect=[(self.multi,self.signal),(None,None)]), \
                 patch.object(report,"context",return_value=[]), \
                 patch.object(report.preapertura,"context",return_value=[]), \
                 patch.object(report.actividad_oficial,"context",return_value=[]), \
                 patch.object(report.opciones,"context",return_value=[]), \
                 patch.object(report.riesgo_ciber,"context",return_value=[]), \
                 patch("calendario_resultados_ia.run",side_effect=lambda n,evidence:run(now,loader,evidence)):
                report.main()
            text=stdout.getvalue()
            for item in ("2/2 eventos", "Conferencia de resultados", "2027-01-14T06:00:00+00:00",
                         "2027-01-14T07:00:00+01:00", "2027-01-27 | Sin hora | Sin hora",
                         "evidencia manual IR", "no resultados publicados"):
                self.assertIn(item,text)
            self.assertNotIn("private-evidence-name",text)

    def test_earnings_agenda_partial_and_unavailable(self):
        from datetime import datetime, timezone
        from calendario_resultados_ia import run, ASML
        from test_calendario_resultados_ia import TSM_HTML
        now=datetime(2026,12,30,5,tzinfo=timezone.utc)
        def loader(url):
            if url==ASML:
                raise OSError("unavailable")
            return TSM_HTML
        panel="\n".join(report.earnings_agenda_lines(run(now,loader)))
        self.assertIn("1/2 eventos",panel)
        self.assertIn("ASML: [fuente IR]",panel)
        panel="\n".join(report.earnings_agenda_lines(run(now,lambda _: "")))
        self.assertIn("0/2 eventos",panel)
        self.assertNotIn("2027-01-14",panel)

    def test_private_portfolio_cli_archive_and_partial(self):
        import io
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"secret-name.json"
            ids=["XX0000000001","XX0000000002"]
            rows=[dict(isin=i,mic="XETR",moneda="EUR",sesion="2026-01-07",
                       tipo="ultima_operacion",cantidad="1",precio=q,
                       instante=f"2026-01-07T10:0{j}:00+01:00") for j,(i,q) in enumerate(zip(ids,["50","100"]))]
            data=dict(sesion="2026-01-07",esperados=dict.fromkeys(ids,"XETR"),
                      posiciones=rows,efectivo=dict(importe="50",moneda="EUR",sesion="2026-01-07",confirmado=False))
            def execute():
                p.write_text(json.dumps(data))
                with patch("sys.argv",["informe_diario.py","--archivo","--cartera-eur",str(p)]), \
                     patch("sys.stdout",new_callable=io.StringIO) as stdout, \
                     patch.object(report,"archived",side_effect=[(self.multi,self.signal),(None,None)]):
                    report.main()
                return stdout.getvalue()
            text=execute()
            for item in ("2/2 marcas","últimas operaciones 2","10:00:00+01:00","10:01:00+01:00",
                         "Efectivo: estimado","Invertido indicativo: 150.00 EUR",
                         "Total indicativo con efectivo: 200.00 EUR","66.67% / 100.00% / 100.00%"):
                self.assertIn(item,text)
            self.assertNotIn("secret-name",text)
            self.assertNotIn(ids[0],text)
            self.assertNotIn("Detalle por ISIN",text)
            data["posiciones"]=rows[:1]
            text=execute()
            self.assertIn("1/2 marcas",text)
            self.assertIn("Cobertura parcial: sin patrimonio total ni concentración",text)
            self.assertNotIn("Total indicativo con efectivo:",text)
            self.assertNotIn("HHI",text)

    def test_private_portfolio_invalid_no_path_or_values(self):
        import io
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"private-path.json"
            p.write_text('{"sesion":"invalid-secret-value"}')
            with patch("sys.argv",["informe_diario.py","--archivo","--cartera-eur",str(p)]), \
                 patch("sys.stdout",new_callable=io.StringIO) as stdout, \
                 patch.object(report,"archived",side_effect=[(self.multi,self.signal),(None,None)]):
                report.main()
            text=stdout.getvalue()
            self.assertIn("Cartera EUR local sin verificar",text)
            self.assertNotIn("private-path",text)
            self.assertNotIn("invalid-secret-value",text)

    def test_private_portfolio_requires_archive(self):
        for mode in ("--diario","--incidencia"):
            with patch("sys.argv",["informe_diario.py",mode,"--cartera-eur","fake.json"]), \
                 self.assertRaises(SystemExit):
                report.main()

    def test_private_portfolio_optional_fifo_complete_and_partial(self):
        from unittest.mock import patch
        from no_realizado_cartera_eur import concentracion as original
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"local.json"
            ids=["XX0000000001","XX0000000002"]
            rows=[dict(isin=i,mic="XETR",moneda="EUR",sesion="2026-01-07",
                       tipo="cierre",cantidad="1",precio=q) for i,q in zip(ids,["50","100"])]
            c={i:dict(instrumento=i,fecha_corte="2026-01-06",cantidad_restante="1",coste_restante_eur=q)
               for i,q in zip(ids,["70","60"])}
            data=dict(sesion="2026-01-07",esperados=dict.fromkeys(ids,"XETR"),posiciones=rows,
                      efectivo=dict(importe="50",moneda="EUR",sesion="2026-01-07",confirmado=False),
                      costes_fifo=c)
            def run():
                p.write_text(json.dumps(data))
                with patch("no_realizado_cartera_eur.concentracion",wraps=original) as spy, \
                     patch("concentracion_cartera_eur.concentracion") as direct:
                    panel="\n".join(report.private_portfolio_lines(p))
                    self.assertEqual(spy.call_count,1)
                    direct.assert_not_called()
                return panel
            text=run()
            self.assertIn("2/2 pares compatibles",text)
            self.assertIn("Coste restante: 130.00 EUR",text)
            self.assertIn("no realizado indicativo: +20.00 EUR",text)
            self.assertIn("| XX0000000001 | 50.00 | 70.00 | -20.00 | comparable |",text)
            self.assertIn("| XX0000000002 | 100.00 | 60.00 | +40.00 | comparable |",text)
            self.assertLess(text.index("| XX0000000001 |"),text.index("| XX0000000002 |"))
            self.assertIn("Total indicativo con efectivo: 200.00 EUR",text)
            c[ids[1]]["cantidad_restante"]="2"
            text=run()
            self.assertIn("1/2 pares compatibles",text)
            self.assertIn("Sin P/L total",text)
            self.assertIn("Solo subconjunto comparable: coste 70.00 EUR",text)
            self.assertIn("| XX0000000002 | — | — | — | cantidad_distinta |",text)
            self.assertNotIn("| XX0000000002 | 100.00",text)
            self.assertIn("Total indicativo con efectivo: 200.00 EUR",text)
            c[ids[1]]["cantidad_restante"]="1"
            c[ids[1]]["instrumento"]="otro"
            self.assertIn("1/2 pares compatibles",run())
            c[ids[1]]["instrumento"]=ids[1]
            c[ids[1]]["fecha_corte"]="2026-01-08"
            self.assertIn("1/2 pares compatibles",run())
            data["posiciones"]=rows[:1]
            text=run()
            self.assertIn("| XX0000000002 | — | — | — | marca_no_valida (sin_marca) |",text)
            self.assertIn("Sin P/L total de cartera",text)
            self.assertNotIn("Total indicativo con efectivo:",text)


    def test_private_scenario_explicit_asset_complete_and_partial(self):
        import io
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"secret-scenario.json"
            ids=["XX0000000001","XX0000000002"]
            rows=[dict(isin=i,mic="XETR",moneda="EUR",sesion="2026-01-07",
                       tipo="cierre",cantidad="1",precio=q) for i,q in zip(ids,["50","100"])]
            data=dict(sesion="2026-01-07",esperados=dict.fromkeys(ids,"XETR"),posiciones=rows,
                      efectivo=dict(importe="50",moneda="EUR",sesion="2026-01-07",confirmado=False),
                      escenario=dict(modo="activo",shocks={ids[0]:"-.2",ids[1]:".01"}))
            def execute():
                p.write_text(json.dumps(data))
                with patch("sys.argv",["informe_diario.py","--archivo","--cartera-eur",str(p)]), \
                     patch("sys.stdout",new_callable=io.StringIO) as stdout, \
                     patch.object(report,"archived",side_effect=[(self.multi,self.signal),(None,None)]):
                    report.main()
                return stdout.getvalue()
            text=execute()
            for item in ("Escenario estático hipotético", "caja fija, efectivo estimado",
                         "Pérdida firmada hipotética: +9.00 EUR", "+6.00% del invertido",
                         "+4.50%", "+10.00", "-1.00", "no probabilidades"):
                self.assertIn(item,text)
            data["posiciones"]=rows[:1]
            text=execute()
            self.assertIn("Sin resultado de escenario: marcas incompletas",text)
            self.assertNotIn("Pérdida firmada hipotética",text)
            data["posiciones"]=rows
            del data["escenario"]["shocks"][ids[1]]
            self.assertIn("faltan shocks explícitos",execute())
            data["escenario"]["shocks"]["private-error-value"]="-.1"
            text=execute()
            self.assertIn("Escenario estático local sin resultado",text)
            self.assertNotIn("private-error-value",text)
            self.assertNotIn("secret-scenario",text)
            self.assertIn("Total indicativo con efectivo: 200.00 EUR",text)

    def test_private_scenario_documented_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"local-group.json"
            ids=["XX0000000001","XX0000000002"]
            rows=[dict(isin=i,mic="XETR",moneda="EUR",sesion="2026-01-07",
                       tipo="cierre",cantidad="1",precio=q) for i,q in zip(ids,["50","100"])]
            clas={i:dict(tipo="accion_sector",grupo="grupo sintético",fuente="fixture",
                         disponible_desde="2026-01-06") for i in ids}
            data=dict(sesion="2026-01-07",esperados=dict.fromkeys(ids,"XETR"),posiciones=rows,
                      escenario=dict(modo="grupo",clasificaciones=clas,
                                     shocks=[dict(tipo="accion_sector",grupo="grupo sintético",shock="-.1")]))
            def panel():
                p.write_text(json.dumps(data))
                return "\n".join(report.private_portfolio_lines(p))
            text=panel()
            self.assertIn("Pérdida firmada hipotética: +15.00 EUR",text)
            self.assertIn("Sin efectivo: no se calcula pérdida sobre patrimonio total",text)
            clas[ids[0]]["disponible_desde"]="2026-01-08"
            self.assertIn("clasificación de grupos incompleta",panel())

    def test_private_groups_cli_reuses_base_and_unknown(self):
        import io
        from concentracion_cartera_eur import concentracion as original
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"secret-groups.json"
            ids=["XX0000000001","XX0000000002"]
            rows=[dict(isin=i,mic="XETR",moneda="EUR",sesion="2026-01-07",
                       tipo="cierre",cantidad="1",precio=q) for i,q in zip(ids,["50","100"])]
            c={ids[0]:dict(tipo="accion_sector",grupo="grupo sintético",fuente="fixture",
                           disponible_desde="2026-01-06"),
               ids[1]:dict(tipo="fondo_mandato",grupo="fondo sintético",fuente="fixture",
                           disponible_desde="2026-01-08")}
            data=dict(sesion="2026-01-07",esperados=dict.fromkeys(ids,"XETR"),posiciones=rows,
                      efectivo=dict(importe="50",moneda="EUR",sesion="2026-01-07",confirmado=False),
                      clasificaciones=c)
            def execute():
                p.write_text(json.dumps(data))
                with patch("sys.argv",["informe_diario.py","--archivo","--cartera-eur",str(p)]), \
                     patch("sys.stdout",new_callable=io.StringIO) as stdout, \
                     patch.object(report,"archived",side_effect=[(self.multi,self.signal),(None,None)]), \
                     patch("concentracion_cartera_eur.concentracion",wraps=original) as spy, \
                     patch("grupos_cartera_eur.concentracion") as direct:
                    report.main()
                    self.assertEqual(spy.call_count,1)
                    direct.assert_not_called()
                return stdout.getvalue()
            text=execute()
            for item in ("Clasificación documentada 1/2", "Peso clasificado sobre invertido: 33.33%",
                         "patrimonio total: 25.00%", "caja separada 25.00%",
                         "desconocido / no_clasificado | 1 | 66.67% | 50.00%",
                         "no GICS"):
                self.assertIn(item,text)
            self.assertNotIn("secret-groups",text)
            self.assertNotIn(ids[0],text)
            c[ids[1]]["disponible_desde"]="2026-01-06"
            self.assertIn("Clasificación documentada 2/2",execute())
            data["posiciones"]=rows[:1]
            text=execute()
            self.assertIn("Sin porcentajes de exposición: marcas incompletas",text)
            self.assertNotIn("Peso clasificado sobre invertido",text)
            self.assertNotIn("Tipo / grupo documentado",text)

    def test_private_groups_no_cash_or_malformed(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"local-group.json"
            i="XX0000000001"
            data=dict(sesion="2026-01-07",esperados={i:"XETR"},
                 posiciones=[dict(isin=i,mic="XETR",moneda="EUR",sesion="2026-01-07",
                                  tipo="cierre",cantidad="1",precio="10")],
                 clasificaciones={i:dict(tipo="accion_sector",grupo="private-error-value")})
            p.write_text(json.dumps(data))
            text="\n".join(report.private_portfolio_lines(p))
            self.assertIn("Clasificación documentada 0/1",text)
            self.assertIn("desconocido / no_clasificado | 1 | 100.00% | —",text)
            self.assertIn("Sin efectivo: no se calcula el peso sobre patrimonio total",text)
            self.assertNotIn("private-error-value",text)

    def test_private_change_cli_and_reuse(self):
        import io
        from concentracion_cartera_eur import concentracion as original
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"secret-name.json"
            ids = ["XX0000000001", "XX0000000002"]
            expected = dict.fromkeys(ids, "XETR")
            def row(i, day, value):
                return dict(isin=i, mic="XETR", moneda="EUR", sesion=day,
                            tipo="ultima_operacion", cantidad="2", precio=value)
            earlier = [row(i, "2026-01-06", v) for i,v in zip(ids, ["50", "100"])]
            current = [row(i, "2026-01-07", v) for i,v in zip(ids, ["52", "99"])]
            data = dict(sesion="2026-01-07", esperados=expected, posiciones=current,
                        corte_previo=dict(sesion="2026-01-06", esperados=expected.copy(),
                                          posiciones=earlier))
            def execute():
                p.write_text(json.dumps(data))
                with patch("sys.argv",["informe_diario.py","--archivo","--cartera-eur",str(p)]), \
                     patch("sys.stdout",new_callable=io.StringIO) as stdout, \
                     patch.object(report,"archived",side_effect=[(self.multi,self.signal),(None,None)]), \
                     patch("concentracion_cartera_eur.concentracion",wraps=original) as spy, \
                     patch("cambio_valoracion_eur.concentracion",wraps=original) as prior:
                    report.main()
                    self.assertEqual(spy.call_count,1)
                    self.assertLessEqual(prior.call_count,1)
                return stdout.getvalue()
            text=execute()
            self.assertIn("2/2 pares compatibles",text)
            self.assertIn("Cambio total invertido: +2.00 EUR",text)
            self.assertIn("+4.00 EUR",text)
            self.assertIn("-2.00 EUR",text)
            self.assertNotIn("secret-name",text)
            earlier[1]["cantidad"]="3"
            text=execute()
            self.assertIn("1/2 pares compatibles",text)
            self.assertIn("Sin cambio total invertido",text)
            self.assertIn("Solo subconjunto comparable: +4.00 EUR",text)
            self.assertIn("cantidad_distinta",text)
            data["corte_previo"]["esperados"]={ids[0]:"XNAS"}
            text=execute()
            self.assertIn("Cambio de valoración local sin resultado",text)
            self.assertIn("Invertido indicativo: 302.00 EUR",text)
            self.assertNotIn("Cambio total invertido:",text)
            del data["corte_previo"]
            self.assertNotIn("Cambio de valoración",execute())

    def test_cftc_archive_option_only_and_no_duplicate(self):
        import io
        for args in (["--archivo"],["--diario","--consultas"],["--incidencia","--consultas"]):
            with patch("sys.argv",["informe_diario.py",*args,"--cftc"]),self.assertRaises(SystemExit):
                report.main()
        with patch("sys.argv",["informe_diario.py","--archivo","--consultas","--cftc"]), \
             patch("sys.stdout",new_callable=io.StringIO) as stdout, \
             patch.object(report,"archived",side_effect=[(self.multi,self.signal),(None,None)]), \
             patch.object(report,"context",return_value=[]), \
             patch.object(report.preapertura,"context",return_value=[]), \
             patch.object(report.actividad_oficial,"context",return_value=[]), \
             patch.object(report.opciones,"context",return_value=[]), \
             patch.object(report.riesgo_ciber,"context",return_value=["ciber vigente"]), \
             patch("cftc_btc_tff.context",return_value=["CFTC sin verificar"]) as cftc:
            report.main()
            self.assertIn("CFTC sin verificar",stdout.getvalue())
            self.assertIn("ciber vigente",stdout.getvalue())
            cftc.assert_called_once_with()

    def test_treasury_only_archive_consultas_and_independent_failure(self):
        import io
        for args in (["--archivo"],["--diario","--consultas"],["--incidencia","--consultas"]):
            with patch("sys.argv",["informe_diario.py",*args,"--subastas-tesoro"]),self.assertRaises(SystemExit):
                report.main()
        with patch("sys.argv",["informe_diario.py","--archivo","--consultas","--subastas-tesoro"]), \
             patch("sys.stdout",new_callable=io.StringIO) as stdout, \
             patch.object(report,"archived",side_effect=[(self.multi,self.signal),(None,None)]), \
             patch.object(report,"context",return_value=[]), \
             patch.object(report.preapertura,"context",return_value=[]), \
             patch.object(report.actividad_oficial,"context",return_value=[]), \
             patch.object(report.opciones,"context",return_value=[]), \
             patch.object(report.riesgo_ciber,"context",return_value=["ciber vigente"]), \
             patch("calendario_tesoro.context",return_value=["Tesoro sin verificar"]) as treasury:
            report.main()
            treasury.assert_called_once_with()
            self.assertIn("Tesoro sin verificar",stdout.getvalue())
            self.assertIn("ciber vigente",stdout.getvalue())

    def test_followup_archive_v2_offline_and_default_unchanged(self):
        import io
        from registro_senales import closing_window, RESULTS_V2
        from datetime import datetime
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            day = "2026-11-02"
            stamp = "2026-11-03T22:00:00+00:00"
            old = {**self.signal, "signal_date": day, "recorded_at_utc": stamp,
                   "risk_assessment": {"traffic_light": "rojo"}}
            signal = {**self.signal, "recorded_at_utc": SESSION+"T22:00:00+00:00"}
            (root / f"senal_{day}.json").write_text(json.dumps(old))
            (root / f"senal_{SESSION}.json").write_text(json.dumps(signal))
            dates = closing_window(datetime.fromisoformat(stamp), 5)
            (root / RESULTS_V2).write_text(json.dumps({f"{day}_5": {
                "signal_date": day, "recorded_at_utc": stamp, "evaluation_version": 2,
                "entry_date": dates[0], "evaluation_date": dates[-1], "horizon_sessions": 5}}))
            def execute(*extra):
                with patch("sys.argv",["informe_diario.py","--archivo",*extra]), \
                     patch("sys.stdout",new_callable=io.StringIO) as stdout, \
                     patch.object(report,"SIGNALS",root), \
                     patch.object(report,"archived",side_effect=[(self.multi,signal),(None,None)]), \
                     patch.object(report,"context",side_effect=AssertionError("no network")), \
                     patch.object(report.preapertura,"context",side_effect=AssertionError("no network")):
                    report.main()
                return stdout.getvalue()
            result = execute("--seguimiento")
            self.assertIn("2 fotografías / 1 resultados v2",result)
            self.assertIn("Sesiones SPY/NYSE Arca con fecha registrada: 2/",result)
            self.assertIn("Ausentes:",result)
            self.assertIn("| rojo | 1 | 1 | 0 |",result)
            self.assertIn("| amarillo | 1 | 0 | 1 |",result)
            self.assertIn("Ventanas distintas: 1",result)
            self.assertIn("sin resultado no implica que haya vencido",result)
            self.assertIn("sin copia anterior no acredita inmutabilidad",result)
            self.assertNotIn("Seguimiento prospectivo",execute())
            # Mismo día pero contenido discordante con el informe.
            changed = {**signal, "recorded_at_utc": SESSION+"T23:00:00+00:00"}
            (root / f"senal_{SESSION}.json").write_text(json.dumps(changed))
            self.assertIn("Seguimiento prospectivo sin verificar",execute("--seguimiento"))
            (root / f"senal_{SESSION}.json").write_text(json.dumps(signal))
            (root / "senal_2026-12-31.json").write_text(json.dumps(
                {**signal,"signal_date":"2026-12-31","recorded_at_utc":"2026-12-31T23:00:00Z"}))
            result = execute("--seguimiento")
            self.assertIn("Seguimiento prospectivo sin verificar",result)
            self.assertIn("Semáforo **amarillo**",result)
            (root / "senal_2026-12-31.json").unlink()
            (root / RESULTS_V2).write_text("invalido")
            self.assertIn("Seguimiento prospectivo sin verificar",execute("--seguimiento"))

    def test_followup_forbidden_in_production_modes(self):
        for mode in ("--diario","--incidencia"):
            with patch("sys.argv",["informe_diario.py",mode,"--seguimiento"]), \
                 self.assertRaises(SystemExit):
                report.main()

    def test_private_mwr_cli_comparison_and_failure(self):
        import io
        from rentabilidad_mwr import calcular_mwr
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"secret-name.json"
            data = dict(convencion_fechas="inicial_antes_terminal_despues",
                        libro_completo=True,
                        inicio=dict(fecha="2025-01-01",total_eur="0",moneda="EUR",verificado=True),
                        fin_real=dict(fecha="2026-01-01",total_eur="110",moneda="EUR",verificado=True),
                        flujos_externos=[dict(fecha="2025-01-01",importe_eur="100",moneda="EUR",conciliado=True)],
                        referencia=dict(isin="IE000XZSV718",moneda="EUR",tipo="SPYL+efectivo",
                                        fecha_inicio="2025-01-01",fecha_fin="2026-01-01",
                                        terminal_eur="115",metodo="escenario sintético",
                                        mismos_flujos_y_saldo_inicial=True,terminal_documentado=True))
            def execute():
                p.write_text(json.dumps(data))
                with patch("sys.argv",["informe_diario.py","--archivo","--rentabilidad-eur",str(p)]), \
                     patch("sys.stdout",new_callable=io.StringIO) as stdout, \
                     patch.object(report,"archived",side_effect=[(self.multi,self.signal),(None,None)]), \
                     patch("rentabilidad_mwr.calcular_mwr",wraps=calcular_mwr) as spy:
                    report.main()
                    return stdout.getvalue(),spy.call_args_list
            text,calls=execute()
            self.assertEqual(len(calls),2)
            self.assertIs(calls[0].args[2],calls[1].args[2])
            self.assertIn("XIRR anualizado +10.00%",text)
            self.assertIn("XIRR anualizado +15.00%",text)
            self.assertIn("Diferencia real menos referencia: -5.00 pp",text)
            self.assertIn("no valoración actual",text)
            self.assertIn("Terminal hipotético aportado",text)
            self.assertNotIn("secret-name",text)
            data["referencia"]["fecha_fin"]="2026-01-02"
            text,calls=execute()
            self.assertEqual(calls,[])
            self.assertIn("MWR EUR local sin resultado",text)
            self.assertNotIn("XIRR anualizado",text)
            data["referencia"]["fecha_fin"]="2026-01-01"
            data["flujos_externos"][0]["conciliado"]=False
            text,calls=execute()
            self.assertIn("MWR EUR local sin resultado",text)
            self.assertNotIn("secret-name",text)
            self.assertNotIn("XIRR anualizado",text)

    def test_private_mwr_only_archive_and_no_default(self):
        for mode in ("--diario","--incidencia"):
            with patch("sys.argv",["informe_diario.py",mode,"--rentabilidad-eur","fake.json"]), \
                 self.assertRaises(SystemExit):
                report.main()
        with patch("sys.argv",["informe_diario.py","--archivo"]), \
             patch.object(report,"archived",side_effect=[(self.multi,self.signal),(None,None)]), \
             patch.object(report,"private_mwr_lines") as panel:
            report.main()
            panel.assert_not_called()

    def test_rotation_archive_offline_cut_and_abstention(self):
        import io
        import copy
        with tempfile.TemporaryDirectory() as where:
            root = Path(where)
            for row in self.multi["assets"]:
                row["name"] = row["symbol"]
            older = copy.deepcopy(self.multi)
            prior = "2026-12-02"
            older["reference_close_date"] = prior
            for row in older["assets"]:
                row["date"] = prior
            (root / f"clasificacion_{prior}.json").write_text(json.dumps(older))
            current = root / f"clasificacion_{SESSION}.json"
            current.write_text(json.dumps(self.multi))
            (root / "clasificacion_2026-12-04.json").write_text("future corrupt ignored")
            def execute(*extra):
                with patch("sys.argv",["informe_diario.py","--archivo",*extra]), \
                     patch("sys.stdout",new_callable=io.StringIO) as stdout, \
                     patch.object(report,"HISTORY",root), \
                     patch.object(report,"archived",side_effect=[(self.multi,self.signal),(None,None)]), \
                     patch.object(report,"context",side_effect=AssertionError("no network")), \
                     patch("analisis_rotacion.save_json",side_effect=AssertionError("no write")):
                    report.main()
                return stdout.getvalue()
            result = execute("--rotacion")
            self.assertIn("20/20 activos del",result)
            self.assertIn("20/20 comunes",result)
            self.assertIn("2 fotografías hasta el corte",result)
            self.assertIn("no flujos de capital ni señal",result)
            self.assertIn("| Líder |",result)
            self.assertIn("| Rezagado |",result)
            self.assertNotIn("Rotación relativa · fotografías archivadas",execute())
            corrupt = copy.deepcopy(self.multi)
            corrupt["assets"][0]["relative_vs_spy_pp"]["20"] = float("nan")
            current.write_text(json.dumps(corrupt))
            result = execute("--rotacion")
            self.assertIn("Rotación archivada sin verificar",result)
            self.assertIn("Semáforo **amarillo**",result)
            current.write_text(json.dumps(self.multi))
            (root / f"clasificacion_{prior}.json").unlink()
            self.assertIn("Rotación archivada sin verificar",execute("--rotacion"))

    def test_rotation_forbidden_production_modes(self):
        for mode in ("--diario","--incidencia"):
            with patch("sys.argv",["informe_diario.py",mode,"--rotacion"]), \
                 self.assertRaises(SystemExit):
                report.main()

    def test_macro_changes_offline_and_degradation(self):
        import io
        import copy
        older = copy.deepcopy(self.multi)
        prior = "2026-12-02"
        older["reference_close_date"] = prior
        for row in older["assets"]:
            row["date"] = prior
        def point(d,v,age):
            return {"date":d,"value":v,"age_days":age}
        old = {**self.signal,"signal_date":prior,
               "radar_generated_at_utc":"2026-12-03T08:00:00Z",
               "recorded_at_utc":"2026-12-03T08:01:00Z",
               "macro_latest":{
                   "VIXCLS":point(prior,14,1), "DGS10":point(prior,4.0,1),
                   "DFII10":point(prior,2.1,1), "WALCL":point("2026-11-18",123,15),
                   "WTREGEN":point(prior,100,1), "DTWEXBGS":point(prior,125,1),
                   "RRPONTSYD":point(prior,1,1)}}
        now = {**self.signal,"radar_generated_at_utc":"2026-12-04T08:00:00Z",
               "recorded_at_utc":"2026-12-04T08:01:00Z",
               "macro_latest":{
                   "VIXCLS":point(SESSION,16,1), "DGS10":point(prior,4.2,2),
                   "DFII10":point(prior,2.1,2), "WALCL":point(prior,125,2),
                   "WTREGEN":point(prior,100,99), "DTWEXBGS":point("2026-12-01",124,3),
                   "RRPONTSYD":point("2026-12-01",1,3)}}
        def execute(*extra):
            with patch("sys.argv",["informe_diario.py","--archivo",*extra]), \
                 patch.object(report,"archived",side_effect=[(self.multi,now),(older,old)]), \
                 patch("sys.stdout",new_callable=io.StringIO) as stdout, \
                 patch.object(report,"context",side_effect=AssertionError("no red")):
                report.main()
            return stdout.getvalue()
        text = execute("--cambios-macro").split("## Novedades macro")[1]
        for fragment in ("+2 puntos","nueva fecha observada","+0.2 pp",
                         "misma fecha, valor modificado en foto","2 cambios, 1 sin novedad",
                         "anterior: antiguo","actual: incompatible","fecha retrocede","ausente",
                         "fecha fuera del lote nominal H.10"):
            self.assertIn(fragment,text)
        self.assertNotIn("DFII10",text)
        self.assertNotIn("Novedades macro",execute())
        now["radar_generated_at_utc"]="2026-12-04T08:00:00"
        result = execute("--cambios-macro")
        self.assertIn("Cambios macro sin verificar",result)
        self.assertIn("Semáforo **amarillo**",result)

    def test_macro_changes_forbidden_production(self):
        for mode in ("--diario","--incidencia"):
            with patch("sys.argv",["informe_diario.py",mode,"--cambios-macro"]), \
                 self.assertRaises(SystemExit):
                report.main()

    def test_macro_h10_nominal_release_boundary_and_abstention(self):
        import copy
        older = copy.deepcopy(self.multi)
        current = copy.deepcopy(self.multi)
        for obj,day in ((older,"2026-12-31"),(current,"2027-01-04")):
            obj["reference_close_date"] = day
            for row in obj["assets"]:
                row["date"] = day
        old = {**self.signal,"signal_date":"2026-12-31",
               "radar_generated_at_utc":"2027-01-01T18:29:14Z",
               "recorded_at_utc":"2027-01-01T18:29:15Z",
               "macro_latest":{"DTWEXBGS":{"date":"2026-12-24","value":125.3748,"age_days":8}}}
        now = {**self.signal,"signal_date":"2027-01-04",
               "radar_generated_at_utc":"2027-01-04T21:14:59Z",
               "recorded_at_utc":"2027-01-04T21:16:00Z",
               "macro_latest":{"DTWEXBGS":{"date":"2026-12-24","value":125.3748,"age_days":11}}}
        def result():
            return "\n".join(report.macro_changes_lines(current,now,older,old))
        self.assertIn("0 cambios, 1 sin novedad",result())
        self.assertNotIn("| Dólar amplio",result())
        self.assertIn("sin acreditar lote semanal completo",result())
        now["radar_generated_at_utc"]="2027-01-04T21:15:00Z"
        self.assertIn("actual: fecha fuera del lote nominal H.10",result())
        now["macro_latest"]["DTWEXBGS"]={"date":"2026-12-31","value":125.4,"age_days":4}
        self.assertIn("1 cambios, 0 sin novedad",result())
        self.assertIn("nueva fecha observada",result())
        with patch("calendario_h10.expected",side_effect=ValueError("not verified")):
            self.assertIn("calendario H.10 no verificado",result())

    def test_event_replay_archive_cutoff_and_source_escaping(self):
        import io
        from estudio_eventos import medir
        self.multi["generated_at_utc"]="2026-12-04T00:37:01Z"
        self.signal.update(radar_generated_at_utc="2026-12-04T00:37:00Z",
                           recorded_at_utc="2026-12-04T00:37:02Z")
        src = "https://example.test/event?secret=private#token"
        def mark(stamp,value,**kw):
            return dict(dict(hora=stamp,valor=value,serie="SYN",plaza="SYN",
                             moneda="USD",tipo="cierre_diario",fuente=src),**kw)
        data = {"evento":{"hora":"2026-12-02T18:00:00Z","clase":"anuncio_medida","fuente":src},
                "antes":mark("2026-12-01T21:00:00Z",100),
                "despues":mark("2026-12-02T21:00:00Z",110),
                "control_siguiente":mark("2026-12-03T21:00:00Z",99),
                "anterior_ancla":mark("2026-11-30T21:00:00Z",125)}
        def execute(*extra):
            with patch("sys.argv",["informe_diario.py","--archivo",*extra]), \
                 patch.object(report,"archived",side_effect=[(self.multi,self.signal),(None,None)]), \
                 patch.object(Path,"read_text",return_value=json.dumps(data)), \
                 patch("sys.stdout",new_callable=io.StringIO) as stdout, \
                 patch("estudio_eventos.medir",wraps=medir) as spy, \
                 patch.object(report,"context",side_effect=AssertionError("no red")):
                report.main()
                return stdout.getvalue(),spy.call_count
        result,calls = execute("--evento","case.json")
        self.assertEqual(calls,1)
        for frag in ("+10,000 %","-10,000 %","-1,000 %","-20,000 %",
                     "corte UTC conservador 2026-12-04T00:37:00+00:00",
                     "SYN · SYN · USD · cierre_diario","https://example.test/event",
                     "no novedad actual, causalidad, predicción o señal"):
            self.assertIn(frag,result)
        self.assertNotIn("secret=private",result)
        self.assertNotIn("case.json",result)
        self.assertNotIn("Estudio de evento",execute()[0])
        data["control_siguiente"]["hora"]="2026-12-04T00:37:01Z"
        result,calls=execute("--evento","case.json")
        self.assertIn("Estudio de evento local sin verificar",result)
        self.assertIn("Semáforo **amarillo**",result)
        self.assertEqual(calls,0)
        data["control_siguiente"]["hora"]="2026-12-03T21:00:00Z"
        data["despues"]["moneda"]="EUR"
        self.assertIn("Estudio de evento local sin verificar",execute("--evento","case.json")[0])
        data["despues"]["moneda"]="USD"
        self.signal.pop("recorded_at_utc")
        self.assertIn("Estudio de evento local sin verificar",execute("--evento","case.json")[0])

    def test_event_cli_only_archive_one_case(self):
        for args in (["--diario","--evento","case.json"],
                     ["--incidencia","--evento","case.json"],
                     ["--archivo","--evento","a.json","--evento","b.json"]):
            with patch("sys.argv",["informe_diario.py",*args]),self.assertRaises(SystemExit):
                report.main()

    def test_private_thesis_cli_and_future_evidence(self):
        import io
        from ficha_tesis import ficha_id, validar
        data = json.loads(Path(__file__).with_name("ejemplo_ficha_tesis.json").read_text())
        data["revision"] = None
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"secret-name.json"
            def execute(cut="2026-10-05T12:00:00Z"):
                p.write_text(json.dumps(data))
                with patch("sys.argv",["informe_diario.py","--archivo","--tesis",str(p),
                                      "--tesis-as-of",cut]), \
                     patch("sys.stdout",new_callable=io.StringIO) as stdout, \
                     patch.object(report,"archived",side_effect=[(self.multi,self.signal),(None,None)]), \
                     patch("ficha_tesis.validar",wraps=validar) as spy:
                    report.main()
                    self.assertLessEqual(spy.call_count,1)
                    return stdout.getvalue()
            text=execute()
            self.assertIn("Estado de ficha: datos_insuficientes",text)
            self.assertIn("Sin revisión declarada",text)
            self.assertIn(ficha_id(data["ficha"]),text)
            self.assertIn("No es una evaluación histórica",text)
            self.assertIn("Abstención de decisión automática",text)
            self.assertNotIn("secret-name",text)
            data["pruebas"][0]["conocida_en"]="2026-10-06T12:00:00Z"
            data["pruebas"][0]["observacion"]="private-error-value"
            text=execute()
            self.assertIn("Ficha de tesis local sin resultado",text)
            self.assertNotIn("private-error-value",text)
            self.assertNotIn("secret-name",text)
            self.assertIn("Semáforo",text)
            self.assertIn("sin resultado",execute("2099-01-01T00:00:00Z"))
            self.assertIn("sin resultado",execute("2026-10-05T12:00:00"))

    def test_private_thesis_only_explicit_archive(self):
        for args in (["--archivo","--tesis","x"],["--archivo","--tesis-as-of","x"],
                     ["--diario","--tesis","x","--tesis-as-of","x"],
                     ["--incidencia","--tesis","x","--tesis-as-of","x"]):
            with patch("sys.argv",["informe_diario.py",*args]), self.assertRaises(SystemExit):
                report.main()
        with patch("sys.argv",["informe_diario.py","--archivo"]), \
             patch.object(report,"archived",side_effect=[(self.multi,self.signal),(None,None)]), \
             patch.object(report,"private_thesis_lines") as panel:
            report.main()
            panel.assert_not_called()

    def test_analyst_panel_uses_local_register_and_cuts_future(self):
        import io
        from registro_analistas import informe
        base = dict(analista="cava",url="https://youtu.be/example1234?t=10",
                    titulo="Solo metadato",publicado_en="2026-12-03T08:00:00Z",
                    capturado_en="2026-12-03T09:00:00Z",evidencia="solo_metadatos")
        later = dict(base,capturado_en="2026-12-03T11:00:00Z",evidencia="subtitulos_revisados",
                     tesis="Paráfrasis futura",segundo=125)
        dated = dict(base,analista="pizarra",url="https://news.lapizarradeandres.com/p/ejemplo",
                     evidencia="texto_autor_revisado",tesis="Paráfrasis declarada")
        undated = dict(base,url="https://youtu.be/another1234",publicado_en=None,
                       evidencia="subtitulos_revisados",tesis="Tesis no fechada",segundo=10)
        rows=[base,later,dated,undated]
        def execute(cut="2026-12-03T10:00:00Z",enable=True):
            argv=["informe_diario.py","--archivo"]
            if enable: argv += ["--analistas","local.ndjson","--analistas-as-of",cut]
            with patch("sys.argv",argv), \
                 patch.object(report,"archived",side_effect=[(self.multi,self.signal),(None,None)]), \
                 patch.object(Path,"read_text",return_value="\n".join(map(json.dumps,rows))), \
                 patch("sys.stdout",new_callable=io.StringIO) as stdout, \
                 patch("registro_analistas.informe",wraps=informe) as spy, \
                 patch.object(report,"context",side_effect=AssertionError("no red")):
                report.main()
                return stdout.getvalue(),spy.call_count
        result,calls=execute()
        self.assertEqual(calls,1)
        for frag in ("corte explícito UTC 2026-12-03T10:00:00+00:00",
                     "José Luis Cava: solo metadatos",
                     "La Pizarra de Andrés: tesis con evidencia declarada",
                     "Publicaciones fechadas registradas: 2",
                     "Capturas con publicación no verificada: 1",
                     "Paráfrasis declarada","no cuentan como novedad ni tesis"):
            self.assertIn(frag,result)
        for frag in ("Paráfrasis futura","Tesis no fechada","local.ndjson","?t=10"):
            self.assertNotIn(frag,result)
        self.assertIn("Paráfrasis futura",execute("2026-12-03T12:00:00Z")[0])
        self.assertNotIn("Analistas ·",execute(enable=False)[0])
        for cut in ("2099-12-03T10:00:00Z","2026-12-03T10:00:00"):
            result,calls=execute(cut)
            self.assertIn("Registro local de analistas sin verificar",result)
            self.assertIn("Semáforo **amarillo**",result)
            self.assertEqual(calls,0)
        rows.append(dict(base,tesis="No inferir tesis"))
        self.assertIn("Registro local de analistas sin verificar",execute()[0])

    def test_analyst_panel_requires_both_options_and_archive(self):
        for args in (["--archivo","--analistas","local.ndjson"],
                     ["--archivo","--analistas-as-of","2026-12-03T10:00:00Z"],
                     ["--diario","--analistas","local.ndjson","--analistas-as-of","2026-12-03T10:00:00Z"],
                     ["--incidencia","--analistas","local.ndjson","--analistas-as-of","2026-12-03T10:00:00Z"]):
            with patch("sys.argv",["informe_diario.py",*args]),self.assertRaises(SystemExit):
                report.main()

    def test_volatility_terms_archive_exact_date_and_degradation(self):
        import io
        from volatilidad_plazos import comparar_archivos
        files = {"VIX.csv":"DATE,OPEN,HIGH,LOW,CLOSE\n12/03/2026,1,1,1,18.5\n",
                 "VIX3M.csv":"DATE,OPEN,HIGH,LOW,CLOSE\n12/03/2026,1,1,1,20.75\n"}
        def open_file(path,*args,**kwargs):
            if str(path) not in files: raise FileNotFoundError("local-path")
            return io.StringIO(files[str(path)])
        def execute(*extra,same=False):
            with patch("sys.argv",["informe_diario.py","--archivo",*extra]), \
                 patch.object(report,"archived",side_effect=[(self.multi,self.signal),(None,None)]), \
                 patch.object(Path,"samefile",return_value=same), \
                 patch.object(Path,"open",open_file), \
                 patch("sys.stdout",new_callable=io.StringIO) as stdout, \
                 patch("volatilidad_plazos.comparar_archivos",wraps=comparar_archivos) as spy, \
                 patch.object(report,"context",side_effect=AssertionError("no red")):
                report.main()
                return stdout.getvalue(),spy.call_count
        args=("--volatilidad-plazos","VIX.csv","VIX3M.csv")
        result,calls=execute(*args)
        self.assertEqual(calls,1)
        for frag in ("Sesión exacta 2026-12-03","VIX (30 días): 18.5","VIX3M (93 días): 20.75",
                     "2.25 puntos · pendiente ascendente","no futuros VIX","VIXCLS FRED"):
            self.assertIn(frag,result)
        self.assertNotIn("VIX.csv",result)
        self.assertNotIn("Volatilidad por plazos",execute()[0])
        self.assertIn("Volatilidad por plazos local sin verificar",execute(*args,same=True)[0])
        files["VIX3M.csv"]=files["VIX3M.csv"].replace("12/03/2026","12/02/2026")
        result=execute(*args)[0]
        self.assertIn("Volatilidad por plazos local sin verificar",result)
        self.assertIn("Semáforo **amarillo**",result)
        self.assertNotIn("pendiente ascendente",result)
        files.pop("VIX3M.csv")
        self.assertIn("Volatilidad por plazos local sin verificar",execute(*args)[0])

    def test_volatility_terms_options_only_archive_and_one_pair(self):
        for args in (["--diario","--volatilidad-plazos","a","b"],
                     ["--incidencia","--volatilidad-plazos","a","b"],
                     ["--archivo","--volatilidad-plazos","a"],
                     ["--archivo","--volatilidad-plazos","a","b","--volatilidad-plazos","c","d"]):
            with patch("sys.argv",["informe_diario.py",*args]),self.assertRaises(SystemExit):
                report.main()

    def test_anomaly_panel_only_archive_and_independent_abstention(self):
        import io
        for mode in ("--diario","--incidencia"):
            with patch("sys.argv",["informe_diario.py",mode,"--anomalias"]),self.assertRaises(SystemExit):
                report.main()
        def execute(*extra):
            with patch("sys.argv",["informe_diario.py","--archivo",*extra]), \
                 patch.object(report,"archived",side_effect=[(self.multi,self.signal),(None,None)]), \
                 patch("anomalias_relativas.evaluate",side_effect=ValueError("incompatible")) as evaluator, \
                 patch("sys.stdout",new_callable=io.StringIO) as stdout:
                report.main()
                return stdout.getvalue(),evaluator.call_count
        result,calls=execute("--anomalias")
        self.assertEqual(calls,1)
        self.assertIn("Extremos relativos sin verificar",result)
        self.assertIn("Semáforo **amarillo**",result)
        self.assertEqual(execute()[1],0)
