"""Parte de mercado sin red. Un parcial nunca autoriza la publicación oficial."""
import argparse
import csv
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from calendario_radar import META, last_closed_day, session_end
from calendario_h10 import SERIES as H10_SERIES, metadata as h10_metadata
from preparar_publicacion import expected_session
from universo_radar import ASSETS
from validar_zip import (BASIS, MACRO, MARKETS, check_asset_values, day, need,
                         number, unique_keys, utc)

CRITICAS = {"SPY", "QQQ", "SMH", "VIXCLS", "BAMLH0A0HYM2", "WALCL", "WTREGEN", "RRPONTSYD"}
REGLAS = {
    "semiconductor_relative_weakness": "debilidad de semis",
    "nasdaq_relative_weakness": "debilidad del Nasdaq",
    "spy_below_ma20": "SPY bajo la media de 20",
    "vix_elevated": "VIX elevado",
    "high_yield_stress": "tensión de crédito",
    "liquidity_contraction": "contracción de liquidez",
}
PARTE = "parte_diario.md"


def objetivo(corte, programado):
    """El cron del sábado cubre el viernes. No repetir el cierre anterior en festivos."""
    sesion = expected_session(corte)
    ayer = corte.astimezone(timezone.utc).date() - timedelta(days=1)
    if programado and session_end("SPY", ayer) is None:
        return None
    need(day(sesion) <= ayer and (not programado or day(sesion) == ayer),
         "Fuera de la ventana del cierre. Esperar al día UTC completo.")
    return sesion


def leer(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys,
                      parse_constant=number)


def porcentaje(valor):
    return "sin dato" if valor is None else f"{valor:+.2f} %".replace(".", ",")


def cambio(path, ticker, sesion, cierre):
    """No calcular un cambio de un día si falta la sesión inmediatamente anterior."""
    with path.open(encoding="utf-8-sig", newline="") as src:
        filas = list(csv.DictReader(src))
    need(filas and filas[-1]["date"] == sesion and filas[-1]["symbol"] == ticker
         and number(filas[-1]["close"]) == cierre > 0, "Cierre diario incoherente")
    anterior = last_closed_day(ticker, session_end(ticker, day(sesion)) - timedelta(seconds=1))
    if len(filas) < 2 or not anterior or filas[-2]["date"] != anterior.isoformat():
        return None
    previo = number(filas[-2]["close"])
    need(filas[-2]["symbol"] == ticker and previo > 0, "Referencia anterior incorrecta")
    return 100 * (cierre / previo - 1)


def semaforo(radar, sesion, series, faltan_precios):
    senales = radar["signals"]
    evaluacion = radar["risk_assessment"]
    if (not CRITICAS <= series or "SPY" in faltan_precios
            or radar.get("technical_common_last_date") != sesion or len(senales) < 6
            or evaluacion["traffic_light"] == "sin_datos"):
        return "Semáforo bloqueado · datos críticos incompletos", False
    need(len(senales) == 6 and {s["signal"] for s in senales} == REGLAS.keys()
         and all(type(s["risk"]) is bool for s in senales), "Señales inesperadas")
    activas = [REGLAS[s["signal"]] for s in senales if s["risk"]]
    n = len(activas)
    color = "rojo" if n >= 4 else "amarillo" if n >= 2 else "verde"
    need(evaluacion["available_signals"] == evaluacion["expected_signals"] == 6
         and evaluacion["active_signals"] == n and evaluacion["traffic_light"] == color
         and evaluacion["risk_score_0_100"] == round(100 * n / 6), "Semáforo contradictorio")
    texto = f"Semáforo {color} · {n}/6 señales adversas"
    if activas:
        texto += "\n" + "Alertas · " + ", ".join(activas)
    return texto, True


def construir(out, corte):
    sesion = expected_session(corte)
    informe, radar = (leer(out / nombre) for nombre in ("report.json", "radar_6plus1.json"))
    captura = utc(informe["collected_at_utc"])
    need(corte <= captura <= utc(radar["generated_at_utc"]) and expected_session(captura) == sesion,
         "Captura de otro intento o sesión")
    series, cambios = set(), {}
    for ticker in MARKETS:
        dato = informe["markets"].get(ticker)
        punto = radar["market_data"].get(ticker)
        if not dato or not punto or dato["last_date"] != sesion or punto["date"] != sesion:
            continue
        precio = number(punto["close"])
        need(precio == number(dato["last_close"]) > 0, "Mercado incoherente")
        cambios[ticker] = cambio(out / f"market_{ticker}.csv", ticker, sesion, precio)
        series.add(ticker)
    for ticker in MACRO:
        dato = informe["macro"].get(ticker)
        punto = radar["macro_latest"].get(ticker)
        if not dato or not punto:
            continue
        need(punto["date"] == dato["last_date"] and number(punto["value"]) == number(dato["last_value"]),
             "Macro incoherente")
        if ticker == H10_SERIES:
            with (out / f"fred_{ticker}.csv").open(encoding="utf-8-sig", newline="") as src:
                rows = list(csv.DictReader(src))
            dates = [r["date"] for r in rows if r["series"] == ticker and r["source"] == "FRED"]
            need(len(dates) == len(rows) == len(set(dates)) and dates == sorted(dates)
                 and dates[-1:] == [punto["date"]], "CSV H.10 incoherente")
            h10, status = h10_metadata(punto["date"], captura, dates)
            manifest = informe.get("series_manifest", {})
            entries = [r for r in manifest.get("series", []) if r.get("id") == ticker]
            need(manifest.get("schema_version") == 2 and len(entries) == 1
                 and entries[0].get("release_schedule") == h10 and entries[0].get("status") == status
                 and dato.get("h10_week_observation_dates") == sorted(set(dates) & set(h10["expected_week_dates"] or [])),
                 "Manifiesto H.10 incoherente")
            if status == "within_h10_schedule":
                series.add(ticker)
        elif 0 <= (captura.date() - day(punto["date"])).days <= (14 if ticker in ("WALCL", "WTREGEN") else 7):
            series.add(ticker)
    need(series & set(MARKETS), "No hay un solo cierre de mercado verificable")
    precios = {}
    if (out / "radar_multiactivo.json").exists():
        multi = leer(out / "radar_multiactivo.json")
        instante = utc(multi["generated_at_utc"])
        need(instante >= captura and multi["reference_close_date"] == sesion
             and multi["price_basis"] == BASIS and multi["benchmark"] == "SPY",
             "Multiactivo de otra sesión o fuente")
        check_asset_values(multi["assets"])
        for fila in multi["assets"]:
            s = fila["symbol"]
            need(s in ASSETS and s not in precios and fila["date"] == sesion, "Referencia incoherente")
            precios[s] = fila
        need(multi["coverage"] == {"valid": len(precios), "expected": len(ASSETS)},
             "Cobertura contradictoria")
        for s in META:
            dato = multi.get("independent_daily_closes", {}).get(s, {})
            if (s not in precios or dato.get("status") != "expected_day_present"
                    or dato.get("observed_day") != sesion or dato.get("expected_day") != sesion
                    or session_end(s, day(sesion)) > instante):
                precios.pop(s, None)
                continue
            need(number(dato["close_usd"]) == number(precios[s]["close_usd_or_native"]),
                 "Cierres independientes contradictorios")
            if dato.get("daily_change_pct") is not None:
                cambios[s] = number(dato["daily_change_pct"])
                need(cambios[s] >= -100, "Cambio diario imposible")

    faltan = ASSETS.keys() - precios.keys()
    ausentes = set(MARKETS + MACRO) - series
    sem, valido = semaforo(radar, sesion, series, faltan)
    completo = valido and not faltan and not ausentes and informe["complete"] is True
    tipo = "completo" if completo else "parcial"
    titulo = f"Observatorio 6+1 · {sesion} · {tipo.upper()}"
    lineas = [titulo, sem, "Variación diaria",
              " · ".join(f"{s} {porcentaje(cambios.get(s))}" for s in ("SPY", "QQQ", "SMH")),
              f"Oro (GLD) {porcentaje(cambios.get('GLD'))} · BTC (UTC) {porcentaje(cambios.get('BTC-USD'))}",
              f"{len(precios)}/20 referencias · {len(series)}/13 series"]
    if faltan:
        lineas.append("Fuera del ranking · " + ", ".join(sorted(faltan)))
    if ausentes:
        lineas.append("Series ausentes o antiguas · " + ", ".join(sorted(ausentes)))
    if not completo:
        lineas.append("Provisional. No se incorpora al histórico.")
    cabecera = "\n".join(lineas)
    need(len(cabecera) <= 930, "Resumen demasiado largo")
    lineas.extend(["", "## Cierres estadounidenses", "",
                   "| Activo | Cierre USD | Cambio diario |", "|---|---:|---:|"])
    for s in MARKETS:
        if s in series:
            precio = number(radar["market_data"][s]["close"])
            lineas.append(f"| {s} | {precio:.2f} | {porcentaje(cambios[s])} |")
    lineas.extend(["", "## Fortaleza frente a SPY a 20 sesiones", "",
                   "| Referencia | Diferencia en puntos porcentuales |", "|---|---:|"])
    for s, fila in precios.items():
        valor = number(fila["relative_vs_spy_pp"]["20"])
        lineas.append(f"| {s} | {valor:+.2f} |")
    lineas.extend(["", "## Últimas observaciones de FRED", ""])
    for s in MACRO:
        if s in series:
            dato = radar["macro_latest"][s]
            lineas.append(f"- {s} · {number(dato['value']):g} · {dato['date']}")
    lineas.extend(["", "DTWEXBGS: fecha exigida según calendario nominal semanal H.10, no hora observada de publicación.",
                   "", "Precios diarios de Alpha Vantage sin ajustar. GLD y BTC, y comparaciones "
                   "ajustadas, de Yahoo. El día UTC de BTC acaba después del cierre bursátil. "
                   "Los datos macro pueden revisarse. El color no estima una probabilidad de caída.", ""])
    return sesion, tipo, "\n".join(lineas)


def emitir(**valores):
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as salida:
        for nombre, valor in valores.items():
            print(f"{nombre}={valor}", file=salida)
            print(f"{nombre}={valor}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--corte", type=utc)
    args = parser.parse_args()
    if args.plan:
        evento = os.environ["GITHUB_EVENT_NAME"]
        sesion = objetivo(datetime.now(timezone.utc), evento == "schedule")
        archivado = (Path(f"registro_senales/senal_{sesion}.json").is_file()
                     and Path(f"historico_multiactivo/clasificacion_{sesion}.json").is_file())
        recoger = sesion is not None and (not archivado or evento == "push"
                                         or os.environ["GITHUB_REF"] != "refs/heads/main")
        emitir(recoger=str(recoger).lower(), sesion=sesion or "festivo")
        return
    sesion, tipo, texto = construir(Path("output"), args.corte)
    need(sesion == os.environ["SESION"], "Cambio de sesión durante la captura")
    destino = Path("output") if tipo == "completo" else Path(os.environ["RUNNER_TEMP"]) / "parcial"
    destino.mkdir(exist_ok=True)
    (destino / PARTE).write_text(texto, encoding="utf-8")
    emitir(tipo=tipo, sesion=sesion)


if __name__ == "__main__":
    main()
