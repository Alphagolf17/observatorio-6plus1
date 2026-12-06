# NFCICREDIT · Proxy de condiciones de crédito, no del OAS high yield

El [subíndice de crédito del Chicago Fed](https://www.chicagofed.org/research/data/nfci/about) es un indicador compuesto y revisable. [FRED](https://fred.stlouisfed.org/series/NFCICREDIT) lo cataloga como índice semanal, cierre de semana en viernes (no porcentaje, no spread de bonos high yield, no precio negociable). Candidato contextual cuando no hay histórico del OAS ICE. No se convierte en bps, no se usa para completar `BAMLH0A0HYM2` y no se presume redundancia o ventaja predictiva. No es un proxy puro de high yield.

**Contrato.** Para el instante de decisión usar solo la observación semanal que el protocolo esperaba con un vintage comprobado. El CSV ALFRED solo acredita el día: se usa como disponibilidad la siguiente medianoche de Chicago, no el viernes de observación ni una hora de publicación inferida. Un calendario publicado es referencia, no prueba de que ALFRED archivara esa edición. Si falta el viernes exigido, registrar ausencia; no interpolar ni tomar la última fila sin verificar fecha. Para un estudio posterior, primero reunir los vintages y contrastar el manifiesto esperado con `require_pit_coverage`. No usar CSV vigente retroactivamente.

**Prueba 06/12/2026.** [ALFRED](https://alfred.stlouisfed.org/series/downloaddata?seid=NFCICREDIT) gráfico CSV oficial y gratuito, sin claves, devolvió:

| Viernes observado | Edición comprobada sin ese viernes | Edición comprobada con ese viernes |
|---|---|---|
| 2016-01-08 | 2016-01-12 | 2016-01-13 |
| 2020-03-20 | 2020-03-24 | 2020-03-25 |
| 2022-12-23 | 2023-01-04 | 2023-01-05 |

Las tres parejas se comprobaron mediante `python verificar_nfci_credit.py` con el cliente real; tres pruebas de fixtures con `python -m unittest -v test_verificar_nfci_credit`. La semana navideña tampoco estaba en seis consultas intermedias 27–30 de diciembre y 3–4 de enero (el último día de esa lista es además la pareja de la tabla); esto no prueba que la fuente original publicara tarde. Cuando no existe la observación, algunos CSV devuelven miles de filas anteriores ignorando el rango pedido. El control filtra por viernes exacto antes de evaluar presencia. Las muestras no certifican la cobertura completa 2016–2022, las horas de publicación ni la comparabilidad entre metodologías de vintages. No se usó la reserva ni se estimó un predictor. Acceso gratuito no equivale a permiso de redistribución: FRED marca el gráfico como protegido; no se almacenan ni incluyen los CSV.
