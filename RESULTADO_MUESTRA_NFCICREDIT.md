# NFCICREDIT · Resultado de muestra determinista

Protocolo inscrito en `f23de6eb5b287081d6a73810a379e21600367fea` antes de consultar. Ejecutado el 06/12/2026 mediante `python auditar_muestra_nfci_credit.py`: 12 consultas ALFRED, sin claves ni reintentos, doce cabeceras fechadas correctas, ningún HTTP 404/410. Solo metadatos de disponibilidad, no se conservan ni publican valores/CSV.

| Viernes | CSV válido sin el dato, martes | CSV válido con el dato, miércoles |
|---|---|---|
| 2016-06-03 | 2016-06-07 | 2016-06-08 |
| 2017-06-02 | 2017-06-06 | 2017-06-07 |
| 2018-06-01 | 2018-06-05 | 2018-06-06 |
| 2019-06-07 | 2019-06-11 | 2019-06-12 |
| 2021-06-04 | 2021-06-08 | 2021-06-09 |
| 2022-06-03 | 2022-06-07 | 2022-06-08 |

Los seis pares cumplen el criterio predeclarado. Junto al primer piloto hay nueve semanas distintas verificadas (siete años calendario representados). Esto documenta las semanas muestreadas y no la cobertura del intervalo completo, la estabilidad entre metodologías, una hora precisa de publicación ni valor predictivo. La muestra de junio no mide el efecto de festivos; en la muestra anterior la semana del 23/12/2022 no aparecía aún en la edición de ALFRED del 04/01/2023. No sustituir el OAS high yield. No se usó la reserva.

`python -m unittest -v test_auditar_muestra_nfci_credit`: tres pruebas, incluidas 404 distinto de un vintage válido sin el viernes y 429 no clasificado como ausencia.
