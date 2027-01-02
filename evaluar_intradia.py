"""Cruce local de episodios y verificaciones posteriores. Solo resultados agregados."""
import argparse
from datetime import timedelta
import json
from math import isfinite
from pathlib import Path
from statistics import median

from registro_intradia import utc


def review(folder, labels, cost_bp):
    if not isfinite(cost_bp) or cost_bp < 0:
        raise ValueError("Coste total de ida y vuelta inválido")
    episodes, days = {}, set()
    for path in sorted(folder.glob("????-??-??.jsonl")):
        with path.open(encoding="utf-8") as log:
            for line in log:
                row = json.loads(line)
                if row["version"] != 1 or row["modo"] != "sombra":
                    raise ValueError("Registro incompatible")
                if any(c.get("ventanas", 0) > 0 for c in row["cobertura"].values()):
                    days.add(utc(row["deteccion_utc"]).date())
                for ep in row["cambios"]:
                    previous = episodes.get(ep["id"])
                    if previous and (previous["primera_utc"], previous["inicial"]) != (
                            ep["primera_utc"], ep["inicial"]):
                        raise ValueError("Detección modificada")
                    episodes[ep["id"]] = ep
    if not labels.keys() <= episodes.keys():
        raise ValueError("ID sin observación en la bitácora")
    leads, deliveries, net, drops = [], [], [], []
    missing, prior, ahead, false = 0, 0, 0, 0
    for key, ep in episodes.items():
        outcome = ep.get("posterior", {})
        if outcome.get("estado") == "descriptivo" and outcome["unidad"] == "%":
            net.append(outcome["a_favor"] - cost_bp / 100)
            drops.append(outcome["retroceso"])
        if key not in labels:
            missing += 1
            continue
        label = labels[key]
        first = utc(ep["primera_utc"])
        deadline = first + timedelta(hours=2)
        reviewed = utc(label["revision_utc"])
        if reviewed < first or not label.get("fuentes"):
            raise ValueError("Revisión sin fuentes o anterior a la detección")
        sent = utc(label["aviso_utc"]) if label.get("aviso_utc") else None
        if sent and not first <= sent <= reviewed:
            raise ValueError("Aviso fuera de secuencia")
        if label["resultado"] == "sin_noticia":
            if reviewed < deadline or label.get("publicacion_utc"):
                raise ValueError("Falta revisar la ventana completa")
            false += 1
        elif label["resultado"] == "vinculada":
            released = utc(label["publicacion_utc"])
            if released > min(deadline, reviewed):
                raise ValueError("Publicación fuera del horizonte")
            if released <= first:
                prior += 1
            else:
                ahead += 1
                leads.append((released - first).total_seconds() / 60)
                if sent:
                    deliveries.append((released - sent).total_seconds() / 60)
        else:
            raise ValueError("Resultado no reconocido")
    valid = ahead + prior + false
    return dict(episodios=len(episodes), dias_con_datos=len(days), sin_revisar=missing,
                anticipados=ahead, noticia_ya_publica=prior, sin_noticia_2h=false,
                fraccion_anticipados_revisados=ahead / valid if valid else None,
                mediana_ventaja_deteccion_min=median(leads) if leads else None,
                avisos_con_hora_y_noticia_posterior_a_deteccion=len(deliveries),
                mediana_ventaja_aviso_min=median(deliveries) if deliveries else None,
                n_recorridos_pct=len(net), coste_total_pb=cost_bp,
                mediana_direccional_neta_pct=median(net) if net else None,
                peor_retroceso_entre_cierres_pct=min(drops) if drops else None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registro", type=Path)
    parser.add_argument("--revisiones", type=Path)
    parser.add_argument("--coste-pb", type=float, required=True)
    args = parser.parse_args()
    checks = json.loads(args.revisiones.read_text(encoding="utf-8")) if args.revisiones else {}
    print(json.dumps(review(args.registro, checks, args.coste_pb), ensure_ascii=False, indent=2))
