"""FIFO descriptivo de un instrumento en EUR; no es cálculo fiscal."""
from collections import deque
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from fractions import Fraction


@dataclass(frozen=True)
class Operacion:
    referencia: str
    instrumento: str  # Identificador exacto estable, no subyacente ni ticker ambiguo.
    fecha: date
    secuencia: int  # Orden documental inequívoco dentro del día.
    lado: str       # compra o venta, operaciones efectivamente ejecutadas.
    cantidad: Decimal
    bruto_eur: Decimal  # Contravalor bruto documental, no estimado por cotización.
    comision_eur: Decimal
    moneda: str
    conciliada: bool


@dataclass(frozen=True)
class OperacionNeta:
    """Alternativa para extractos con cargo/abono total, sin desglose de comisión."""
    referencia: str
    instrumento: str
    fecha: date
    secuencia: int
    lado: str
    cantidad: Decimal
    flujo_eur: Decimal  # Cargo negativo de compra, abono positivo de venta.
    moneda: str
    conciliada: bool


def _centimos(x):
    if not isinstance(x, Decimal) or not x.is_finite() or x < 0:
        raise ValueError("Importe EUR no conciliable")
    n, d = x.as_integer_ratio()
    c, resto = divmod(n * 100, d)
    if resto:
        raise ValueError("Importe no conciliado a céntimos")
    return c


def _eur(c):
    return Decimal(f'{c}e-2')


def _cantidad(q):
    # Toda cantidad es suma/resta de decimales finitos: su expansión termina.
    d, doses, cincos = q.denominator, 0, 0
    while d % 2 == 0:
        d //= 2
        doses += 1
    while d % 5 == 0:
        d //= 5
        cincos += 1
    if d != 1:
        raise ArithmeticError("Cantidad sin expansión decimal finita")
    escala = max(doses, cincos)
    n = q.numerator * 2**(escala-doses) * 5**(escala-cincos)
    return Decimal(f'{n}e-{escala}')


def reconstruir_fifo(instrumento, operaciones, *, saldo_apertura_cero: bool,
                     libro_completo: bool, sin_eventos_no_modelados: bool):
    """Reconstruye desde saldo cero certificado, para un único instrumento.

    El llamante acredita libro completo, orden, identidad y conciliación;
    no incluye dividendos, intereses, traspasos, splits o acciones similares.
    Un lote parcial asigna coste proporcional al saldo del lote, redondeado
    a céntimos (mitad al par); el resto se conserva para el siguiente tramo.
    Se usa el bruto y la comisión documentales, o el cargo/abono neto
    documental por OperacionNeta; no se inventa el desglose ni el precio.
    """
    if (saldo_apertura_cero is not True or libro_completo is not True
            or sin_eventos_no_modelados is not True):
        raise ValueError("Apertura, integridad o eventos no acreditados")
    if not isinstance(instrumento, str) or not instrumento.strip():
        raise ValueError("Identidad exacta del instrumento requerida")
    lotes, ventas = deque(), []
    ids = set()
    anterior = None
    coste_compras = neto_ventas = coste_vendido = 0
    fuentes = dict(bruto_comision_documental=0, flujo_neto_documental=0)
    for op in operaciones:
        if (type(op) not in (Operacion, OperacionNeta) or op.instrumento != instrumento
                or op.moneda != "EUR" or op.conciliada is not True
                or not isinstance(op.referencia, str) or not op.referencia.strip()
                or op.referencia in ids or type(op.fecha) is not date
                or type(op.secuencia) is not int or op.secuencia < 0
                or op.lado not in {"compra", "venta"}
                or not isinstance(op.cantidad, Decimal) or not op.cantidad.is_finite()
                or op.cantidad <= 0):
            raise ValueError("Operación inválida, no conciliada o de otro instrumento")
        clave = op.fecha, op.secuencia
        if anterior is not None and clave <= anterior:
            raise ValueError("Orden documental no ascendente o ambiguo")
        ids.add(op.referencia)
        anterior = clave
        if type(op) is OperacionNeta:
            f = op.flujo_eur
            if (not isinstance(f, Decimal) or not f.is_finite()
                    or op.lado == "compra" and f >= 0
                    or op.lado == "venta" and f <= 0):
                raise ValueError("Cargo/abono neto incoherente con el lado")
            importe = _centimos(f.copy_abs())
            fuente = "flujo_neto_documental"
        else:
            bruto, fee = _centimos(op.bruto_eur), _centimos(op.comision_eur)
            if bruto <= 0:
                raise ValueError("Contravalor bruto positivo requerido")
            importe = bruto + fee if op.lado == "compra" else bruto - fee
            fuente = "bruto_comision_documental"
        fuentes[fuente] += 1
        q = Fraction(op.cantidad)
        if op.lado == "compra":
            coste_compras += importe
            lotes.append(dict(referencia=op.referencia, cantidad=q, coste=importe,
                              fuente_importe=fuente))
            continue
        if q > sum((l["cantidad"] for l in lotes), Fraction(0)):
            raise ValueError("Venta supera unidades disponibles; faltan lotes o eventos")
        neto = importe
        tramos, restante, coste = [], q, 0
        while restante > 0:
            lote = lotes[0]
            cantidad = min(restante, lote["cantidad"])
            asignado = (lote["coste"] if cantidad == lote["cantidad"] else
                        round(Fraction(lote["coste"]) * cantidad / lote["cantidad"]))
            tramos.append(dict(compra=lote["referencia"], cantidad=_cantidad(cantidad),
                               coste_eur=_eur(asignado), fuente_importe=lote["fuente_importe"]))
            lote["cantidad"] -= cantidad
            lote["coste"] -= asignado
            restante -= cantidad
            coste += asignado
            if lote["cantidad"] == 0:
                lotes.popleft()
        neto_ventas += neto
        coste_vendido += coste
        ventas.append(dict(referencia=op.referencia, cantidad=_cantidad(q), neto_eur=_eur(neto),
                           coste_eur=_eur(coste), realizado_eur=_eur(neto - coste),
                           tramos_fifo=tramos, fuente_importe=fuente))
    coste_restante = sum(l["coste"] for l in lotes)
    if coste_restante + coste_vendido != coste_compras:
        raise ArithmeticError("Costes FIFO no conciliados")
    return {
        "instrumento": instrumento, "ventas": ventas, "fuentes_importe": fuentes,
        "coste_compras_eur": _eur(coste_compras), "neto_ventas_eur": _eur(neto_ventas),
        "coste_vendido_eur": _eur(coste_vendido),
        "realizado_eur": _eur(neto_ventas - coste_vendido),
        "cantidad_restante": _cantidad(sum((l["cantidad"] for l in lotes), Fraction(0))),
        "coste_restante_eur": _eur(coste_restante),
        "lotes_restantes": [dict(compra=l["referencia"], cantidad=_cantidad(l["cantidad"]),
                                 coste_eur=_eur(l["coste"]), fuente_importe=l["fuente_importe"]) for l in lotes],
        "alcance": "FIFO descriptivo de compraventas conciliadas; no fiscalidad, "
                   "rentabilidad, valoración actual, dividendos ni saldo de caja.",
    }
