"""Compara los cierres de VIX y VIX3M de una misma sesión con dos CSV locales de Cboe."""
import argparse
import csv
import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
import re
from typing import TextIO

FUENTE = "https://www.cboe.com/tradable-products/vix/vix-historical-data"
CABECERA = ["DATE", "OPEN", "HIGH", "LOW", "CLOSE"]


def cierre(csv_local: TextIO, sesion: date, indicador: str) -> Decimal:
    """No rellena festivos, series atrasadas ni celdas vacías."""
    reader = csv.reader(csv_local)
    if next(reader, None) != CABECERA:
        raise ValueError(f"{indicador}: cabecera de Cboe inesperada")
    matched = []
    for row in reader:
        if not row:
            continue
        if len(row) != len(CABECERA):
            raise ValueError(f"{indicador}: fila inválida")
        try:
            fecha = datetime.strptime(row[0], "%m/%d/%Y").date()
        except ValueError as exc:
            raise ValueError(f"{indicador}: fecha inválida") from exc
        if fecha == sesion:
            matched.append(row[-1])
    if len(matched) != 1:
        raise ValueError(f"{indicador}: se requiere un único cierre para {sesion}")
    valor = matched[0]
    if not re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,8})?", valor) or Decimal(valor) <= 0:
        raise ValueError(f"{indicador}: cierre inválido para {sesion}")
    return Decimal(valor)


def comparar(vix_csv: TextIO, vix3m_csv: TextIO, sesion: date) -> dict:
    vix = cierre(vix_csv, sesion, "VIX")
    vix3m = cierre(vix3m_csv, sesion, "VIX3M")
    diferencia = vix3m - vix
    return {
        "sesion": sesion.isoformat(),
        "unidad": "puntos de volatilidad implícita anualizada",
        "vix_30d": format(vix.normalize(), "f"),
        "vix3m_93d": format(vix3m.normalize(), "f"),
        "vix3m_menos_vix": format(diferencia.normalize(), "f"),
        "pendiente": "ascendente" if diferencia > 0 else "invertida" if diferencia < 0 else "plana",
        "uso": "descriptivo; índices de volatilidad del SPX, no futuros ni señal",
        "fuente_formato": FUENTE,
    }


def comparar_archivos(vix, vix3m, sesion):
    """Entrada local compartida; la identidad de cada fichero depende de quien lo aporta."""
    if vix.samefile(vix3m):
        raise ValueError("Se requieren dos archivos de índices distintos")
    with vix.open(encoding="utf-8-sig", newline="") as a, vix3m.open(
        encoding="utf-8-sig", newline=""
    ) as b:
        return comparar(a, b, sesion)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sesion", required=True, type=date.fromisoformat)
    parser.add_argument("--vix", required=True, type=Path, help="Archivo local VIX_History.csv")
    parser.add_argument("--vix3m", required=True, type=Path, help="Archivo local VIX3M_History.csv")
    args = parser.parse_args()
    try:
        result = comparar_archivos(args.vix, args.vix3m, args.sesion)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(1, f"No se obtuvo una comparación válida: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
