"""Escenario de sensibilidad estática EUR, no pronóstico ni modelo de riesgo."""
from decimal import Decimal
from typing import Mapping

from concentracion_cartera_eur import concentracion
from grupos_cartera_eur import exposicion_directa


def _calcular(base, pesos, shocks, claves, cobertura, modo):
    """Los shocks son fracciones de precio EUR del instrumento en cartera."""
    if not isinstance(shocks, Mapping) or any(
        not isinstance(s, Decimal) or not s.is_finite() or s < -1
        for s in shocks.values()
    ):
        raise ValueError("Shock explícito Decimal finito, no inferior a -100%")
    if set(shocks) - set(claves):
        raise ValueError("Shock para instrumento o grupo ajeno al universo")

    resultado = {
        "modo": modo, "estado": "abstencion", "motivo": None,
        "cobertura_marcas": cobertura,
        "estado_efectivo": base["estado_efectivo"],
        "invertido_eur": base["invertido_eur"], "total_eur": base["total_eur"],
        "perdida_eur": None, "perdida_pct_invertido": None,
        "perdida_pct_total": None, "invertido_final_eur": None,
        "total_final_eur": None, "faltan_shocks": [],
        "contribuciones": None, "mayores_perdidas": None,
        "mayores_compensaciones": None,
        "alcance": "Hipotético, cantidades fijas, efectivo inmóvil, shocks EUR "
                   "de precio explícitos; no requiere ni estima correlación, "
                   "sensibilidad del derivado, exposición cambiaria o look-through. "
                   "No hay probabilidad, horizonte, costes ni señal de inversión.",
    }
    if base["estado"] == "parcial":
        resultado["motivo"] = "marcas_incompletas"
        return resultado
    if modo == "grupo" and base["clasificados"] != base["esperados"]:
        resultado["motivo"] = "clasificacion_incompleta"
        return resultado
    faltan = set(claves) - set(shocks)
    if faltan:
        resultado["motivo"] = "shocks_incompletos"
        resultado["faltan_shocks"] = sorted(faltan)
        return resultado
    # Positive contribution is loss; negative is gain/compensation.
    # Reuse weights and invested total. Do not round individual contributions
    # to cents or sum absolute changes. The aggregate derives from the rows.
    invertido = base["invertido_eur"]
    filas = [{"clave": k, "shock": shocks[k],
              "perdida_eur": -(invertido * pesos[k] * shocks[k])}
             for k in claves]
    # Stable order, smallest magnitudes first, to reduce Decimal cancellation.
    filas.sort(key=lambda f: (abs(f["perdida_eur"]), f["clave"]))
    if all(shocks[k] == -1 for k in claves):
        # At total loss, allocate the tiny normalized-weight rounding residue
        # to the largest contribution so the total equals invested exactly.
        filas[-1]["perdida_eur"] = invertido - sum(
            (f["perdida_eur"] for f in filas[:-1]), Decimal(0))
    importe = sum((f["perdida_eur"] for f in filas), Decimal(0))
    perdida = importe / invertido
    mayores_perdidas = sorted((f for f in filas if f["perdida_eur"] > 0),
                             key=lambda f: (-f["perdida_eur"], f["clave"]))
    mayores_compensaciones = sorted((f for f in filas if f["perdida_eur"] < 0),
                                    key=lambda f: (f["perdida_eur"], f["clave"]))
    total = base["total_eur"]
    resultado.update(
        estado="hipotetico_indicativo", perdida_eur=importe,
        contribuciones=filas, mayores_perdidas=mayores_perdidas,
        mayores_compensaciones=mayores_compensaciones,
        perdida_pct_invertido=perdida * 100,
        invertido_final_eur=invertido - importe,
        perdida_pct_total=None if total is None else importe / total * 100,
        total_final_eur=None if total is None else total - importe,
    )
    return resultado


def escenario_activos(esperados, posiciones, shocks, *, sesion,
                       efectivo=None, efectivo_confirmado=False):
    """Mapa completo de shocks por ISIN; cero explícito si no cambia."""
    base = concentracion(esperados, posiciones, sesion=sesion, efectivo=efectivo,
                         efectivo_confirmado=efectivo_confirmado)
    return _calcular(base, base["pesos_invertido"], shocks, esperados,
                     base["cobertura"], "activo")


def escenario_grupos(esperados, posiciones, clasificaciones, shocks, *, sesion,
                      efectivo=None, efectivo_confirmado=False):
    """Mapa de shocks por tupla (tipo, grupo) de clasificación exclusiva."""
    base = exposicion_directa(esperados, posiciones, clasificaciones, sesion=sesion,
                             efectivo=efectivo, efectivo_confirmado=efectivo_confirmado)
    # Derive expected groups from classification data, even when marks are partial.
    claves = {(x["tipo"], x["grupo"]) for x in base["clasificacion_por_isin"].values()
              if x["estado"] == "clasificado"}
    pesos = None if base["grupos"] is None else {
        (x["tipo"], x["grupo"]): x["peso_invertido"] for x in base["grupos"]}
    return _calcular(base, pesos, shocks, sorted(claves),
                     base["cobertura_marcas"], "grupo")
