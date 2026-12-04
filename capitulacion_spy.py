"""Detecta episodios de estrés y rebote en SPY; no genera órdenes."""
import argparse
import csv
import json
from datetime import date, datetime, timedelta
from math import isfinite
from statistics import median, mean

from calendario_radar import FERIADOS, NY, last_closed_day, session_end


def evaluar(sesiones, datos):
    """Mapa día -> (cierre ajustado, volumen) en un calendario ordenado explícito."""
    if not sesiones or list(sesiones) != sorted(set(sesiones)):
        raise ValueError("Calendario vacío, desordenado o con duplicados")
    extras = datos.keys() - set(sesiones)
    if extras:
        raise ValueError("Filas fuera del calendario")
    cierres, volumenes, eventos, activo, faltantes = [], [], [], None, []
    tramo = 0
    for dia in sesiones:
        fila = datos.get(dia)
        if fila is None or any(not isfinite(x) or x <= 0 for x in fila):
            faltantes.append(dia)
            if activo:
                eventos.append({"fecha": dia, "tipo": "interrumpido_por_dato",
                                "candidato": activo["fecha"]})
            activo = None
            cierres.clear()
            volumenes.clear()
            tramo = 0
            continue
        precio, volumen = fila
        if activo:
            activo["edad"] += 1
            if precio < activo["precio"]:
                tipo = "invalidado"
            elif precio >= activo["precio"] * 1.02 and precio > mean(cierres[-9:] + [precio]):
                tipo = "rebote_tecnico"
            elif activo["edad"] == 10:
                tipo = "expirado"
            else:
                tipo = None
            if tipo:
                eventos.append({"fecha": dia, "tipo": tipo, "candidato": activo["fecha"]})
                activo = None
        elif len(cierres) == 63:
            drawdown = precio / max(cierres) - 1
            diario = precio / cierres[-1] - 1
            multiplicador = volumen / median(volumenes[-20:])
            if precio <= max(cierres) * .90 and precio <= cierres[-1] * .975 and multiplicador >= 1.5:
                activo = {"fecha": dia, "precio": precio, "edad": 0}
                eventos.append({"fecha": dia, "tipo": "estres_candidato",
                                "drawdown_pct": round(drawdown * 100, 4),
                                "cambio_diario_pct": round(diario * 100, 4),
                                "volumen_relativo": round(multiplicador, 4)})
        tramo += 1
        cierres.append(precio)
        volumenes.append(volumen)
        cierres, volumenes = cierres[-63:], volumenes[-63:]
    # 63 cierres previos + el cierre que se evalúa.
    return {"a_fecha": sesiones[-1], "eventos": eventos, "faltantes": faltantes,
            "estado": ("dato_actual_ausente" if sesiones[-1] in faltantes else
                       "candidato_abierto" if activo else
                       "calentamiento" if tramo < 64
                       else "sin_candidato"),
            "candidato_abierto": activo["fecha"] if activo else None}


def calendario(desde, hasta):
    if hasta < desde or any(a not in FERIADOS for a in range(desde.year, hasta.year + 1)):
        raise ValueError("Intervalo fuera del calendario NYSE Arca comprobado")
    dias = (desde + timedelta(days=i) for i in range((hasta-desde).days + 1))
    return [d.isoformat() for d in dias if session_end("SPY", d)]


def ultimo_cierre(corte):
    if corte.utcoffset() is None or corte.astimezone(NY).year not in FERIADOS:
        raise ValueError("Corte sin zona o fuera del calendario NYSE Arca comprobado")
    dia = last_closed_day("SPY", corte)
    if dia is None:
        raise ValueError("No se pudo verificar el último cierre")
    return dia

def cargar(archivo, desde, hasta):
    datos, fuentes = {}, set()
    with open(archivo, newline="", encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            dia = fila["date"]
            if not desde <= dia <= hasta:
                continue
            if fila.get("symbol") != "SPY" or fila.get("price_basis") != "dividend_and_split_adjusted":
                raise ValueError("Se necesita SPY ajustado por dividendos y splits")
            if not fila.get("source") or dia in datos:
                raise ValueError("Fuente ausente o sesión duplicada")
            fuentes.add(fila["source"])
            try:
                datos[dia] = (float(fila["close"]), float(fila["volume"]))
            except (ValueError, TypeError):
                datos[dia] = None
    if len(fuentes) != 1:
        raise ValueError("Se necesita una única fuente para ambas series")
    return datos, fuentes.pop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv")
    parser.add_argument("--desde", type=date.fromisoformat, required=True)
    parser.add_argument("--corte", type=datetime.fromisoformat, required=True,
                        help="Marca ISO 8601 del corte de información, con zona")
    args = parser.parse_args()
    hasta = ultimo_cierre(args.corte)
    sesiones = calendario(args.desde, hasta)
    datos, fuente = cargar(args.csv, args.desde.isoformat(), hasta.isoformat())
    print(json.dumps({"metodo": "spy-v1-descriptivo", "fuente": fuente,
                      "corte_entrada": args.corte.isoformat(),
                      **evaluar(sesiones, datos)}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
