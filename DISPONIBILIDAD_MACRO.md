# Disponibilidad histórica de datos macro

El estudio técnico no prueba todavía el valor predictivo de las ocho series macro. La fecha de observación y la fecha en que el ZIP guardó un dato no son su fecha de disponibilidad histórica.

Este módulo toma una respuesta completa por serie del [API de FRED/ALFRED](https://fred.stlouisfed.org/docs/api/fred/series_observations.html) en formato JSON, con `output_type=1`, unidades originales y parámetros históricos `realtime_start` y `realtime_end`. Los [períodos de ALFRED](https://alfred.stlouisfed.org/help/downloaddata) son días de vigencia de una versión, no horas certificadas; por ello una decisión al cierre de Nueva York solo usa versiones conocidas hasta el día natural anterior. Una fecha de inicio igual al comienzo de la consulta puede estar truncada por la ventana y no debe presentarse como la fecha de publicación inicial. No reconstruye días para los que ALFRED no conserva esa observación.

```sh
python alfred_disponibilidad.py ./datos-alfred historico_inicial/market_SPY_adjusted.csv ./macro_por_sesion.json
python -m unittest -v test_alfred_disponibilidad
```

En `datos-alfred`, usa nombres como `WALCL.json` y `VIXCLS.json`, sin añadir ni transformar observaciones. Si la respuesta se pagina, combina las páginas sin omisiones ni saltos antes de importar. El resultado distingue archivos ausentes, fechas fuera de cobertura, lagunas y datos antiguos; un valor antiguo conserva su trazabilidad para diagnóstico, pero debe excluirse de una prueba de predicción. No guarda las claves ni descarga las series. Conserva los archivos de origen en un lugar autorizado según su licencia. El resultado no se conecta aún al semáforo, al ZIP diario ni se usa para inferir rentabilidad. El siguiente paso es comprobar cobertura real y comparar el modelo base contra cada indicador en las mismas sesiones y en un período independiente.

La política por defecto rechaza incoherencias. Durante la [auditoría real del VIX](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47188281043) se detectaron filas numéricas con fecha de observación posterior al inicio de su vigencia declarada. La opción `--quarantine-future-observations` descarta exclusivamente esas filas y cuenta los descartes por serie; no mueve fechas, no permite usar su valor y no acepta intervalos invertidos o conflictos de vigencia. No elimina versiones posteriores válidas de la misma observación. Debe usarse solo con una fuente identificada y al auditar la cobertura resultante.
