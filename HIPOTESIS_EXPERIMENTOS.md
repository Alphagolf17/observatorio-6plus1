# Registro de hipótesis y experimentos
Parte del [plan director](ROADMAP.md). No contiene posiciones ni transacciones personales. Conservar entradas originales, añadir versiones o resultados separados y enlazar configuración, huella de datos y código. Los experimentos retrospectivos descritos no autorizan señal operativa.

## Ficha previa obligatoria para cada versión
- ID estable, versión y fecha/hora de congelación; familia de hipótesis y justificación económica.
- Universo y reglas de inclusión/supervivencia, ventana de disponibilidad, series y proveedor/huellas. Qué estaba disponible al decidir, cuál es proxy, qué se descarta.
- Variables, transformaciones y condiciones de activación. Resultado objetivo, horizonte, referencia y método de ejecución (sello de señal, próximo precio accesible y costes).
- Separación temporal: exploración, entrenamiento/selección, validación, prueba final bajo reserva y simulación prospectiva; purga y separación si horizontes solapan. Ventanas y regímenes definidos antes de mirar resultados de evaluación.
- Métrica primaria, secundarias, hipótesis nula, umbral estadístico y mínimo económico después de costes; sensibilidad, criterios de aceptación/descarte y qué constituye un episodio distinto. Contabilizar variantes antes de abrir resultados.
- Resultado después, con versión del código, n real, cobertura, pérdidas extremas y falsos positivos/omisiones si aplican, incertidumbre, comparaciones y decisión. Guarde también negativos y pausas.

## Resultados ya obtenidos (reconstruidos, no nuevas pruebas)
| ID | Hipótesis y protocolo disponible | Evidencia y resultado | Estado |
|---|---|---|---|
| H-TEC-001/v0 | Señales técnicas núcleo; horizontes 5/10/20, referencia y variante no solapada existentes. Bloques 2016–22 y 2023+ no vírgenes. | [Backtest](https://github.com/Alphagolf17/observatorio-6plus1/tree/c776e4c495597bbbc584ca068632575319a8ddf0/backtest_6plus1.py), [validador](https://github.com/Alphagolf17/observatorio-6plus1/tree/c776e4c495597bbbc584ca068632575319a8ddf0/validacion_6plus1.py), [sensibilidad](https://github.com/Alphagolf17/observatorio-6plus1/tree/c776e4c495597bbbc584ca068632575319a8ddf0/sensibilidad_6plus1.py). Duración y resultados por separado no equivalen a una política invertible validada. | Exploratorio; no promover. |
| H-365-001/v0 | Comprar SPY cuando el retorno móvil de 365 días naturales baja de +3%; tras superar +25%, vender al perder 5 puntos desde el máximo de ese retorno. Señal al cierre, ejecución a la próxima apertura. Comparar misma ventana con comprar y mantener. | [Comparativa y código](https://github.com/Alphagolf17/observatorio-6plus1/commit/1288ec2dce6391ea8cc98a7d2162eb772a7cc59b). En la ventana de referencia USD 2017–nov 2026, +155,5% frente a +275,5%; caída máxima −22,2% frente a −33,7%. La menor caída no implica ventaja global. No es SPYL/EUR ni resultado fiscal. | Menor retorno acumulado en esa muestra; conservar resultado. Volver a estudiar solo con un protocolo nuevo y comparación EUR. |
| H-MAC-001/v1 | ¿Mejora WALCL el pronóstico binario de retorno neto positivo de SPY a 10 sesiones sobre el modelo técnico? Logística penalizada, mismo conjunto, datos disponibles hasta el día previo de NY, entrenamiento expansivo por años y purga; Brier como criterio primario. | [Piloto integral](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47192428307). Brier técnico+macro menos técnico: +0,0000564 (positivo es peor); intervalo incluye cero. Horizontes 5 y 20 secundarios. | No demostró mejora; no promover. |
| H-MAC-002/v1 | Igual que H-MAC-001 con WTREGEN semanal, individualmente. No confundir con saldo diario del Tesoro. | [Misma ejecución](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47192428307). Delta Brier +0,0012159; intervalo incluye cero. | No demostró mejora; no promover. |
| H-REG-001/v1 | Estrés en SPY: caída ≥10% desde máximo de 63 cierres, ≥2,5% diaria, volumen ≥1,5 veces mediana de 20. Hasta 10 sesiones para recuperación técnica o invalidación. | [Detector y pruebas](https://github.com/Alphagolf17/observatorio-6plus1/commit/74cbe3f71b516d4d2c1962e348027c487adbe552). 228 sesiones y un episodio reproducido, con controles de corte; no prueba un suelo ni valor predictivo. | Piloto técnico; insuficiente para validación estadística. |

**PILOTO-SPY-DIRECCION-001 · resultado negativo:** [protocolo previo](https://github.com/Alphagolf17/observatorio-6plus1/commit/28530db9d0f4ed6e78509a4cae3345aee13afaba) y [resultado reproducible](https://github.com/Alphagolf17/observatorio-6plus1/commit/a86f7bc55f136c16d2e4f354f53855ce96b6ec0b). Ocho bloques de 2020–2023 (1.005 señales): regla fija SMA20 al cierre para el signo apertura→cierre de la sesión siguiente 51,74% de aciertos frente a 55,62% de predecir siempre no negativo; exactitud balanceada 50,05% vs 50,00%. Reserva 2024+ no evaluada. No mide rentabilidad ni valida la disponibilidad temporal de precios ajustados; no candidato a producción.

## Cola a preinscribir (no es validación)
- **Regímenes y suelos/techos:** corrección, deterioro, tendencia bajista, capitulación, recuperación sostenible, rebote temporal, euforia y sobreextensión. Definir recuperación neta y pérdida adversa previa, persistencia, tolerancia a falsos, episodios omitidos y retraso. El mínimo/máximo exacto futuro solo puede ser etiqueta de evaluación, jamás señal contemporánea.
- **Técnica:** momentum absoluto/relativo, reversión, amplitud, concentración, divergencias y rotación. Separar fortalecimiento de precios de flujo comprobado.
- **Macro y sensibilidad:** liquidez, crédito/estrés, tipos reales, dólar, volatilidad, estilos y sectores. Mirar niveles, cambios, aceleración, percentiles, persistencia y desfases; probar no linealidad y regímenes sin seleccionar a posteriori.
- **Fundamentales y posicionamiento:** valoraciones, rentabilidades posteriores, flujos netos y posiciones institucionales con fechas verificadas; sentimiento, miedo/euforia y combinaciones técnico-fundamental-macro. Medir aporte incremental con/sin la variable en filas iguales y detectar colinealidad antes de duplicar información.
- **365 días en EUR:** trasladar el protocolo congelado a un histórico apto, sin empalmar USD ni ajustar umbrales a la vista de la prueba reservada.

Horizontes candidatos 1/5/10/20/60/120 sesiones y anual cuando tenga sentido; se designa uno primario por hipótesis. Reportar ensayos totales por familia, aplicar controles de multiplicidad apropiados y remuestreo por bloques cuando haya tamaño/estructura suficientes. Probar sensibilidad a rangos, décadas, mercados y regímenes sin vender como independencia una ventana conocida. Si resultados implican rediseño, marcar la muestra como vista. No confundir significación con retorno económico ni comparar horizontes solapados como observaciones independientes.

**Auditar solapamiento antes de interpretar una validación.** `audit_validation_overlap(folds, label_known_at)` en `lab_walk_forward.py` cuenta etiquetas, sesiones cubiertas, componentes de solape y máximo número de ventanas disjuntas entre todos los bloques. Usa el intervalo inclusivo entre señal y disponibilidad del resultado; no abre la reserva ni estima el tamaño muestral estadísticamente efectivo. Contraste de calendario reproducible: fechas observadas de SPY anteriores a 2020, primera validación desde 2018, horizonte 20 sesiones, bloques de 63, embargo de 5 y última sesión de 2019 excluida. No se leen rentabilidades ni se prueba una hipótesis.

**Incertidumbre de una diferencia pareada.** `paired_mean_interval` en `lab_paired_bootstrap.py` estima la media de candidato menos referencia y un intervalo percentil con [bootstrap móvil por bloques](https://doi.org/10.1214/aos/1176347265). Alinear ambos por índices consecutivos de un calendario común; no rellenar huecos ni concatenar tramos separados. El límite de cuatro longitudes de bloque es un mínimo técnico, no garantía estadística. Fijar longitud y semilla antes de evaluar, examinar sensibilidad y usar solo si la dependencia y la estabilidad del tramo hacen razonable el método. No ajusta pruebas múltiples ni calcula Sharpe o retorno compuesto. Ejemplo de funcionamiento, no hipótesis: diferencias diarias QQQ−SPY de cierres ajustados del histórico del repo (2018–2019, 503 pares, bloque 20, 2.000 réplicas, semilla 61): +2,38 pb/día; intervalo 95% de −1,05 a +4,96 pb/día. No emplea la reserva ni es una señal.

**Duración de drawdown en H-365-001 (24/12/2026).** `lab_drawdown.drawdown_summary` reutiliza la curva de capital de la simulación 365d. Cuenta cierres observados consecutivos bajo el máximo, episodios recuperados, intervalos desde el último máximo hasta recuperarlo (igualdad incluida), y caída y duración pendientes. No supone festivos ni continuidad, no utiliza una cuenta con flujos sin normalizar, no confunde una caída abierta con recuperación realizada. Contraste descriptivo sobre histórico ajustado SPY USD ya examinado, 03/01/2017–31/12/2019, capital 5.000 USD, comisión 1 USD y medio diferencial 5 pb por orden: máxima caída de la regla −11,2076% con 63 cierres observados bajo máximo frente a −19,3489% y 139 de comprar/mantener; recuperación completada más larga 64 frente a 140 intervalos. Regresión: los campos anteriores y operaciones coinciden exactamente. No se altera la regla, no se abre la reserva final ni se certifica una ventaja. Las duraciones no miden mínimos intradía ni equivalen a días naturales.

## Registro prospectivo
No confundir con el log operativo existente. Guardar evento inmutable con ID, fecha y hora UTC/zona, hashes de datos/modelo/código, universo/activo, horizonte, versión de hipótesis, señal/abstención, razón, invalidación y referencia. El resultado posterior es un anexo con corte y evidencia, no sobrescritura; registrar también eventos elegibles no detectados. No activar simulación con dinero real. Fijar antes duración y episodios mínimos por frecuencia/incertidumbre, no un número universal. Mantener el modelo anterior disponible y analizar deterioro sin reaccionar automáticamente a rachas.

**Auditoría del registro descriptivo existente.** `python auditar_registro_senales.py` verifica que cada resultado corresponde a la fecha, sello UTC y horizonte de su fotografía, sin modificar archivos. Con `--anterior /ruta/registro_senales` compara con una copia extraída de un commit fiable: las fotografías anteriores deben conservar los mismos bytes y los resultados previos, el mismo contenido JSON. La copia debe obtenerse por separado; sin ella no se demuestra preservación. Contraste: 27 fotos y 47 resultados, frente a 26 y 44 del commit `ebf71922bbfb0fdee2cf87bd82a173dcf626c6bf`, sin modificaciones anteriores. No recalcula precios, número de sesiones, disponibilidad ni ventaja predictiva. No es un control del workflow.

**Cobertura del semáforo (sin medir eficacia).** Añadir `--horizonte 5`, `10` o `20` a la auditoría cuenta observaciones con y sin resultado según el color congelado. Dos resultados con iguales cierres de entrada y evaluación comparten ventana. Cada grupo reúne ventanas que se solapan directa o transitivamente, con extremos incluidos; no estima independencia ni número efectivo de episodios. Contraste del registro operativo publicado al 11/12: a cinco sesiones, 20 de 27 observaciones tenían resultado, con 18 ventanas distintas y un solo grupo solapado. Los 7 sin resultado no son falsos avisos. Ejercicio de cobertura que solo usa metadatos de fechas y colores, no rentabilidades ni la muestra reservada del laboratorio; no valida el semáforo.

### Evaluación por instante de registro (v2, 17/12/2026)

La versión anterior tomaba la primera **fecha** posterior al registro UTC. La v2 parte del primer cierre regular de Nueva York estrictamente posterior al **instante** registrado. Si todavía no ha cerrado la bolsa, puede ser el mismo día. El horizonte se cuenta desde ese cierre, respetando festivos, horario de verano y cierres anticipados. Si falta un precio de SPY, QQQ o SMH en la ventana, el resultado queda pendiente por datos y se distingue de los que aún no han vencido.

- `registro_senales/resultados.json` queda congelado. Las fotografías originales y los resultados ya registrados se conservan. La siguiente publicación completa añade `registro_senales/resultados_v2.json` con los horizontes vencidos. El resumen diario indica qué versión y archivo usa.
- `python registro_senales.py --comparar` compara con el archivo original sin escribir. `python auditar_registro_senales.py --horizonte 5` utiliza la v2 cuando existe. Con `--version 1` se consulta el archivo anterior. Una comparación con `--anterior` verifica también que el archivo antiguo permanece intacto durante la transición.
- Los resultados recalculados sobre fotografías previas sirven para medir el efecto del cambio. Las ventanas se solapan y se usan precios sin ajustar, sin dividendos, costes ni garantía de ejecución. El registro precede a la publicación del ZIP. Para simular una decisión del usuario hay que usar la hora de entrega efectiva y el primer precio accesible posterior.

### TRANSPORTE-365-QQQ-001 · exploración 26/12/2026

Hipótesis: la misma regla de 365 días, sin ajuste alguno, conserva utilidad
económica descriptiva frente a comprar y mantener el propio ETF al cambiar
de SPY a QQQ. Criterio fijado antes del cálculo: CAGR y Calmar no inferiores
a la referencia del mismo ETF, al menos uno superior. Si cualquiera es
inferior, resultado no favorable; Calmar no disponible implica inconcluso.

Datos archivados `historico_inicial/market_{SPY,QQQ}_adjusted.csv` (captura
19/12/2026, Yahoo Finance vía yfinance), cortados al 31/12/2019 antes de pasar
al lector. 1006 fechas idénticas en ambos, calentamiento desde 04/01/2016,
ventana 03/01/2017–31/12/2019, 753 intervalos observados por lado. USD 5000,
comisión USD 1 por orden, medio spread 5 pb, sin impuestos ni liquidación
forzosa. CLI `comparativa_spy_365d.py --symbol QQQ --prices <CSV recortado>`,
salida QQQ separada; SPY sigue por defecto. Metadatos de símbolo exacto,
fuente y base ajustada obligatorios para QQQ. El archivo legado no contiene
columna de moneda; se identifica USD por la cotización Nasdaq QQQ
(https://www.invesco.com/qqq-etf/en/about.html), y se rechaza moneda declarada
distinta de USD. No certifica procedencia de datos anteriores ni precios nominales.

| ETF | CAGR regla / mantener | Calmar regla / mantener | DD máximo regla / mantener |
|---|---:|---:|---:|
| SPY | 7,9766% / 14,7411% | 0,7117 / 0,7619 | −11,2076% / −19,3489% |
| QQQ | 9,2395% / 22,1958% | 0,8412 / 0,9736 | −10,9832% / −22,7967% |

Resultado **no favorable** en ambos ETF según el criterio previo. Dos
órdenes en cada regla, una en cada referencia; la caída máxima menor
no compensa en este criterio. No es validación estadística, no elige ETF
ni optimiza umbrales; riesgo de dependencia entre ETF y pocas operaciones.
Reserva 2020+ intacta; no se certifica calendario completo ni precios de ejecución.

### TRAYECTORIA-20-001 · piloto descriptivo 26/12/2026

Objetivo metodológico, no prueba de señal: comprobar etiquetas de recuperación
y deterioro observables en cierres posteriores a fechas de señal hipotéticas.
Protocolo previo: tres primeras sesiones de cada enero 2017, 2018, 2019;
entrada proxy apertura siguiente, 20 cierres incluyendo día de entrada,
umbrales +5% y −5% frente a apertura. Toques inclusivos, ambos registrados
por separado, ausencia de toque no indica tendencia; excursiones respecto a
entrada e incluyendo cero. Sin extremos intradía, costes ni operación real.

Calendario NYSE Arca: lunes a viernes de 1 de enero a 14 de febrero de cada año,
excluyendo 2 y 16 enero 2017, 1 y 15 enero 2018, 1 y 21 enero 2019 según
[calendario oficial NYSE Group](https://ir.theice.com/press/news-details/2016/NYSE-Group-announces-2018-and-2019-holiday-and-early-closings-calendar/default.aspx).
Solo estas ventanas, no certifica el resto del histórico. CSV ajustado SPY
de repositorio, recortado al 31/12/2019 antes de construir el mapping;
`lab_trajectory.trajectory_label` con horizonte 20 y reserva 01/01/2020.
Precio ajustado proxy, no ejecución nominal; fecha de maduración es último
cierre, no fecha probada de disponibilidad. `available_at=null`: no pasar
directamente a walk-forward hasta acreditar disponibilidad histórica.

| Señal día | Entrada | Maduración | Retorno final % | Exc. adversa % | Exc. favorable % | Primer toque |
|---|---|---|---:|---:|---:|---|
| 2017-01-03 | 01-04 | 02-01 | 0,8864 | 0 | 1,7508 | ninguno |
| 2017-01-04 | 01-05 | 02-02 | 0,6629 | −0,1591 | 1,4585 | ninguno |
| 2017-01-05 | 01-06 | 02-03 | 1,2405 | −0,2737 | 1,3420 | ninguno |
| 2018-01-02 | 01-03 | 01-31 | 4,8112 | 0 | 6,5512 | +5% 01-22 |
| 2018-01-03 | 01-04 | 02-01 | 3,8274 | 0 | 5,6711 | +5% 01-26 |
| 2018-01-04 | 01-05 | 02-02 | 1,0789 | 0 | 5,1631 | +5% 01-26 |
| 2019-01-02 | 01-03 | 01-31 | 8,7419 | −1,6195 | 8,7419 | +5% 01-16 |
| 2019-01-03 | 01-04 | 02-01 | 9,0755 | 0 | 9,0755 | +5% 01-15 |
| 2019-01-04 | 01-07 | 02-04 | 7,6259 | 0 | 7,6259 | +5% 01-18 |

9/9 etiquetas completas; seis recuperación sola y tres ninguno, sin primer
toque adverso. Tres grupos de ventanas solapadas por año, no nueve episodios
independientes; selección de enero no permite inferir frecuencias o suelos.
No se ha evaluado predictor ni utilizado la muestra reservada 2020+.

### DETECTOR-20-001 · piloto de matriz descriptiva (27/12/2026)

Criterio previo: mismas nueve fechas de TRAYECTORIA-20-001, señal de ejemplo
al cierre `close > open` de esa sesión, sin calibrar ni reevaluar umbrales.
Objetivo positivo: +5% antes de −5% frente a apertura siguiente, H=20 cierres.
Otros órdenes completos cuentan negativos; etiqueta o decisión ausente se
excluye explícitamente, nunca se imputa negativa. Referencia nunca alerta
sobre idéntica cohorte válida y prevalencia descriptiva, no probabilidades.
Datos ajustados SPY del snapshot 19/12, cortados al 31/12/2019 antes de calcular,
calendario documentado en el piloto anterior. No usar para operar.

Resultado (9 previstas, 9 válidas): 5 positivos detectados, 3 falsos positivos,
0 negativos correctos y 1 oportunidad no detectada. La regla emitió decisión
positiva en 8 de 9 fechas; la única negativa fue 03/01/2019. Prevalencia de
objetivo 6/9 (66,67%); referencia nunca alerta: 0 positivos detectados,
0 falsos positivos, 3 negativos correctos y 6 oportunidades no detectadas.
Tres componentes de solapamiento, máximo tres intervalos disjuntos, no
equivalen a episodios independientes. No se presupone éxito de inversión:
muestra corta seleccionada por enero, disponibilidad histórica no acreditada,
objetivo no prueba un suelo real ni calidad predictiva. Reserva 2020+ intacta.

### H-REG-001/v2 · corrección SPY, ensayo exploratorio 27/12/2026

Protocolo previo al cálculo: variante mínima independiente de v1 (sin filtro
de caída diaria ni volumen, no modifica v1). Cierre <=90% del máximo de los
63 cierres anteriores; alerta solo al pasar de estado anterior falso a
verdadero. Tras hueco o calentamiento sin estado anterior acreditado no se
emite decisión. Cohorte: todas sesiones principales Arca 2017–2019, sin
calentamiento previo a 2017. Etiqueta +5% antes de −5% frente a apertura
siguiente, H20 cierres, igual a DETECTOR-20-001. Criterio descriptivo previo:
fracción de positivos entre alertas > prevalencia en misma cohorte válida;
contar omisiones y episodios, sin calibrar ni inferir utilidad económica.
Calendario [NYSE Group 2017–19](https://ir.theice.com/press/news-details/2016/NYSE-Group-announces-2018-and-2019-holiday-and-early-closings-calendar/default.aspx),
incluido [cierre extraordinario 05/12/2018](https://ir.theice.com/press/news-details/2018/New-York-Stock-Exchange-to-Honor-President-George-H-W-Bush/default.aspx);
sesiones anticipadas cuentan como un cierre. Entrada proxy ajustada, no precio
ejecutable ni disponibilidad histórica probada. CSV SPY snapshot 19/12
recortado antes del cálculo al 31/12/2019.

Reproducción: `python experimento_correccion_spy.py --prices <CSV SPY ajustado recortado>`.
754 sesiones esperadas y observadas; 670 válidas (64 sin señal por
calentamiento, 20 sin maduración completa), cero imputaciones. Matriz:
1 positivo detectado, 1 falso positivo, 603 negativos correctos, 65
oportunidades no detectadas. Referencia nunca alerta: 0 positivos detectados,
0 falsos positivos, 604 negativos correctos y 66 oportunidades omitidas.
Prevalencia 66/670 (9,8507%). Dos inicios de episodio: 08/02/2018
(recuperación sola) y 14/12/2018 (deterioro solo). 50% entre alertas,
favorable según criterio descriptivo exclusivamente, pero n=2; 65/66
positivos no detectados. No demuestra ventaja; no se estima intervalo de
confianza con dos eventos ni se optimizan umbrales. Un componente de
solapamiento y máximo 32 intervalos disjuntos en cohorte válida, no
independencia estadística. No interpretar como probabilidad, suelo o entrada
de inversión. Reserva 2020+ intacta.

### H-REG-001/v2-T1 · transporte a QQQ (28/12/2026)

Criterio registrado antes de medir: exactamente v2 en QQQ, sin cambios de
regla, umbrales, calendario de fechas ni H20, 2017–2019. Fracción de
positivos entre alertas > prevalencia propia en válidas; informar fallos y
omisiones, no seleccionar instrumento ni optimizar. QQQ cotiza en Nasdaq
según [Invesco](https://www.invesco.com/qqq-etf/en/about.html); 
[Nasdaq confirma cierre 05/12/2018](https://www.nasdaqtrader.com/TraderNews.aspx?id=ETA2018-98).
Se usa cohorte de fechas Arca del piloto v2, cotejada contra fechas observadas
QQQ (754/754, ninguna extra); no se certifica calendario Nasdaq completo
independiente ni hora de publicación.

Reproducción: `python experimento_correccion_spy.py --symbol QQQ --prices <CSV QQQ ajustado recortado>`.
Mismo snapshot Yahoo 19/12/2026 14:57 UTC, ambos CSV truncados antes de
parsear precios de 2020+, SPY por defecto. SHA256 texto CSV truncado
(incluye cabecera, LF): SPY 05005f157836cc447fc814a3f067045883f1e791f5d4684a2d0c22dfe62c2789;
QQQ 97f0c7f7d48411f5912a3d4bb51dfc41bbee8a9f94a7e4b71c11b657fb56ebac.

| Activo | Válidas | TP | FP | TN | FN | Alertas positivas | Prevalencia |
|---|---:|---:|---:|---:|---:|---:|---:|
| SPY (reproducido) | 670 | 1 | 1 | 603 | 65 | 50% | 9,8507% |
| QQQ | 670 | 3 | 5 | 516 | 146 | 37,5% | 22,2388% |

Cada cohorte excluye 64 calentamiento y 20 cola. QQQ referencia nunca
alerta: TN 521, FN 149. Criterio descriptivo favorable, pero 146/149
positivos omitidos y 5/8 falsas alertas; tres recuperaciones solas
(08/02/2018, 02/04/2018, 03/06/2019); cuatro deterioros solos
(24/10, 26/10, 16/11, 04/12/2018) y 12/11/2018 ninguno.
Ocho primeros cruces, no ocho episodios independientes. Ambas cohortes
un componente de solapamiento, máximo 32 intervalos disjuntos; activos
correlacionados, no replicación independiente ni evidencia predictiva
suficiente. Entrada ajustada proxy, no ejecución, no cambiar reglas.

### ROTACION-IA-001

Piloto descriptivo del 28/12/2026 para #60. La hipótesis es que una
recuperación confirmada o un retroceso tras ruptura pueden separar una
mejora individual de una subida sectorial. Sin resultados predictivos.
Se puede repetir con `python radar_empresas.py --group ia --reference 2026-12-24`
mientras la sesión y sus antecedentes sigan en el año móvil del proveedor.
Omitir la fecha para el último cierre. Grupos independientes con un
comparador económico, sin implicar pertenencia a un índice.

- `ia` y `ampliado` usan SMH para chips, memorias y equipos, XLK para
  software, redes e infraestructura tecnológica, XLC para plataformas
  de comunicación, XLY para Amazon y XLI para equipos industriales.
  Son aproximaciones imperfectas para empresas con varios negocios.
  [Sectores de State Street](https://www.ssga.com/us/en/individual/capabilities/equities/sector-investing/sector-and-industry-etfs).
- `ciber` usa las doce empresas ya definidas y CIBR, sin otra alerta.
  `sectores` reutiliza los ocho ETF frente a SPY. `mineras` compara GDX con
  SPY y GLD. El cociente ajustado GDX/GLD incluye ajustes de distribuciones,
  no mide el precio de la onza ni comprueba una ruptura desde 2013.
- `--json` muestra los cálculos completos en local. Se exigen 121 sesiones
  consecutivas de EE. UU. con identidad, moneda USD, OHLCV y cierre ajustado
  de Yahoo Chart. Se aplica ajustado/cierre a máximos y mínimos de cada día.
  Sin empalmes ni relleno. Se excluyen saltos fuera de [0,5, 2] para revisión.
  La captura actual no demuestra la versión disponible en cada fecha.
  Rentabilidades y diferencias a 5, 20, 60 y 120 sesiones. Clasificación a
  20 ahora y cinco sesiones antes sobre los mismos valores disponibles.
  La mediana de volumen usa 20 sesiones completas previas. Ninguna ruptura
  por volumen se confirma si falta esa base o cruza un desdoblamiento.

Una ruptura debe cerrar por encima del máximo de las 20 sesiones anteriores
con volumen de al menos 1,5 veces la mediana. En las cinco sesiones posteriores
se busca un mínimo entre el nivel y un 1 % por encima, con cierre superior,
sin haber perdido el nivel. La otra pauta exige que ayer se perforase y
recuperase el mínimo precedente de 20 días tras caer al menos el 5 % desde el
máximo de la ventana. Hoy se mantiene el soporte y se cierra sobre el máximo
de ayer. Invalidación en el nivel roto o en el mínimo de la barrida, respectivamente.
Objetivo en el primer pico en precio superior al nivel, con dos máximos
inferiores a cada lado conocidos antes del evento. Si se alcanzó, no se
desplaza. Tope de precio igual al menor de 1,02 por el nivel y
(objetivo + 2 por invalidación) / 3. Es una cuenta bruta sin costes ni huecos.

- **Descartada** si falla la cobertura. **Invalidada** al perder soporte
  o fallar el retroceso. **Extendida** si el precio supera el margen
  o se consumió el objetivo.
- **Vigilancia** para el resto, incluida una ruptura inicial.
  **Preparación** requiere pauta, objetivo, sesión completa y margen bruto
  de al menos 2 a 1. **Entrada potencial** queda reservada a una revisión
  posterior de tesis, fundamentales, valoración, próximos resultados,
  precio vigente, costes y segunda fuente. Este piloto nunca la concede.

Reglas exploratorias documentadas tras consultar la muestra. Para evaluar
exigir fechas de disponibilidad, primera apertura posterior, huecos, costes,
controles por sector y SPY, falsos positivos, caídas máximas y muestra
reservada. El resultado actual no permite cambiar el semáforo.

## CUENTAS-IA-001

Complemento descriptivo de ROTACION-IA-001 para #60 y #28. Sin efecto sobre
señales, clasificación ni órdenes. La muestra depende de las empresas actuales.

- [Company Facts de la SEC](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
  por CIK, USD y etiqueta US GAAP. Corte conservador por día de presentación
  anterior a la sesión. La hora de disponibilidad original no está acreditada.
  Se consultan versiones actuales, inadecuadas para validar pronósticos pasados.
  Se excluyen cierres contables de más de 145 días, períodos ambiguos y las
  enmiendas detectadas en el flujo operativo seleccionado.
- Cuatro trimestres aproximados mediante último 10-K o 10-Q acumulado más
  el ejercicio inmediatamente anterior menos el acumulado comparable del
  mismo 10-Q. Se exige continuidad, entre 350 y 380 días y una misma etiqueta
  de inversión. El JSON enlaza los documentos, fechas, importes y signos.
- Flujo libre = caja operativa menos pagos de inmovilizado, o adquisiciones
  de activos productivos para NVDA y AMZN. No se asigna todo a IA. Los
  arrendamientos y compromisos no pagados requieren conciliación. Una cifra
  negativa no acredita insolvencia. Deuda a largo plazo con su parte corriente
  solo si constan ambas. No representa deuda neta. Los ausentes quedan vacíos.
- FCF por acción con media diluida aproximada ponderada por días. BPA diluido
  aproximado por combinación de períodos. Puede diferir de sumar trimestres
  por cambios de capital, especialmente con pérdidas. Desdoblamientos detectados
  en los precios bloquean múltiplos hasta conciliar, con ajuste específico
  para SNDK según el documento del emisor enlazado en el resultado.
- Precio de cierre sin dividendos reinvertidos, solo para el último cierre
  del panel, dividido por BPA positivo. Sensibilidad a recortes de BPA de 30,
  50 y 70 % a precio constante. Sin normalización del ciclo ni previsión.
  No se infiere que un múltiplo bajo sea una oportunidad.
- Máximo de 17 consultas SEC por ejecución ampliada, cuatro simultáneas,
  inicios espaciados al menos 350 ms dentro del proceso. Solo lectura,
  sin credenciales ni persistencia del histórico bruto.

## ROTACION-IA-LAB-001 · diseño de comprobación

Registro del 28/12/2026 previo a calcular el ensayo. Se conoce la muestra
actual y el corte del 24/12. El universo contemporáneo y los precios
ajustados revisables tienen sesgo de selección y de disponibilidad. Este
ensayo histórico solo comprueba la mecánica del piloto. Quedan intactas
las reservas de los demás experimentos y se reserva 2027 para evaluación
prospectiva con horas de observación y primera apertura posterior.

1. Congelar ROTACION-IA-001 de [#73](https://github.com/Alphagolf17/observatorio-6plus1/pull/73).
   Grupo ampliado de 19, precios desde 02/01/2026 hasta 24/12/2026.
   Aplicar la pauta solo con las 121 sesiones terminadas en cada corte
   entre 30/06 y 30/11, sin datos futuros en el cálculo. Primer estado
   de preparación de cada evento. No solapar diez sesiones en una empresa.
2. Apertura ajustada de la sesión siguiente como hipótesis de disponibilidad.
   Excluir huecos fuera de la zona, con apertura estrictamente superior al
   nivel y hasta el tope inclusive. Descontar 10 puntos básicos por lado
   y repetir a 25 en la prueba de sensibilidad. Son supuestos, sin estimar
   comisiones reales, impuestos o divisas.
3. Medida principal a diez sesiones inclusivas, de apertura a cierre, con
   SPY y ETF sectorial desde y hasta los mismos instantes, costes idénticos.
   Informar medias de diferencias netas, proporción que supera a ambos,
   pérdidas netas y peor caída individual desde el máximo de cierres,
   incluyendo apertura y costes. Los retornos por evento no representan cartera.
4. Prueba separada de invalidación u objetivo antes del horizonte. Si ambos
   se tocan el mismo día se imputa primero la pérdida salvo apertura ya por
   encima del objetivo. Para cruces por debajo del stop, usar la apertura si
   es peor. Objetivo como máximo aun con hueco favorable. Falso positivo
   definido como invalidación primero. Agotar el plazo se cuenta aparte.
5. Declarar coberturas y casos sin ventana, sin interpolar. Medir sensibilidad
   de la ventaja media al retirar una fecha de entrada cada vez, sin asumir
   independencia. No hacer inferencia con una sola fecha. No seleccionar
   parámetros ni promover reglas con esta muestra. La comparación válida
   fuera de muestra exige capturas contemporáneas y costes verificados.

### Resultado de ROTACION-IA-LAB-001 · 29/12/2026

**Ningún caso cumplió las condiciones de apertura.** La consulta de las
08:20 UTC cubrió las 19 empresas y sus referencias. De 2.033 observaciones
(19 × 107 cierres), solo ORCL llegó a preparación el 09/09 tras la ruptura
del 08/09. La apertura ajustada del 10/09 quedó un 0,83 % por debajo del
nivel que debía superar. Se descartó sin esperar una apertura mejor.
No hubo repeticiones, solapamientos ni ventanas incompletas. Sin casos
no se pueden estimar ventaja, pérdidas, caídas ni falsos positivos con
ninguno de los dos costes. Se conservan las reglas y la reserva de 2027.

- Reproducir con `python ensayo_rotacion_ia.py` o añadir `--json` para
  revisar cada descarte, las ventanas admitidas, la cobertura por serie
  y las huellas SHA-256 de los datos utilizados. Sin escritura de históricos.
- 25 consultas a [Yahoo Finance](https://finance.yahoo.com/quote/ORCL/history/),
  una por serie. 247 sesiones exigidas por instrumento. Se excluye la
  empresa si falta su histórico, el de su sector o SPY. Los 121 días de
  la pauta terminan en la fecha evaluada. Los precios ajustados se usan
  como aproximación histórica, sin simular ejecuciones nominales.
- Deducción proporcional por lado de 10 o 25 pb. El cálculo principal
  mantiene diez sesiones aunque la prueba secundaria alcance antes una
  barrera. Las salidas por plazo no cuentan como invalidaciones.
- Se repitió el resultado con una captura del 28/12 y otras dos del 29/12.
  Coincidieron la preparación y el descarte. Variaron algunos estados sin
  preparación por pequeñas diferencias en los ajustes de precios empatados.
  El ensayo conserva la pauta original de [#73](https://github.com/Alphagolf17/observatorio-6plus1/pull/73).
  Un cambio de datos no prueba que hubiese una alerta contemporánea.

### H-REG-SMA-001 · cruce bajista SMA50/SMA200 (30/12/2026)

Protocolo previo: SPY ajustado (proxy, no S&P cash) con 2016 como
calentamiento, cohorte íntegra 2017–2019. SMA50 y SMA200 con cierres
hasta t inclusive, alerta solo transición de SMA50 >= SMA200 a
SMA50 < SMA200; igualdad no es bajista, reinicio si falta cierre,
no mirar datos de t+1. Objetivo posterior positivo: −5% antes de +5%
frente a apertura proxy siguiente, H20 cierres, exactamente etiquetas
de H-REG-001/v2 pero dirección adversa (ninguno no es positivo).
Criterio previo descriptivo: precisión >= prevalencia propia en válidas,
no promover si muestra insuficiente; reportar falsas/omisiones/solape.
No optimizar, ni modificar v2, ni consultar reserva 2020+.
[Calendario NYSE Group 2016](https://ir.theice.com/press/news-details/2014/NYSE-Group-2016-Holiday-Calendar-and-Early-Closings/default.aspx),
2017–19 como v2; snapshot ajustado Yahoo 19/12 14:57 UTC, mismo SHA256
texto truncado de SPY registrado en v2-T1.

Reproducción: `python experimento_correccion_spy.py --prices <CSV SPY ajustado> --detector sma50-200`.
252/252 calentamiento, 754/754 cohorte, 734 fechas válidas, 20 excluidas
por cola sin maduración. Matriz: 1 TP/0 FP/643 TN/90 FN, prevalencia
91/734 =12,3978%. Una alerta 12/12/2018, deterioro solo, precisión 100%
con n=1. Referencia nunca alerta TN 643/FN 91. Omitió 90/91 objetivos:
resultado descriptivo favorable únicamente; evidencia insuficiente,
no señal validada. Un componente de solapamiento, máximo 35 ventanas
disjuntas (no independientes). No representa el índice cash, precio
ejecutable, hora disponible histórica, causalidad ni probabilidades.
v2 SPY por defecto reproducido sin cambio (1/1/603/65).

### H-REG-RS-001 · pérdida de liderazgo QQQ/SPY (30/12/2026)

Protocolo previo: pérdida de liderazgo de proxy Nasdaq-100 (no índice
tecnológico puro, no RSP ni flujos) puede anticipar deterioro del mercado
amplio. Con los mismos cierres ajustados USD de SPY y QQQ, retorno
móvil de 20 intervalos (21 cierres consecutivos comunes, t−20..t),
estado adverso si retorno QQQ menos retorno SPY <0; alerta únicamente
si cruza desde >=0 (igualdad válida), reiniciar si falta cierre de
cualquiera. Sin optimizar ni elegir otros parámetros. Cohorte 2017–19,
calentamiento 2016, reserva 2020+ intacta; calendario de H-REG-SMA-001
(Arca; QQQ fechas observadas coinciden, no acreditación independiente
de calendario Nasdaq completo). SPY etiqueta deterioro −5% antes
de +5%, H20 cierres a partir de apertura siguiente proxy, objetivo
adverso de PR90. Criterio previo descriptivo: precisión >= prevalencia
propia, informar omisiones/solape, insuficiente para certificar uso.
Snapshots ajustados 19/12 14:57 UTC, mismos SHA256 truncados de v2-T1.

Reproducción: `python experimento_correccion_spy.py --prices <SPY CSV> --detector relative20 --qqq-prices <QQQ CSV>`.
SPY/QQQ 252/252 calentamiento y 754/754 cohorte ambos, 734 fechas
válidas, 20 cola sin maduración. 39 cruces, 2 sin etiqueta madura
(03/12 y 09/12/2019). En 37 alertas válidas: 2 TP, 35 FP, 608 TN,
89 FN; deterioros detectados 04/10 y 08/11/2018, ambos adverso solo.
Precisión 2/37=5,4054%, prevalencia 91/734=12,3978%, omite 89/91
objetivos. Referencia nunca alerta TN 643/FN 91. Un componente de
solapamiento y máximo 35 ventanas disjuntas en cohorte válida
(no independencia). Resultado negativo: no cumple criterio previo,
no promover ni ajustar umbrales en la misma muestra. Descriptivo,
no precios ejecutables, PIT, causalidad ni probabilidades.

### H-REG-REC-001 · confirmación de recuperación (01/01/2027)

Protocolo previo al cálculo: SPY ajustado USD (proxy), 2016 calentamiento,
2017–19 cohorte íntegra, reserva 2020+ intacta. Primera transición de
no-caída a cierre <=90% máximo de 63 cierres previos; reutiliza
first_crossings, estado desconocido tras hueco y hasta dos estados
consecutivos definidos. En cada cruce sin episodio activo se abre
un episodio al cierre t (no alerta en t); en t+1..t+20 sesiones del
calendario, primera superación estricta del máximo de cinco cierres
previos t−5..t−1 confirma una única alerta. Cruces adicionales durante
espera se ignoran incluso el día de confirmación o vencimiento; la
ventana caduca tras comprobar t+20, nuevo episodio solo por nuevo
cruce posterior. Un cierre ausente/inválido aborta, reinicia calentamiento
y deja fechas sin clasificación hasta que vuelvan a existir dos estados;
una ventana truncada queda incompleta. Se permite episodio iniciado
en warmup con confirmación en cohorte (no alertas de warmup evaluadas).
Misma etiqueta recuperación +5% antes −5%, H20 cierres desde apertura
teórica siguiente; sin precios ejecutables. Comparar matriz, precisión,
omisiones y prevalencia frente al aviso inmediato first_crossings con
mismo calentamiento/cohorte y etiquetas. Criterio descriptivo previo:
precisión al menos prevalencia y superior a alerta directa para considerar
información incremental, reportando omisiones y episodios; poca muestra
impide validación. Una regla fija nueva, una referencia no ajustada; no
optimizar, no inferir causalidad ni independencia. Reutiliza calendario,
precios y etiquetas anteriores. Reproducción:
`python experimento_correccion_spy.py --prices <SPY CSV> --detector recovery5`.

Resultado: snapshot SPY ajustado del 19/12, 1006 filas hasta 31/12/2019
(SHA256 CSV truncado 05005f157836cc447fc814a3f067045883f1e791f5d4684a2d0c22dfe62c2789).
252/252 calentamiento y 754/754 cohorte, 734 fechas válidas, 20
sin maduración. Dos episodios, ambos confirmados: 08/02 → 14/02/2018
(neither); 14/12 → 31/12/2018 (recovery_only). No expirados, huecos
ni incompletos. Tanto confirmación como alerta inmediata del cruce tienen
1 TP/1 FP/665 TN/67 FN; precisión 50% vs prevalencia 68/734=9,2643%;
omisiones 67/68=98,5294%. Sin alerta: 666 TN/68 FN. Un grupo solapado
y máximo 35 ventanas disjuntas; esto no acredita independencia.
La confirmación cambia qué episodio acierta (primera alerta directa
08/02 recovery_only, segunda 14/12 adverse_only), no mejora precisión
ni omisiones. Resultado negativo para información incremental según
criterio previo; n=2 insuficiente para certificar utilidad y no se
promueve a producción. Una hipótesis nueva, dos reglas comparadas
en el mismo periodo ya explorado. No prueba rentabilidad, PIT, precios
ejecutables, costes o causalidad.

### H-REL-EXT-001 · extremos de relativo 5 sesiones (02/01/2027)

Protocolo previo: comparar diferencial 5 sesiones frente SPY (pp, base
Yahoo ajustada) de 18 símbolos fijos del núcleo (ETF/acción en USD
cotizados en EE. UU.: QQQ, IWM, SMH, XLK, XLF, XLE, XLI, XLV, XLP, XLU,
CIBR, COPX, GLD, EWT, EWY, FXI, VGK, ASML ADR), excluir SPY y BTC del
reloj UTC continuo. Para foto completa actual, ordenar las fotos completas
anteriores por fecha de sesión, exigir captura UTC estrictamente anterior
a la actual y elegir últimas 20; no usar parcial ni futuro. Base, universo,
calendario, fecha, precio y relativos validados. Si falta cobertura o hay
incoherencia, abstención. Extremos estrictos fuera de mínimo/máximo de
20 fotos; igualdad no extremo. No ajustar ventana/activos ni buscar
noticias para seleccionar casos. Único replay descriptivo con fecha 31/12
sobre datos ya vistos, no validación, sin precio futuro ni holdout del
laboratorio. Ventanas 5 sesiones solapadas y fotos no son sesiones
consecutivas; no p-valores ni señal. Criterio previo descriptivo: registrar
todos los extremos y no extremos, no inferir eficacia, causalidad,
flujos, manipulación ni conocimiento anticipado. Una futura noticia
requiere registro temporal propio y no prueba primera publicación universal.
Reproducción: `python informe_diario.py --archivo --anomalias`.

Resultado del primer replay: 34 fotos en archivo hasta31/12/2026, 32
anteriores elegibles, 1 parcial excluida. Últimas 20 anteriores
17/11–30/12, 18 símbolos comparables, 0 por encima del máximo, 0
por debajo del mínimo, 18 dentro del rango. Captura actual
01/01/2027 18:29:15.714262 UTC. 36 blobs de fotos y señales cotejados
con main 6c30c4d. Sin buscar noticias ni evaluar predicción: un caso
descriptivo negativo para presencia de extremos, no prueba de ausencia
de movimientos anómalos o anticipación; falta calibración/seguimiento
prospectivo y cotejo con noticias antes de cualquier conclusión.
Cinco pruebas focales, incl. empate, cobertura 19/20, captura ajena
y fecha futura, base incompatible y abstención independiente.

## H-REG-VOL-001 — deterioro y volumen incremental (02/01/2027)

Prerregistro 02/01/2027 17:05 UTC antes de cálculo: SPY USD ajustado
Yahoo Finance vía yfinance, calentamiento 2016, cohorte 2017–19, reserva
2020+ intacta. Cierre <=99% del cierre anterior (baseline); candidato
misma regla **y** volumen >=1,5 veces mediana de 20 sesiones previas
consecutivas, sin volumen actual en mediana. Solo cohorte común: cierre
válido actual y previo, volumen positivo finito actual y 20 previos
y sin huecos. Volumen como lo entrega archivo, sin asegurar método de
ajuste por split ni disponibilidad histórica; no flujo. Objetivo
−5% antes de +5% a cierres H20 desde próxima apertura ajustada proxy.
Criterio previo descriptivo: reducción FP >=25% y retención TP >=75%,
abstención con denominadores nulos; no optimizar.
Reproducción: `python experimento_correccion_spy.py --prices historico_inicial/market_SPY_adjusted.csv --detector volume20`.
Un contraste incremental, no validación.

Resultado negativo respecto criterio: prefijo 1007 líneas (cabecera +
1006 sesiones 2016–19) de blob 3e3c40871dd2325d4e559b70aca6366e9d742845
main 8ebc0abd, captura 02/01/2027 16:12:01.955183 UTC; 1006/1006
volúmenes positivos finitos, 252 calentamiento, 754 cohorte, 734
maduración válida, 20 excluidas por etiqueta. Baseline TP9 FP42 TN601
FN82 (9/51=17,65% precisión, 82/91 omitidas); candidato TP6 FP26 TN617
FN85 (6/32=18,75%, 85/91 omitidas). Prevalencia 91/734=12,3978%.
Reducción FP 16/42=38,0952%; retención TP 6/9=66,6667%, no alcanza
75%; no justifica filtro productivo. Ventanas 1 componente solapado,
máximo 35 disjuntas, no episodios independientes. No se infiere
rentabilidad, causalidad, manipulación, anticipación de noticia ni
PIT. 15 pruebas focales incl. anteriores, igualdad de umbral,
hueco, reserva sin parsear, denominador cero y cohorte común.
