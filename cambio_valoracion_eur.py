"""Atribución indicativa de cambios EUR entre dos cortes de las mismas unidades."""
from datetime import date
from decimal import Decimal

from concentracion_cartera_eur import concentracion


def atribuir_cambio(esperados, inicio, fin, *, sesion_inicio, sesion_fin):
    """Compara nominales del instrumento, sin inferir rentabilidad ni flujos.

    Ambos cortes requieren el mismo universo ISIN/MIC; una pareja es comparable
    solo si tiene marcas EUR válidas en sus respectivas sesiones, mismo tipo
    (cierre o última operación) e idénticas cantidades. El llamante acredita
    cantidades y precios nominales. No presupone simultaneidad, que no hubiera
    operaciones entre cortes, ni que ambos cortes sean del mismo segundo/hora.
    """
    a, b = list(inicio), list(fin)
    c2 = concentracion(esperados, b, sesion=sesion_fin)["cobertura"]
    return _atribuir_con_fin_validado(esperados, a, b, sesion_inicio=sesion_inicio,
                                      sesion_fin=sesion_fin, cobertura_fin=c2)


def _atribuir_con_fin_validado(esperados, inicio, fin, *, sesion_inicio,
                               sesion_fin, cobertura_fin):
    """Uso interno: fin y cobertura_fin vienen del mismo control ya validado."""
    if (type(sesion_inicio) is not date or type(sesion_fin) is not date
            or sesion_inicio >= sesion_fin):
        raise ValueError("Sesiones de inicio y fin ascendentes requeridas")
    a, b = list(inicio), list(fin)
    c1 = concentracion(esperados, a, sesion=sesion_inicio)["cobertura"]
    c2 = cobertura_fin
    if (c2["sesion_objetivo"] != sesion_fin.isoformat()
            or set(c2["estado_por_isin"]) != set(esperados)):
        raise ValueError("Control final incompatible")
    x, y = {p.marca.isin: p for p in a}, {p.marca.isin: p for p in b}
    filas = []
    elegibles = {"cierre", "ultima_operacion"}
    for i in sorted(esperados):
        m1, m2 = c1["estado_por_isin"][i], c2["estado_por_isin"][i]
        fila = {"isin": i, "estado_inicio": m1, "estado_fin": m2, "cambio_eur": None}
        if m1 not in elegibles or m2 not in elegibles:
            fila["estado"] = "marcas_no_comparables"
        elif m1 != m2:
            fila["estado"] = "tipo_distinto"
        elif x[i].cantidad != y[i].cantidad:
            fila["estado"] = "cantidad_distinta"
        else:
            fila["estado"] = "comparable"
            fila["cambio_eur"] = x[i].cantidad * (y[i].precio - x[i].precio)
        filas.append(fila)
    comparables = [f for f in filas if f["estado"] == "comparable"]
    subtotal = sum((f["cambio_eur"] for f in comparables), Decimal(0))
    completo = len(comparables) == len(esperados)
    return {
        "estado": "indicativo_completo" if completo else "parcial",
        "cobertura_inicio": c1, "cobertura_fin": c2,
        "pares_comparables": len(comparables), "pares_esperados": len(esperados),
        "contribuciones": filas,
        "cambio_subconjunto_comparable_eur": subtotal if comparables else None,
        "cambio_total_invertido_eur": subtotal if completo else None,
        "alcance": "Cambio de marca de las mismas unidades, no cierre sincronizado. "
                   "No mide rentabilidad, TWR, MWR, beneficio fiscal, flujos, "
                   "dividendos, efectivo ni transacciones entre cortes.",
    }
