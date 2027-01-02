"""Resumen de mercado del Observatorio. Solo el ZIP validado representa producción."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import actividad_oficial
import opciones
import preapertura
from datetime import date
import json
import math
from pathlib import Path

from contexto_oficial import context
import riesgo_ciber
from universo_radar import ASSETS, WINDOWS


OUT = Path("output")
HISTORY = Path("historico_multiactivo")
SIGNALS = Path("registro_senales")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def fmt(number, decimals=2):
    if number is None:
        return "—"
    return f"{number:+.{decimals}f}".replace(".", ",")


def pair(multi, section, ticker):
    data = multi.get(section, {})
    if data.get("reference_close_date") != multi["reference_close_date"] or data.get("quote_currency") != "USD":
        return {}
    windows = data.get("pairs", {}).get(ticker + "/SPY", {}).get("windows", {})
    valid = {}
    for n, point in windows.items():
        value = point.get("difference_pp")
        if (point.get("status") == "available" and point.get("end_date") == multi["reference_close_date"]
                and type(value) in (int, float) and math.isfinite(value)):
            valid[n] = value
    return valid


def sector_lines(data, reference, group):
    # Reutiliza el contrato de pares del archivo, no altera el diagnóstico.
    from amplitud_etf import INDUSTRY_INSTRUMENTS, SECTOR_INSTRUMENTS
    instruments = SECTOR_INSTRUMENTS if group == "sectors" else INDUSTRY_INSTRUMENTS
    title = "Sectores complementarios" if group == "sectors" else "Industrias complementarias"
    multi = {"reference_close_date": reference, "optional": data}
    values = {symbol: pair(multi, "optional", symbol) for symbol in instruments}
    coverage = sum(str(n) in points for points in values.values() for n in WINDOWS)
    lines = ["", "## "+title+" · consulta aparte del archivo", "",
             f"Cierre de referencia {reference} · {coverage}/{len(instruments)*len(WINDOWS)} ventanas "
             f"comparables · consulta solicitada {data.get('requested_at_utc', 'sin fecha')}.",
             "", "| ETF | 5 sesiones (pp) | 20 sesiones (pp) | 60 sesiones (pp) |",
             "|---|---:|---:|---:|"]
    for s, points in values.items():
        lines.append("| " + " | ".join([s, *(fmt(points.get(str(n))) for n in WINDOWS)]) + " |")
    lines += ["", "USD ajustado Yahoo / SPY; no flujos de capital ni señal. "
              "Las consultas son posteriores a la fotografía; no acredita PIT ni redistribución."]
    return lines


def foreign_accounts_lines(paths, reference):
    """Cuentas extranjeras transcritas localmente, sin consultar red ni autenticar cifras."""
    from finanzas_ia_extranjeras import ISSUERS, analyze
    results, seen, errors = {}, set(), 0
    for path in paths:
        try:
            data = read(path)
            symbol = data["symbol"]
            if symbol not in ISSUERS:
                raise ValueError("Emisor no previsto")
            if symbol in seen:
                results.pop(symbol, None)
                raise ValueError("Entrada duplicada")
            seen.add(symbol)
            results[symbol] = analyze(data, date.fromisoformat(reference))
        except (ValueError, KeyError, TypeError, ArithmeticError, OSError, AttributeError):
            errors += 1
    lines = ["", "## Cuentas extranjeras · transcripción manual local", "",
             f"Referencia del archivo {reference} · {len(results)}/{len(ISSUERS)} emisores compatibles.",
             "", "| Emisor | Fin 9M | Base | Moneda (millones) | CFO LTM | PPE bruta LTM | FCF proxy LTM |",
             "|---|---|---|---|---:|---:|---:|"]
    for symbol in sorted(ISSUERS):
        r = results.get(symbol)
        if r is None:
            lines.append(f"| {symbol} | — | — | — | — | — | — |")
            continue
        lines.append("| " + " | ".join([symbol, r["period_end"], r["accounting"],
                     r["currency"], r["cfo"], r["capex_gross_ppe"], r["fcf_proxy"]]) + " |")
    for symbol, r in sorted(results.items()):
        sources = list(dict.fromkeys((x["source"], x["form"], x["filed"]) for x in r["inputs"]))
        lines.append(f"- {symbol}: " + "; ".join(f"[{form} presentado {day}]({source})"
                                                for source, form, day in sources))
    if errors:
        lines.append(f"- {errors} entrada(s) local(es) no verificables o duplicadas; sin datos imputados.")
    lines.append("Datos transcritos manualmente, no autenticados por la URL ni una consulta viva. "
                 "Disponibilidad conservadora: fecha SEC anterior al cierre de referencia. "
                 "FCF proxy = CFO menos pagos brutos de PPE; excluye intangibles, disposiciones, "
                 "subvenciones y leases. No equivale al FCF del emisor. "
                 "No comparar monedas, sin FX, múltiplos, FCF por acción o señal.")
    return lines


def earnings_agenda(path=None):
    """Consulta opcional de calendario IR, con respaldo ASML manual si procede."""
    from calendario_resultados_ia import run
    from datetime import datetime, timezone
    evidence = None
    if path:
        try:
            evidence = read(path)
        except (OSError, ValueError):
            evidence = {}
    return run(datetime.now(timezone.utc), evidence=evidence)


def earnings_agenda_lines(data):
    labels = {"earnings_conference": "Conferencia de resultados",
              "quarterly_and_full_year_results_date": "Fecha de resultados trimestrales y anuales"}
    modes = {"direct_ir": "IR directa", "manual_ir_evidence": "evidencia manual IR"}
    lines = ["", "## Agenda de resultados ASML/TSMC · consulta aparte del cierre", "",
             f"{data['scope']} · {data['coverage']}/{data['expected']} eventos programados "
             f"· consulta UTC {data['requested_utc']}.", "",
             "| Emisor | Evento previsto | Fecha | Hora UTC | Hora Madrid | Evidencia |",
             "|---|---|---|---|---|---|"]
    for row in data["events"]:
        lines.append("| " + " | ".join([row["symbol"], labels[row["event_type"]],
                     row["date_announced"], row["scheduled_utc"] or "Sin hora",
                     row["scheduled_madrid"] or "Sin hora",
                     modes[row["capture_mode"]]]) + " |")
    for symbol, source in sorted(data["sources"].items()):
        status = source["status"]
        if status in modes:
            lines.append(f"- {symbol}: [{modes[status]}]({source['source']}) · captura UTC "
                         f"{source['captured_utc']}.")
        else:
            lines.append(f"- {symbol}: [fuente IR]({source['source']}) sin programación verificable.")
    lines.append("Agenda programada, no resultados publicados. La hora de conferencia TSM "
                 "no es hora de publicación; ASML solo fecha. Evidencia manual no equivale "
                 "a consulta directa, ni se renueva automáticamente.")
    return lines


def private_groups_lines(raw, base, session):
    """Exposición directa sobre los pesos del panel ya calculados, sin revalorar."""
    from grupos_cartera_eur import Clasificacion, TIPOS, agrupar_concentracion
    expected = base["cobertura"]["estado_por_isin"]
    mapping = {}
    if isinstance(raw, dict):
        for isin in expected:
            if isin not in raw:
                continue
            try:
                row = raw[isin]
                c = Clasificacion(row["tipo"], row["grupo"], row["fuente"],
                                  date.fromisoformat(row["disponible_desde"]),
                                  row.get("nota_indirecta", ""))
                if (c.tipo in TIPOS and isinstance(c.grupo, str) and c.grupo.strip()
                        and isinstance(c.fuente, str) and c.fuente.strip()
                        and isinstance(c.nota_indirecta, str)):
                    mapping[isin] = c
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
    r = agrupar_concentracion(base, mapping, sesion=session)
    cov = r["cobertura_marcas"]
    labels = {"ausente":"ausente", "estimado":"estimado",
              "confirmado_por_llamante":"confirmado por llamante"}
    lines = ["", "### Exposición directa por actividad o mandato · local",
             f"Clasificación documentada {r['clasificados']}/{r['esperados']} instrumentos "
             f"· marcas {cov['marcas_presentes']}/{cov['marcas_esperadas']} "
             f"· efectivo {labels[r['estado_efectivo']]}."]
    if r["grupos"] is None:
        lines.append("Sin porcentajes de exposición: marcas incompletas.")
    else:
        lines.append(f"Peso clasificado sobre invertido: {r['peso_clasificado_invertido']:.2%}.")
        if r["peso_clasificado_total"] is not None:
            lines.append(f"Peso clasificado sobre patrimonio total: {r['peso_clasificado_total']:.2%} "
                         f"· caja separada {r['peso_efectivo']:.2%}.")
        else:
            lines.append("Sin efectivo: no se calcula el peso sobre patrimonio total.")
        lines.extend(["", "| Tipo / grupo documentado | Posiciones | Peso invertido | Peso total |",
                      "|---|---:|---:|---:|"])
        for f in sorted(r["grupos"], key=lambda f: (-f["peso_invertido"], f["tipo"], f["grupo"])):
            key = (f["tipo"] + " / " + f["grupo"]).replace("|", r"\|").replace("\n", " ").replace("\r", " ")
            total = "—" if f["peso_total"] is None else f"{f['peso_total']:.2%}"
            lines.append(f"| {key} | {f['posiciones']} | {f['peso_invertido']:.2%} | {total} |")
    lines.append("Clasificaciones declaradas por llamante, no GICS; desconocidos conservados, "
                 "sin look-through, sector económico del fondo, apalancamiento ni exposición indirecta.")
    return lines


def private_scenario_lines(data, expected, positions, session, cash_args):
    """Escenario explícito local; no genera shocks ni interpreta exposiciones."""
    from decimal import Decimal
    from escenario_cartera_eur import escenario_activos, escenario_grupos
    from grupos_cartera_eur import Clasificacion

    def shock(x):
        if not isinstance(x, str):
            raise ValueError("Shock decimal como texto requerido")
        return Decimal(x)

    mode = data["modo"]
    if mode == "activo":
        shocks = {isin: shock(v) for isin, v in data["shocks"].items()}
        r = escenario_activos(expected, positions, shocks, sesion=session, **cash_args)
    elif mode == "grupo":
        mapping = {}
        for isin, row in data["clasificaciones"].items():
            if isin not in expected:
                raise ValueError("Clasificación ajena")
            mapping[isin] = Clasificacion(row["tipo"], row["grupo"], row["fuente"],
                                          date.fromisoformat(row["disponible_desde"]),
                                          row.get("nota_indirecta", ""))
        shocks = {}
        for row in data["shocks"]:
            key = row["tipo"], row["grupo"]
            if key in shocks:
                raise ValueError("Shock duplicado")
            shocks[key] = shock(row["shock"])
        r = escenario_grupos(expected, positions, mapping, shocks, sesion=session, **cash_args)
    else:
        raise ValueError("Modo de escenario no previsto")

    labels = {"ausente":"ausente", "estimado":"estimado",
              "confirmado_por_llamante":"confirmado por llamante"}
    cov = r["cobertura_marcas"]
    lines = ["", "### Escenario estático hipotético · no predicción",
             f"Modo {mode} · cobertura {cov['marcas_presentes']}/{cov['marcas_esperadas']} marcas "
             f"· caja fija, efectivo {labels[r['estado_efectivo']]}."]
    if r["estado"] == "abstencion":
        reasons = {"marcas_incompletas":"marcas incompletas",
                   "clasificacion_incompleta":"clasificación de grupos incompleta",
                   "shocks_incompletos":"faltan shocks explícitos"}
        lines.append("Sin resultado de escenario: " + reasons[r["motivo"]] + ".")
        if r["faltan_shocks"]:
            lines.append(f"Shocks ausentes: {len(r['faltan_shocks'])}.")
    else:
        lines.append(f"Pérdida firmada hipotética: {r['perdida_eur']:+.2f} EUR "
                     f"· {r['perdida_pct_invertido']:+.2f}% del invertido.")
        if r["perdida_pct_total"] is not None:
            lines.append(f"Sobre total con caja fija: {r['perdida_pct_total']:+.2f}% "
                         f"· patrimonio hipotético {r['total_final_eur']:.2f} EUR.")
        else:
            lines.append("Sin efectivo: no se calcula pérdida sobre patrimonio total.")
        lines.extend(["", "| Instrumento/grupo directo | Shock EUR | Contribución pérdida EUR |",
                      "|---|---:|---:|"])
        for f in sorted(r["contribuciones"], key=lambda f: (-f["perdida_eur"], f["clave"])):
            key = " / ".join(f["clave"]) if isinstance(f["clave"], tuple) else f["clave"]
            key = key.replace("|", r"\|").replace("\n", " ").replace("\r", " ")
            lines.append(f"| {key} | {f['shock']:+.2%} | {f['perdida_eur']:+.2f} |")
        lines.append("Pérdida positiva; compensación negativa. Se suma sin redondear "
                     "filas individualmente; el redondeo mostrado puede diferir en céntimos.")
    lines.append("Supuestos explícitos, no probabilidades, correlaciones, horizonte, "
                 "look-through, sensibilidad de derivados ni señal de inversión.")
    return lines


def private_thesis_lines(path, as_of, archive_session):
    """Lectura local de una ficha ajena al cierre archivado, sin generar señales."""
    from datetime import datetime, timezone
    from ficha_tesis import validar
    from estudio_eventos import instante

    def unique_keys(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError("Clave duplicada")
            out[k] = v
        return out

    try:
        cut = instante(as_of)
        if cut > datetime.now(timezone.utc):
            raise ValueError("Corte futuro")
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
        if set(data) != {"ficha", "pruebas", "revision"} or not isinstance(data["pruebas"], list):
            raise ValueError("Entrada no válida")
        out = validar(**data, ahora=cut)
        f, rev = data["ficha"], data["revision"]
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ArithmeticError):
        return ["", "Ficha de tesis local sin resultado; entrada o corte incompatible. "
                "Abstención: no se genera señal ni orden."]
    lines = ["", "## Ficha de tesis local · revisión separada del archivo",
             f"Cierre archivado: {archive_session} · corte declarado de ficha: {cut.isoformat()} UTC.",
             "No es una evaluación histórica del cierre archivado; no se verifica la fecha de publicación.",
             f"ID: {out['id']} · huella de ficha: {out['version_sha256']}.",
             f"Instrumento: {f['instrumento']} · carril: {f['carril']}.",
             f"Redactada: {instante(f['redactada_en']).isoformat()} · "
             f"vence: {instante(f['vence_en']).isoformat()} UTC.",
             f"- Tesis: {f['tesis']}",
             f"- Contraargumento: {f['contraargumento']}",
             f"- Confirmación: {f['confirmacion']}",
             f"- Invalidación: {f['invalidacion']}",
             f"- Concentración a revisar: {f['factor_concentracion']}",
             "Evidencia declarada conocida al redactar:"]
    for e in data["pruebas"]:
        lines.append(f"- {instante(e['conocida_en']).isoformat()} UTC · {e['observacion']} · {e['fuente']}")
    if not data["pruebas"]:
        lines.append("- Sin evidencia declarada.")
    if rev is None:
        lines.append("Sin revisión declarada; calidad de precio y exposición desconocidas.")
    else:
        lines.extend([f"Revisión declarada: {instante(rev['revisada_en']).isoformat()} UTC · {rev['fuente']}",
                      f"Confirmación {rev['confirmada']} · invalidación {rev['invalidada']} · "
                      f"concentración {rev['concentracion']} · calidad de precio {rev['calidad_precio']}.",
                      f"Motivo: {rev['motivo']}"])
    lines.extend([f"Estado de ficha: {out['estado']}.",
                  "Abstención de decisión automática: no se asigna puntuación, probabilidad, señal validada ni orden. "
                  "Coherencia estructural y temporal, no veracidad independiente ni certificación de publicación."])
    return lines


def private_mwr_lines(path):
    """Compara dos terminales documentados por el llamante, sin re-simular SPYL."""
    from decimal import Decimal
    from rentabilidad_mwr import Saldo, FlujoExterno, calcular_mwr
    from benchmark_spyl_eur import SPYL, PRIMERA_SESION

    def unique_keys(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError("Clave duplicada")
            out[k] = v
        return out

    def decimal(x):
        if not isinstance(x, str):
            raise ValueError("Decimal como texto requerido")
        return Decimal(x)

    def saldo(row):
        return Saldo(date.fromisoformat(row["fecha"]), decimal(row["total_eur"]),
                     row["moneda"], row["verificado"])

    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    if data["convencion_fechas"] != "inicial_antes_terminal_despues":
        raise ValueError("Convención contable no verificada")
    start, end = saldo(data["inicio"]), saldo(data["fin_real"])
    flows = tuple(FlujoExterno(date.fromisoformat(f["fecha"]), decimal(f["importe_eur"]),
                               f["moneda"], f["conciliado"]) for f in data["flujos_externos"])
    ref = data["referencia"]
    if (ref["isin"] != SPYL or ref["moneda"] != "EUR"
            or ref["tipo"] != "SPYL+efectivo" or start.fecha < PRIMERA_SESION
            or date.fromisoformat(ref["fecha_inicio"]) != start.fecha
            or date.fromisoformat(ref["fecha_fin"]) != end.fecha
            or ref["mismos_flujos_y_saldo_inicial"] is not True
            or ref["terminal_documentado"] is not True
            or not isinstance(ref["metodo"], str) or not ref["metodo"].strip()
            or "\n" in ref["metodo"] or "\r" in ref["metodo"]):
        raise ValueError("Referencia hipotética no comparable")
    hypothetical = Saldo(end.fecha, decimal(ref["terminal_eur"]), "EUR", True)
    real = calcular_mwr(start, end, flows, libro_completo=data["libro_completo"])
    passive = calcular_mwr(start, hypothetical, flows, libro_completo=data["libro_completo"])
    return ["", "## MWR EUR · corte histórico privado (no valoración actual)",
            f"Período contable {start.fecha} a {end.fecha} · {len(flows)} flujos externos "
            f"en {len({f.fecha for f in flows})} fechas · neto "
            f"{sum((f.importe for f in flows), Decimal(0)):.2f} EUR.",
            f"Patrimonio real documental final: {end.total:.2f} EUR · XIRR anualizado {real:+.2%}.",
            f"SPYL + efectivo hipotético final: {hypothetical.total:.2f} EUR · "
            f"XIRR anualizado {passive:+.2%}.",
            f"Diferencia real menos referencia: {(real-passive)*100:+.2f} pp.",
            f"Método hipotético declarado por llamante: {ref['metodo']}.",
            "Misma lista conciliada de flujos y saldo inicial para ambos XIRR ACT/365. "
            "Terminal hipotético aportado, no re-simulado ni verificado de forma independiente. "
            "No TWR, riesgo ajustado, fiscalidad ni rentabilidad actual."]


def private_portfolio_lines(path):
    """Entrada local explícita, no se escribe ni consulta al proveedor."""
    from decimal import Decimal
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from cobertura_cartera_eur import MarcaEUR
    from concentracion_cartera_eur import PosicionEUR, concentracion

    def unique_keys(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError("Clave duplicada")
            out[k] = v
        return out

    def decimal(x):
        if not isinstance(x, str):
            raise ValueError("Decimal como texto requerido")
        return Decimal(x)

    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    session = date.fromisoformat(data["sesion"])
    expected = data["esperados"]
    def parse_positions(rows):
        positions, stamps = [], {}
        for row in rows:
            mark = MarcaEUR(row["isin"], row["mic"], row["moneda"],
                            date.fromisoformat(row["sesion"]), row["tipo"])
            positions.append(PosicionEUR(mark, decimal(row["cantidad"]), decimal(row["precio"])))
            stamp = row.get("instante")
            if stamp is not None:
                timestamp = datetime.fromisoformat(stamp)
                if timestamp.utcoffset() is None or timestamp.date() != mark.sesion:
                    raise ValueError("Instante de marca sin zona o fecha incompatible")
                stamps[mark.isin] = timestamp.astimezone(ZoneInfo("Europe/Madrid"))
        return positions, stamps

    positions, stamps = parse_positions(data["posiciones"])
    cash = data.get("efectivo")
    if cash is not None and (cash["moneda"] != "EUR" or date.fromisoformat(cash["sesion"]) != session
                             or type(cash["confirmado"]) is not bool):
        raise ValueError("Efectivo sin moneda, sesión o estado compatible")
    cash_args = dict(efectivo=None if cash is None else decimal(cash["importe"]),
                     efectivo_confirmado=False if cash is None else cash["confirmado"])
    pnl = None
    if "costes_fifo" in data:
        from no_realizado_cartera_eur import CosteFIFO, no_realizado
        costes = {}
        raw = data["costes_fifo"]
        if isinstance(raw, dict):
            for isin in expected:
                if isin not in raw:
                    continue
                try:
                    c = raw[isin]
                    if c["instrumento"] != isin:
                        continue
                    costes[isin] = CosteFIFO(
                        dict(instrumento=isin, cantidad_restante=decimal(c["cantidad_restante"]),
                             coste_restante_eur=decimal(c["coste_restante_eur"])),
                        date.fromisoformat(c["fecha_corte"]))
                except (ValueError, KeyError, TypeError, ArithmeticError, AttributeError):
                    continue
        pnl = no_realizado(expected, positions, costes, sesion=session, **cash_args)
        r = pnl["concentracion_base"]
    else:
        r = concentracion(expected, positions, sesion=session, **cash_args)
    control = r["cobertura"]
    states = control["estado_por_isin"]
    valid = {i: x for i, x in states.items() if x in {"cierre", "ultima_operacion"}}
    times = [stamps[i] for i in valid if i in stamps]
    lines = ["", "## Cartera EUR · entrada privada local, aparte del archivo", "",
             f"Sesión declarada {session} · {len(valid)}/{control['marcas_esperadas']} marcas compatibles "
             f"· cierres {sum(x=='cierre' for x in valid.values())} · últimas operaciones "
             f"{sum(x=='ultima_operacion' for x in valid.values())}."]
    if times:
        lines.append(f"Intervalo de marcas con hora, Madrid: {min(times).isoformat()} a "
                     f"{max(times).isoformat()} ({len(times)}/{len(valid)} con hora documentada).")
    else:
        lines.append("Intervalo horario de marcas no documentado.")
    cash_labels = {"ausente":"ausente", "estimado":"estimado",
                   "confirmado_por_llamante":"confirmado por llamante"}
    lines.append("Efectivo: " + cash_labels[r["estado_efectivo"]] + ".")
    if r["estado"] == "parcial":
        lines.append("Cobertura parcial: sin patrimonio total ni concentración; subtotal observado "
                     f"{r['subtotal_observado_eur']:.2f} EUR.")
    else:
        lines.append(f"Invertido indicativo: {r['invertido_eur']:.2f} EUR.")
        if r["total_eur"] is not None:
            lines.append(f"Total indicativo con efectivo: {r['total_eur']:.2f} EUR "
                         f"· peso efectivo {r['peso_efectivo']:.2%}.")
        for label, metrics in (("Invertido", r["concentracion_invertido"]),
                               ("Total con efectivo", r["concentracion_total"])):
            if metrics:
                lines.append(f"- {label}: top 1/3/5 por nominal "
                             f"{metrics['top1']:.2%} / {metrics['top3']:.2%} / "
                             f"{metrics['top5']:.2%}; HHI activos {metrics['hhi_activos']:.4f}.")
        if r["hhi_total_incluido_efectivo"] is not None:
            lines.append(f"- HHI total incluidos activos y caja: {r['hhi_total_incluido_efectivo']:.4f}.")
    if pnl is not None:
        lines.append(f"P/L no realizado frente a coste FIFO documental: "
                     f"{pnl['pares_comparables']}/{pnl['pares_esperados']} pares compatibles.")
        if pnl["total"] is not None:
            total = pnl["total"]
            lines.append(f"Coste restante: {total['coste_eur']:.2f} EUR · "
                         f"no realizado indicativo: {total['no_realizado_eur']:+.2f} EUR.")
        else:
            lines.append("Sin P/L total de cartera por coste o marca incompletos.")
            subtotal = pnl["subtotal_comparable"]
            if subtotal is not None:
                lines.append(f"Solo subconjunto comparable: coste {subtotal['coste_eur']:.2f} EUR "
                             f"· no realizado indicativo {subtotal['no_realizado_eur']:+.2f} EUR.")
        lines.extend(["", "Detalle por ISIN (orden ascendente; EUR, no rentabilidad):",
                      "| ISIN | Valor nominal EUR | Coste FIFO EUR | Latente EUR | Estado |",
                      "|---|---:|---:|---:|---|"])
        for f in pnl["por_isin"]:
            if f["estado"] == "comparable":
                lines.append(f"| {f['isin']} | {f['valor_eur']:.2f} | {f['coste_eur']:.2f} | "
                             f"{f['no_realizado_eur']:+.2f} | comparable |")
            else:
                status = f["estado"]
                if status == "marca_no_valida":
                    status += " (" + f["marca"] + ")"
                lines.append(f"| {f['isin']} | — | — | — | {status} |")
        lines.append("Importes redondeados por fila; agregados calculados antes de redondear. "
                     "Una raya no representa cero.")
        fechas = sorted({f["fecha_corte_coste"] for f in pnl["por_isin"]
                         if f["estado"] == "comparable"})
        if fechas:
            lines.append("Cortes de coste de pares comparables: " + ", ".join(fechas) + ".")
        lines.append("Igual cantidad no acredita vigencia del coste ante operaciones posteriores "
                     "no reportadas; no fiscalidad.")
    if "clasificaciones" in data:
        try:
            lines.extend(private_groups_lines(data["clasificaciones"], r, session))
        except (ValueError, KeyError, TypeError, ArithmeticError, AttributeError):
            lines.extend(["", "Exposición directa local sin verificar; entrada incompatible."])
    if "escenario" in data:
        try:
            lines.extend(private_scenario_lines(data["escenario"], expected, positions, session, cash_args))
        except (ValueError, KeyError, TypeError, ArithmeticError, AttributeError):
            lines.extend(["", "Escenario estático local sin resultado; entrada incompatible."])
    if "corte_previo" in data:
        try:
            from cambio_valoracion_eur import _atribuir_con_fin_validado
            prev = data["corte_previo"]
            prior_session = date.fromisoformat(prev["sesion"])
            if prev["esperados"] != expected:
                raise ValueError("Universo de comparación distinto")
            prior_positions, _ = parse_positions(prev["posiciones"])
            change = _atribuir_con_fin_validado(
                expected, prior_positions, positions, sesion_inicio=prior_session,
                sesion_fin=session, cobertura_fin=control)
            lines.extend(["", f"## Cambio de valoración indicativo · {prior_session} a {session}",
                          f"{change['pares_comparables']}/{change['pares_esperados']} pares compatibles."])
            total = change["cambio_total_invertido_eur"]
            subtotal = change["cambio_subconjunto_comparable_eur"]
            if total is not None:
                lines.append(f"Cambio total invertido: {total:+.2f} EUR.")
            else:
                lines.append("Sin cambio total invertido por pares incompletos.")
                if subtotal is not None:
                    lines.append(f"Solo subconjunto comparable: {subtotal:+.2f} EUR.")
            for f in change["contribuciones"]:
                value = f["cambio_eur"]
                label = (f"{value:+.2f} EUR" if value is not None else f["estado"])
                lines.append(f"- {f['isin']}: {label}.")
            lines.append(change["alcance"])
        except (ValueError, KeyError, TypeError, ArithmeticError, AttributeError):
            lines.extend(["", "Cambio de valoración local sin resultado; entrada incompatible."])
    lines.append("Marcas y saldo declarados por llamante; no verifica bróker, simultaneidad, "
                 "flujos, rentabilidad, TWR/MWR, ni exposición indirecta.")
    return lines


def active(signal):
    return {r["signal"]: r["detail"] for r in signal["signals"] if r["risk"]}


def report(multi, signal, previous=None, evaluation=None):
    session = multi["reference_close_date"]
    rows = {r["symbol"]: r for r in multi["assets"]}
    risk = signal["risk_assessment"]
    if (signal["signal_date"] != session or multi["benchmark"] != "SPY"
            or set(rows) != set(ASSETS) or len(multi["assets"]) != len(ASSETS)
            or multi["coverage"] != {"valid": len(ASSETS), "expected": len(ASSETS)}
            or any(r["date"] != session for r in rows.values())
            or risk["available_signals"] != 6 or risk["traffic_light"] == "sin_datos"):
        raise ValueError("Se necesita una sesión común completa")
    flags = active(signal)
    lines = [f"# Observatorio 6+1 · Cierre de Nueva York del {session}", "",
             f"Semáforo **{risk['traffic_light']}** · {len(flags)}/6 señales adversas · "
             f"{len(rows)}/{len(ASSETS)} referencias.", ""]
    lines.extend(["- " + detail.replace(": ", " · ") for detail in flags.values()] or ["Sin alertas en ese cierre según estos umbrales."])
    lines.extend(["", "**Alcance del cierre.** Las seis señales no cubren noticias posteriores, "
                  "conflictos ni la próxima apertura. Consultar por separado los avisos extraordinarios."])
    if previous and previous["signal_date"] < session:
        old = active(previous)
        lines.extend(["", f"## Cambios desde la fotografía del {previous['signal_date']}", ""])
        for key in sorted(flags.keys() - old.keys()):
            lines.append(f"- Se activa la alerta «{flags[key]}».".replace(": ", " · "))
        for key in sorted(old.keys() - flags.keys()):
            lines.append(f"- Deja de activarse la alerta «{old[key]}».".replace(": ", " · "))
        if old.keys() == flags.keys():
            lines.append("No han cambiado las alertas activas.")
        lines.extend(["", "Entre ambas fotografías puede haber sesiones sin registro."])

    lines.extend(["", "## Fortaleza frente a SPY", "",
                  "| Referencia | 5 sesiones | 20 sesiones | 60 sesiones |",
                  "|---|---:|---:|---:|"])
    values = {s: rows[s]["relative_vs_spy_pp"] for s in ("QQQ", "SMH", "XLF", "CIBR", "GLD", "BTC-USD")}
    for s in ("RSP", "SOXX", "EWJ", "INDA"):
        section = "supplemental_etf_" + ("asia" if s in ("EWJ", "INDA") else "breadth")
        values[s] = pair(multi, section, s)
    for symbol in ("RSP", "QQQ", "SMH", "SOXX", "XLF", "CIBR", "GLD", "BTC-USD", "EWJ", "INDA"):
        cells = [fmt(values[symbol].get(str(n))) for n in WINDOWS]
        lines.append("| " + " | ".join([symbol, *cells]) + " |")
    lines.extend(["", "Diferencia en puntos porcentuales sobre precios ajustados de Yahoo. "
                  "Una raya indica falta de datos comparables. Los ETF de Asia cotizan en EE. UU. "
                  "El día UTC de BTC termina después del cierre bursátil de la misma fecha.", ""])
    for symbol, points in values.items():
        short, medium = points.get("5"), points.get("20")
        if short is not None and medium is not None and short * medium < 0:
            verb, other = ("supera a", "queda por debajo de") if short > 0 else ("queda por debajo de", "supera a")
            lines.append(f"- {symbol} {verb} SPY a 5 sesiones y {other} SPY a 20.")

    lines.extend(riesgo_ciber.archived_lines(rows))
    lines.extend(["", "## Riesgo y liquidez observados", ""])
    for key, name, unit in (("VIXCLS", "VIX", "puntos"), ("BAMLH0A0HYM2", "Diferencial de alto rendimiento", "pp"),
                            ("WALCL", "Activos de la Fed", "millones USD"),
                            ("DFII10", "Tipo real de EE. UU. a 10 años", "%"), ("DTWEXBGS", "Dólar amplio", "puntos")):
        point = signal.get("macro_latest", {}).get(key)
        if point:
            value = f"{point['value']:.2f}".replace(".", ",")
            delta = riesgo_ciber.difference(point["value"], point.get("previous_value"))
            note = ""
            if delta is not None and key in ("WALCL", "VIXCLS", "BAMLH0A0HYM2"):
                note = f" · cambio frente a la observación anterior {fmt(delta)} {unit}"
            lines.append(f"- {name} · {value} {unit} · {point['date']}{note}")
    proxy = signal.get("liquidity_proxy") or {}
    if proxy.get("available"):
        change = fmt(proxy["change_4_weekly_observations_usd_billions"], 3)
        lines.append(f"- Liquidez estimada de la Fed · {change} miles de millones USD en cuatro "
                     f"intervalos semanales · {proxy['date']}")
    lines.extend(["", "Fechas de observación de FRED. Los datos pueden publicarse después y revisarse."])
    if evaluation and evaluation.get("evaluation_version") == 2 and evaluation["latest_signal_date"] == session:
        counts = evaluation["by_horizon"]
        lines.extend(["", "## Seguimiento de señales", "",
                      f"Evaluaciones a 5, 10 y 20 sesiones desde el primer cierre posterior al registro "
                      f"· {counts['5']}, {counts['10']} y {counts['20']}. "
                      f"Pendientes de vencimiento · {evaluation['pending']}. "
                      f"Con precios incompletos · {len(evaluation['missing_price_windows'])}."])
    lines.extend(["", "Diagnóstico descriptivo. Las ventanas se solapan y el color no estima una probabilidad."])
    return lines


def seguimiento_lines(multi, signal):
    """Cobertura v2 archivada, no evaluación de eficacia ni inmutabilidad histórica."""
    import hashlib
    from auditar_registro_senales import auditar

    lines = ["", "## Seguimiento prospectivo del registro local · 5 sesiones", ""]
    try:
        audit = auditar(SIGNALS, horizonte=5, version=2, sesiones=True)
        latest = audit["ultima_fotografia"]
        session = multi["reference_close_date"]
        if not audit["ok"] or latest["fecha"] != session or signal["signal_date"] != session:
            raise ValueError("Registro no concordante")
        raw = (SIGNALS / f"senal_{session}.json").read_bytes()
        if hashlib.sha256(raw).hexdigest() != latest["sha256"] or json.loads(raw) != signal:
            raise ValueError("Fotografía no concordante")
        coverage = audit["cobertura_semaforo"]
        lines += [f"Fotografías {audit['primera_fotografia']} a {session} · última registrada UTC "
                  f"{latest['registro_utc']} · {audit['fotografias']} fotografías / "
                  f"{audit['resultados']} resultados v2 (5, 10 y 20 sesiones).",
                  ]
        sessions = audit["cobertura_sesiones"]
        if sessions["estado"] == "disponible":
            lines += [f"Sesiones SPY/NYSE Arca con fecha registrada: "
                      f"{sessions['sesiones_con_foto']}/{sessions['sesiones_esperadas']} ("
                      f"{sessions['desde']} a {sessions['hasta']}).",
                      f"Ausentes: {sessions['sesiones_ausentes_count']} · " + (", ".join(sessions["sesiones_ausentes"]) or "ninguna") + ".",
                      f"Fotos fuera de calendario: {sessions['fotos_fuera_calendario_count']} · " + (", ".join(sessions["fotos_fuera_calendario"]) or "ninguna") + ".",
                      sessions["alcance"]]
        else:
            lines.append("Cobertura de sesiones no verificable: calendario no acreditado para "
                         + ", ".join(map(str,sessions["anios_sin_calendario"])) + ".")
        lines += ["", "| Color | Fotografías | Con resultado a 5 | Sin resultado a 5 |",
                  "|---|---:|---:|---:|"]
        for color in ("verde", "amarillo", "rojo", "sin_datos", "no_clasificado"):
            row = coverage["por_color"].get(color, {})
            lines.append(f"| {color} | {row.get('fotografias', 0)} | "
                         f"{row.get('con_resultado', 0)} | {row.get('sin_resultado', 0)} |")
        lines += ["", f"Ventanas distintas: {coverage['ventanas_distintas']} · "
                  f"resultados adicionales en ventanas repetidas: "
                  f"{coverage['resultados_en_ventana_repetida_adicionales']} · "
                  f"grupos de ventanas solapadas: {coverage['grupos_de_ventanas_solapadas']}.",
                  coverage["alcance"],
                  "Auditoría de vínculo y fechas local; sin copia anterior no acredita inmutabilidad. "
                  "No recalcula retornos ni prueba ejecución o señal."]
    except (ValueError, KeyError, TypeError, OSError, AttributeError):
        return ["", "Seguimiento prospectivo sin verificar: registro ausente, incoherente "
                    "o no concordante con la última fotografía completa."]
    return lines


# Identidades/unidades FRED usadas por radar.py; no son metadatos de publicación.
# WTREGEN es media semanal, no saldo diario del Tesoro.
MACRO_CHANGES = {
    "WALCL": ("Activos Fed", "millones USD", "millones USD", 14),
    "WTREGEN": ("TGA media semanal", "millones USD", "millones USD", 14),
    "RRPONTSYD": ("ON RRP", "miles de millones USD", "miles de millones USD", 7),
    "VIXCLS": ("VIX", "puntos", "puntos", 7),
    "BAMLH0A0HYM2": ("Diferencial HY", "%", "pp", 7),
    "DGS10": ("Tipo nominal 10 años", "%", "pp", 7),
    "DFII10": ("Tipo real 10 años", "%", "pp", 7),
    "DTWEXBGS": ("Dólar amplio (ene-2006=100)", "puntos", "puntos", None),
}


def macro_changes_lines(multi, signal, previous_multi, previous):
    """Compara observaciones registradas, no fecha de publicación ni flujo."""
    from datetime import datetime, timezone
    from decimal import Decimal
    from calendario_h10 import SERIES as H10_SERIES, expected as h10_expected
    lines = ["", "## Novedades macro entre fotografías archivadas", ""]
    try:
        def stamps(photo, expected):
            day = date.fromisoformat(photo["signal_date"])
            generated = datetime.fromisoformat(photo["radar_generated_at_utc"])
            registered = datetime.fromisoformat(photo["recorded_at_utc"])
            if (day.isoformat() != expected or day.isoformat() != photo["signal_date"]
                    or generated.utcoffset() != timezone.utc.utcoffset(generated)
                    or registered.utcoffset() != timezone.utc.utcoffset(registered)
                    or not day <= generated.date() or generated > registered):
                raise ValueError("Fechas de captura incompatibles")
            return day, generated, registered

        current_day, current_at, current_record = stamps(signal, multi["reference_close_date"])
        previous_day, previous_at, previous_record = stamps(previous, previous_multi["reference_close_date"])
        if (previous_day >= current_day or previous_at >= current_at or previous_record >= current_record
                or previous_record > current_at
                or previous_multi.get("benchmark") != "SPY"
                or previous_multi.get("coverage") != {"valid": len(ASSETS), "expected": len(ASSETS)}
                or len(previous_multi["assets"]) != len(ASSETS)
                or {r["symbol"] for r in previous_multi["assets"]} != set(ASSETS)
                or any(r["date"] != previous_day.isoformat() for r in previous_multi["assets"])
                or previous["risk_assessment"]["available_signals"] != 6
                or previous["risk_assessment"]["traffic_light"] == "sin_datos"):
            raise ValueError("Fotografías no comparables")
    except (ValueError, KeyError, TypeError, AttributeError):
        return ["", "Cambios macro sin verificar: fotografías o capturas incompatibles."]

    def point(photo, key, at, max_age):
        raw = photo.get("macro_latest", {})
        if not isinstance(raw, dict):
            return "incompatible", None
        if key not in raw or raw[key] is None:
            return "ausente", None
        try:
            row = raw[key]
            day = date.fromisoformat(row["date"])
            value = row["value"]
            age = row["age_days"]
            if (day.isoformat() != row["date"] or type(value) not in (int,float)
                    or not math.isfinite(value) or type(age) is not int
                    or age != (at.date() - day).days or age < 0):
                return "incompatible", None
            if key == H10_SERIES:
                try:
                    dates, _, _ = h10_expected(at)
                except (ValueError, StopIteration, OverflowError):
                    return "calendario H.10 no verificado", None
                if day.isoformat() != dates[-1]:
                    return "fecha fuera del lote nominal H.10", None
            elif age > max_age:
                return "antiguo", None
            return "disponible", (day, Decimal(str(value)))
        except (ValueError, KeyError, TypeError, AttributeError, ArithmeticError):
            return "incompatible", None

    lines += [f"{previous_day} (radar UTC {previous_at.isoformat()}) → "
              f"{current_day} (radar UTC {current_at.isoformat()}).",
              "", "| Serie FRED | Observaciones anterior → actual | Cambio entre fotos | Estado |",
              "|---|---|---:|---|"]
    unchanged, changed, unavailable = 0, 0, 0
    for key, (name, unit, delta_unit, max_age) in MACRO_CHANGES.items():
        a, old = point(previous, key, previous_at, max_age)
        b, new = point(signal, key, current_at, max_age)
        if a != "disponible" or b != "disponible":
            unavailable += 1
            lines.append(f"| {name} ({key}) | — | — | anterior: {a}; actual: {b} |")
            continue
        d0,v0 = old
        d1,v1 = new
        if d1 < d0:
            unavailable += 1
            lines.append(f"| {name} ({key}) | {d0} → {d1} | — | fecha retrocede |")
        elif d0 == d1 and v0 == v1:
            unchanged += 1
        else:
            changed += 1
            state = "nueva fecha observada" if d1 > d0 else "misma fecha, valor modificado en foto"
            lines.append(f"| {name} ({key}) | {d0}: {v0} {unit} → {d1}: {v1} {unit} | "
                         f"{v1-v0:+f} {delta_unit} | {state} |")
    lines += ["", f"{changed} cambios, {unchanged} sin novedad (omitidos), "
              f"{unavailable} no comparables de {len(MACRO_CHANGES)} series.",
              "Fuente archivada FRED por identificador; unidades de las series, "
              "antigüedad >14 días WALCL/WTREGEN o >7 demás salvo DTWEXBGS. "
              "Para DTWEXBGS se exige última fecha nominal H.10 al sello del radar, "
              "sin acreditar lote semanal completo ni publicación efectiva desde la foto. "
              "Comparación de fotos, no observación inmediatamente anterior; "
              "valor modificado no acredita revisión oficial. Sin hora de publicación inferida, "
              "sumas de balances, flujos ni señal."]
    return lines


def event_lines(path, multi, signal):
    """Replay local acotado al sello archivado; no prueba disponibilidad PIT."""
    from decimal import Decimal
    from urllib.parse import urlsplit, urlunsplit
    from estudio_eventos import medir, instante

    def unique_keys(pairs):
        result = {}
        for k, v in pairs:
            if k in result:
                raise ValueError("JSON duplicado")
            result[k] = v
        return result

    def label(value):
        if not isinstance(value, str) or not value.strip() or any(ord(c) < 32 for c in value):
            raise ValueError("Etiqueta incompatible")
        return value.replace("|", r"\|")

    def source(url):
        # No mostrar consultas o fragmentos, donde pueden existir credenciales.
        label(url)
        p = urlsplit(url)
        return urlunsplit((p.scheme, p.netloc, p.path, "", ""))

    try:
        session = date.fromisoformat(multi["reference_close_date"])
        generated = instante(signal["radar_generated_at_utc"])
        recorded = instante(signal["recorded_at_utc"])
        multi_generated = instante(multi["generated_at_utc"])
        if (signal["signal_date"] != session.isoformat() or generated > recorded
                or min(generated.date(), recorded.date(), multi_generated.date()) < session):
            raise ValueError("Corte de fotografía incompatible")
        cutoff = min(generated, recorded, multi_generated)
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
        rows = [("Antes", data["antes"]), ("Después", data["despues"])]
        for field, role in (("anterior_ancla", "Ancla previa"), ("control_siguiente", "Control posterior")):
            if data.get(field) is not None:
                rows.append((role, data[field]))
        event = data["evento"]
        if any(instante(row["hora"]) > cutoff for row in [event, *(r for _,r in rows)]):
            raise ValueError("Evento o precio posterior al corte")
        result = medir(event, data["antes"], data["despues"],
                       data.get("control_siguiente"), data.get("anterior_ancla"))
        reference = data["antes"]
        lines = ["", "## Estudio de evento · replay local descriptivo", "",
                 f"Foto {session} · corte UTC conservador {cutoff.isoformat()} "
                 "(primer sello radar/multiactivo/registro).",
                 f"Clase {result['clase_evento']} · hora declarada UTC {result['hora_evento_utc']}.",
                 "Instrumento " + " · ".join(label(reference[k]) for k in ("serie","plaza","moneda","tipo")) + ".",
                 "", "| Marca | Hora UTC declarada | Valor declarado | Fuente declarada |",
                 "|---|---|---:|---|"]
        for role, row in rows:
            lines.append(f"| {role} | {instante(row['hora']).isoformat()} | "
                         f"{Decimal(str(row['valor']))} | {source(row['fuente'])} |")
        lines.extend(["", "Fuente declarada del evento: " + source(event["fuente"]),
                      f"Reacción entre marcas: {fmt(result['reaccion_pct'],3)} %."])
        for key, name in (("tramo_previo_pct","Tramo previo"),
                          ("cambio_posterior_pct","Control posterior"),("acumulado_pct","Acumulado antes→control")):
            if result[key] is not None:
                lines.append(f"{name}: {fmt(result[key],3)} %.")
        lines.append("Marcas y fuentes declaradas por el JSON local, no autenticadas ni consultadas; "
                     "URLs sin consultas ni fragmentos. Horas anteriores al corte no prueban "
                     "disponibilidad real en ese momento ni sesiones consecutivas. "
                     "Replay histórico descriptivo, no novedad actual, causalidad, predicción o señal.")
        return lines
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ArithmeticError):
        return ["", "Estudio de evento local sin verificar: entrada incompatible o fuera del corte."]


def analyst_lines(path, as_of, reference):
    """Lectura local de piezas registradas, separada de la fotografía de mercado."""
    from datetime import datetime, timezone
    from registro_analistas import informe, instante
    names = {"cava": "José Luis Cava", "pizarra": "La Pizarra de Andrés"}
    states = {"con_evidencia": "tesis con evidencia declarada",
              "solo_metadatos": "solo metadatos",
              "sin_publicacion_fechada_registrada": "sin publicación fechada registrada"}
    evidence = {"solo_metadatos": "solo metadatos", "subtitulos_revisados": "subtítulos revisados declarados",
                "texto_autor_revisado": "texto del autor revisado declarado"}

    def unique_keys(pairs):
        result = {}
        for k, v in pairs:
            if k in result:
                raise ValueError("JSON duplicado")
            result[k] = v
        return result

    def plain(text):
        # Evitar que el contenido declarado se confunda con formato del informe.
        return (text.replace("\\", "\\\\").replace("|", r"\|")
                .replace("[", r"\[").replace("]", r"\]")
                .replace("<", "&lt;").replace(">", "&gt;"))

    try:
        now = instante(as_of)
        if now > datetime.now(timezone.utc):
            raise ValueError("Corte futuro")
        rows = [json.loads(line, object_pairs_hook=unique_keys)
                for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        result = informe(rows, now, 3)
        lines = ["", "## Analistas · registro local, separado del cierre", "",
                 f"Foto de mercado {reference}; corte explícito UTC {result['as_of_utc']} "
                 f"· ventana {result['ventana_dias']} días.",
                 "Cobertura de publicaciones fechadas registradas:"]
        lines.extend(f"- {names[key]}: {states[value]}."
                     for key, value in result["cobertura"].items())
        lines += ["", f"Publicaciones fechadas registradas: {len(result['publicaciones'])}."]
        for row in result["publicaciones"]:
            lines += [f"- {names[row['analista']]} · {plain(row['titulo'])}",
                      f"  Publicación UTC declarada {row['publicado_en_utc']} · captura UTC "
                      f"{row['capturado_en_utc']} · {evidence[row['evidencia']]} · {row['url']}."]
            if row["tesis"]:
                lines.append(f"  Tesis declarada: {plain(row['tesis'])} · evidencia {row['enlace_evidencia']}.")
        lines += ["", f"Capturas con publicación no verificada: {len(result['fecha_no_verificada'])} "
                  "(no cuentan como novedad ni tesis)."]
        for row in result["fecha_no_verificada"]:
            lines += [f"- {names[row['analista']]} · {plain(row['titulo'])} · captura UTC "
                      f"{row['capturado_en_utc']} · {row['url']}."]
        lines.append("Datos declarados en NDJSON local; el panel no autentica fuentes ni consulta red. "
                     "Título no equivale a contenido; sin publicación registrada no significa que "
                     "el analista no haya publicado. No convierte tesis en hechos, predicciones o señales.")
        return lines
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError):
        return ["", "Registro local de analistas sin verificar: entrada o corte incompatible."]


def volatility_term_lines(paths, reference):
    """Índices Cboe declarados por llamante; solo cierres de la fotografía."""
    import csv
    from volatilidad_plazos import comparar_archivos
    try:
        session = date.fromisoformat(reference)
        if session.isoformat() != reference:
            raise ValueError("Fecha incompatible")
        result = comparar_archivos(paths[0], paths[1], session)
        lines = ["", "## Volatilidad por plazos SPX · entrada local", "",
                 f"Sesión exacta {result['sesion']} · {result['unidad']}.",
                 f"VIX (30 días): {result['vix_30d']} · VIX3M (93 días): {result['vix3m_93d']}.",
                 f"VIX3M − VIX: {result['vix3m_menos_vix']} puntos · pendiente {result['pendiente']}.",
                 f"Formato de referencia: {result['fuente_formato']}.",
                 "Ficheros distintos, identidad VIX/VIX3M en el orden declarado por quien los aporta; "
                 "la cabecera no autentica cada índice. Cierres de la misma sesión, no prueba "
                 "simultaneidad exacta ni hora de publicación. Independiente de VIXCLS FRED "
                 "y su fecha de observación. Índices de volatilidad implícita, no futuros VIX, "
                 "probabilidad ni señal. No consulta, escribe o redistribuye tablas."]
        return lines
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ArithmeticError, csv.Error):
        return ["", "Volatilidad por plazos local sin verificar: entrada incompatible o falta un cierre de la sesión."]


def anomaly_lines(multi):
    """Extremos descriptivos sobre un rango fijo de fotografías previas."""
    from anomalias_relativas import evaluate, WINDOW
    try:
        result = evaluate(HISTORY, multi)
        lines = ["", "## Extremos de fuerza relativa · replay descriptivo", "",
                 f"Foto {result['session']} · captura UTC {result['capture_utc']}. "
                 f"{result['eligible_count']} fotos anteriores elegibles, "
                 f"{result['excluded_count']} excluidas (parciales o no anteriores en captura)."]
        if result["rows"] is None:
            lines.append(f"Sin comparación: se exigen {WINDOW} fotos completas compatibles, "
                         f"hay {len(result['reference_dates'])}.")
        else:
            dates = result["reference_dates"]
            lines += [f"Rango de {len(dates)} fotos completas anteriores: {dates[0]} a {dates[-1]}. "
                      "Relativo a SPY en 5 sesiones (pp).",
                      "", "| Activo USD | Actual | Mínimo previo | Máximo previo | Estado |",
                      "|---|---:|---:|---:|---|"]
            labels = {"supera_maximo":"sobre máximo","cae_bajo_minimo":"bajo mínimo",
                      "dentro_rango":"dentro del rango"}
            for row in result["rows"]:
                lines.append(f"| {row['symbol']} | {fmt(row['value'],4)} | {fmt(row['low'],4)} | "
                             f"{fmt(row['high'],4)} | {labels[row['status']]} |")
        lines.append("Regla fija 02/01/2027: extremos estrictos (empate no extremo), "
                     "SPY y BTC excluidos. Fotos no son sesiones consecutivas; ventanas solapadas, "
                     "replay de datos ya vistos, sin validación estadística. No p-valor, probabilidad, "
                     "flujos, conocimiento anticipado, causalidad ni señal de inversión.")
        return lines
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ArithmeticError):
        return ["", "Extremos relativos sin verificar: fotografías incompatibles o captura no acreditada."]


def rotation_lines(multi):
    """Diagnóstico local reutilizando el ranking histórico, sin generar artefactos."""
    from analisis_rotacion import load_snapshots, build_report
    session = multi["reference_close_date"]
    try:
        snapshots = load_snapshots(history=HISTORY, through=session, universe=ASSETS,
                                   price_basis=multi['price_basis'])
        if snapshots.get(session) != {a["symbol"]: a for a in multi["assets"]}:
            raise ValueError("Fotografía no concordante")
        result = build_report(snapshots)
        if (result["reference_close_date"] != session
                or result["current_snapshot_status"] != "complete"
                or result["comparison_status"] != "available"):
            raise ValueError("Comparación sin cobertura")
        comp = result["rank_comparison"]
        lines = ["", "## Rotación relativa · fotografías archivadas", "",
                 f"20/20 activos del {session} frente a foto completa del "
                 f"{result['previous_close_date']} · {comp['common_count']}/{comp['union_count']} comunes "
                 f"· {result['snapshots_available']} fotografías hasta el corte.",
                 f"Completas: {sum(len(s) == len(ASSETS) for s in snapshots.values())} "
                 f"· base declarada: {multi['price_basis']}.",
                 "Parciales omitidas entre ambas: "
                 + (", ".join(result["excluded_partial_reference_dates"]) or "ninguna") + ".",
                 "", "| Grupo | Activo | Puesto 20s | Relativo SPY (pp) | Cambio entre comunes | Racha fotos |",
                 "|---|---|---:|---:|---:|---|"]
        for label, rows in (("Líder", result["leaders"]), ("Rezagado", result["laggards"])):
            for a in rows:
                change = "—" if a["rank_change"] is None else f"{a['rank_change']:+d}"
                direction = a["persistent_direction"] or "sin persistencia acreditada"
                lines.append(f"| {label} | {a['symbol']} | {a['rank_20']} | "
                             f"{a['relative_20_pp']:+.2f} | {change} | "
                             f"{a['consecutive_observations']} · {direction} |")
        lines.extend(["", "Cambios positivos = mejora de puesto; empates comparten puesto comparable. "
                      "Racha de signo relativo repetido en fotos completas sucesivas (no sesiones); "
                      "parciales rompen la racha. Estado persistencia: " + result["persistence_status"] + ".",
                      "Ventanas de 20 sesiones solapadas, no flujos de capital ni señal de inversión."])
        return lines
    except (ValueError, KeyError, TypeError, OSError, AttributeError, ArithmeticError):
        return ["", "Rotación archivada sin verificar: fotografías incompatibles o cobertura insuficiente."]


def archived(before=None):
    for path in sorted(HISTORY.glob("clasificacion_????-??-??.json"), reverse=True):
        day = path.stem[-10:]
        if before and day >= before:
            continue
        photo = SIGNALS / f"senal_{day}.json"
        if photo.is_file():
            multi = read(path)
            if multi["reference_close_date"] == day and multi["coverage"]["valid"] == len(ASSETS):
                return multi, read(photo)
    return None, None


def incident():
    lines = ["# Publicación incompleta", "",
             "No hay un nuevo ZIP validado en este intento. Mantener el último ZIP válido con su fecha."]
    path = OUT / "estado_descargas.json"
    if path.is_file():
        state = read(path)
        session = date.fromisoformat(state["reference_close_date"]).isoformat()
        lines.extend(["", f"Sesión buscada · {session}"])
        if state["missing"]:
            lines.append("Referencias ausentes en el radar · " + ", ".join(state["missing"]))
        for symbol, point in state["independent_closes"].items():
            if point["status"] != "expected_day_present":
                lines.append(f"{symbol} · Último día observado {point['observed_day'] or 'desconocido'}, "
                             f"esperado {point['expected_day'] or 'desconocido'}.")
        lines.append(f"Reintentos adicionales · {sum(state['retries'].values())}.")
        _, prior = archived(before=session)
        if prior:
            lines.append(f"Fotografía completa anterior guardada · {prior['signal_date']}.")
    lines.extend(["", "Consultar el paso fallido. No utilizar el semáforo de esta ejecución."])
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--archivo", action="store_true", help="leer la última fotografía completa")
    mode.add_argument("--diario", action="store_true", help="crear la síntesis del ZIP candidato")
    mode.add_argument("--incidencia", action="store_true", help="informar de fallos sin publicar datos parciales")
    parser.add_argument("--consultas", action="store_true", help="añadir contexto oficial, mercado, opciones y ciberseguridad al consultar")
    parser.add_argument("--empresas", action="store_true", help="añadir piloto IA por empresa al consultar el archivo")
    parser.add_argument("--cuentas", action="store_true", help="contrastar el piloto local con la SEC")
    parser.add_argument("--cuentas-extranjeras", nargs="+", type=Path, metavar="JSON",
                        help="añadir transcripciones SEC locales de ASML/TSM al archivo (hasta dos)")
    parser.add_argument("--agenda-resultados", action="store_true",
                        help="añadir agenda Q4 de ASML/TSMC al consultar el archivo")
    parser.add_argument("--asml-evidence", type=Path,
                        help="evidencia IR local ASML (hasta 48 h), requiere --agenda-resultados")
    parser.add_argument("--tesis", type=Path, metavar="JSON",
                        help="ficha local explícita, solo --archivo y salida estándar")
    parser.add_argument("--tesis-as-of", help="corte ISO con zona explícito, requiere --tesis")
    parser.add_argument("--rentabilidad-eur", type=Path, metavar="JSON",
                        help="MWR histórico privado local, solo --archivo y salida estándar")
    parser.add_argument("--cartera-eur", type=Path, metavar="JSON",
                        help="panel privado local EUR, solo --archivo y salida estándar")
    parser.add_argument("--internacional", action="store_true", help="añadir Seúl y París a la lectura del archivo")
    parser.add_argument("--sectores", nargs="?", const="sectors", choices=("sectors", "industries"),
                        help="añadir un lote de sectores o industrias al consultar el archivo")
    parser.add_argument("--cftc", action="store_true", help="añadir posicionamiento BTC CFTC al consultar archivo")
    parser.add_argument("--subastas-tesoro", action="store_true", help="añadir agenda de emisiones del Tesoro al archivo")
    parser.add_argument("--seguimiento", action="store_true", help="auditar cobertura prospectiva local del archivo")
    parser.add_argument("--rotacion", action="store_true", help="comparar rotación archivada local sin consultas")
    parser.add_argument("--cambios-macro", action="store_true", help="comparar observaciones macro archivadas sin consultas")
    parser.add_argument("--evento", type=Path, action="append", metavar="JSON", help="replay local de un evento, solo --archivo")
    parser.add_argument("--analistas", type=Path, metavar="NDJSON", help="registro local de analistas, solo --archivo")
    parser.add_argument("--analistas-as-of", help="corte ISO con zona explícito, requiere --analistas")
    parser.add_argument("--volatilidad-plazos", type=Path, nargs=2, action="append", metavar=("VIX_CSV","VIX3M_CSV"),
                        help="dos CSV Cboe locales, solo --archivo")
    parser.add_argument("--anomalias", action="store_true", help="extremos relativos de 5 sesiones en fotos previas, solo --archivo")
    args = parser.parse_args()
    if args.anomalias and not args.archivo:
        parser.error("--anomalias solo se admite con --archivo")
    if args.volatilidad_plazos and (not args.archivo or len(args.volatilidad_plazos) != 1):
        parser.error("--volatilidad-plazos solo admite dos CSV con --archivo")
    if bool(args.analistas) != bool(args.analistas_as_of) or (args.analistas and not args.archivo):
        parser.error("--analistas y --analistas-as-of requieren ambos argumentos y --archivo")
    if bool(args.tesis) != bool(args.tesis_as_of) or (args.tesis and not args.archivo):
        parser.error("--tesis y --tesis-as-of requieren ambos argumentos y --archivo")
    if args.evento and (not args.archivo or len(args.evento) != 1):
        parser.error("--evento solo admite un JSON con --archivo")
    if args.cambios_macro and not args.archivo:
        parser.error("--cambios-macro solo se admite con --archivo")
    if args.rotacion and not args.archivo:
        parser.error("--rotacion solo se admite con --archivo")
    if args.seguimiento and not args.archivo:
        parser.error("--seguimiento solo se admite con --archivo")
    if args.cuentas and not args.empresas:
        parser.error("--cuentas requiere --empresas")
    if args.asml_evidence and not args.agenda_resultados:
        parser.error("--asml-evidence requiere --agenda-resultados")
    if (args.empresas or args.internacional or args.sectores or args.cuentas_extranjeras or args.agenda_resultados or args.cftc or args.subastas_tesoro) and not (args.archivo and args.consultas):
        parser.error("Los paneles opcionales requieren --archivo --consultas")
    if args.cuentas_extranjeras and len(args.cuentas_extranjeras) > 2:
        parser.error("--cuentas-extranjeras acepta hasta dos JSON locales")
    if args.rentabilidad_eur and not args.archivo:
        parser.error("--rentabilidad-eur solo se admite con --archivo")
    if args.cartera_eur and not args.archivo:
        parser.error("--cartera-eur solo se admite con --archivo")
    if args.incidencia:
        print("\n\n".join(line for line in incident() if line))
        return
    if args.archivo:
        multi, signal = archived()
        if not signal:
            raise SystemExit("No se encontró una fotografía completa")
        evaluation = None
    else:
        multi = read(OUT / "radar_multiactivo.json")
        signal = read(OUT / "radar_6plus1.json")
        signal["signal_date"] = signal["market_data"]["SPY"]["date"]
        evaluation = read(OUT / "registro_senales_resumen.json")
    previous_multi, previous = archived(before=multi["reference_close_date"])
    lines = report(multi, signal, previous, evaluation)
    if args.cambios_macro:
        lines.extend(macro_changes_lines(multi, signal, previous_multi, previous))
    if args.evento:
        lines.extend(event_lines(args.evento[0], multi, signal))
    if args.analistas:
        lines.extend(analyst_lines(args.analistas, args.analistas_as_of, multi["reference_close_date"]))
    if args.anomalias:
        lines.extend(anomaly_lines(multi))
    if args.volatilidad_plazos:
        lines.extend(volatility_term_lines(args.volatilidad_plazos[0], multi["reference_close_date"]))
    if args.seguimiento:
        lines.extend(seguimiento_lines(multi, signal))
    if args.rotacion:
        lines.extend(rotation_lines(multi))
    if args.consultas:
        with ThreadPoolExecutor(max_workers=4) as pool:
            if args.empresas or args.internacional or args.sectores:
                from datetime import datetime, timezone
            if args.empresas:
                from radar_empresas import run, markdown
                pilot = pool.submit(run, date.fromisoformat(multi["reference_close_date"]),
                                    datetime.now(timezone.utc), "ampliado")
            if args.internacional:
                import radar_internacional
                other = pool.submit(radar_internacional.run, datetime.now(timezone.utc),
                                    date.fromisoformat(multi["reference_close_date"]))
            if args.sectores:
                from sectores_complementarios import run as sector_run
                from radar_multiactivo import download_close
                sector = pool.submit(sector_run, date.fromisoformat(multi["reference_close_date"]),
                                     datetime.now(timezone.utc), download_close, group=args.sectores)
            if args.agenda_resultados:
                earnings = pool.submit(earnings_agenda, args.asml_evidence)
            if args.cftc:
                import cftc_btc_tff
                cftc = pool.submit(cftc_btc_tff.context)
            if args.subastas_tesoro:
                import calendario_tesoro
                treasury = pool.submit(calendario_tesoro.context)
            intraday = pool.submit(preapertura.context)
            derivatives = pool.submit(opciones.context, multi["reference_close_date"])
            activity = pool.submit(actividad_oficial.context)
            official = context()
            lines.extend(["", "## Preapertura y riesgo intradía · aparte del cierre", "",
                          *intraday.result(), "", *official, "", *activity.result(), "", *derivatives.result()])
            if args.empresas:
                try:
                    snapshot = pilot.result()
                    lines.extend(["", *markdown(snapshot)])
                except Exception:
                    lines.extend(["", "Radar por empresa sin verificar."])
                else:
                    if args.cuentas:
                        import finanzas_ia
                        try:
                            lines.extend(["", *finanzas_ia.markdown(finanzas_ia.run(snapshot))])
                        except Exception:
                            lines.extend(["", "Cuentas de la SEC sin verificar."])
            if args.internacional:
                try:
                    lines.extend(["", *radar_internacional.markdown(other.result())])
                except Exception:
                    lines.extend(["", "Seúl y París sin verificar."])
            if args.sectores:
                try:
                    lines.extend(sector_lines(sector.result(), multi["reference_close_date"], args.sectores))
                except Exception:
                    lines.extend(["", "Sectores/industrias complementarios sin verificar."])
            if args.agenda_resultados:
                try:
                    lines.extend(earnings_agenda_lines(earnings.result()))
                except Exception:
                    lines.extend(["", "Agenda de resultados ASML/TSMC sin verificar (0/2)."])
            if args.cftc:
                lines.extend(cftc.result())
            if args.subastas_tesoro:
                lines.extend(treasury.result())
        if args.cuentas_extranjeras:
            lines.extend(foreign_accounts_lines(args.cuentas_extranjeras, multi["reference_close_date"]))
        lines.extend(["", *riesgo_ciber.context(multi["reference_close_date"])])
    if args.cartera_eur:
        try:
            lines.extend(private_portfolio_lines(args.cartera_eur))
        except (ValueError, KeyError, TypeError, ArithmeticError, OSError, AttributeError):
            lines.extend(["", "Cartera EUR local sin verificar; entrada incompatible o no disponible."])
    if args.tesis:
        lines.extend(private_thesis_lines(args.tesis, args.tesis_as_of, multi["reference_close_date"]))
    if args.rentabilidad_eur:
        try:
            lines.extend(private_mwr_lines(args.rentabilidad_eur))
        except (ValueError, KeyError, TypeError, ArithmeticError, OSError, AttributeError):
            lines.extend(["", "MWR EUR local sin resultado; entradas incompatibles o no disponibles."])
    text = "\n".join(lines) + "\n"
    if args.archivo:
        print("**Lectura de archivo.** Las consultas opcionales corresponden al momento de lectura.\n")
        print(text)
    else:
        target = OUT / "informe_diario.md"
        tmp = target.with_suffix(".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(target)


if __name__ == "__main__":
    main()
