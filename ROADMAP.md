# Observatorio 6+1 · Hoja de ruta técnica

**Seguimiento del 29/12/2026 · [#60](https://github.com/Alphagolf17/observatorio-6plus1/issues/60).**
El último control a las 08:29 UTC seguía pendiente de dos publicaciones
programadas válidas. Comprobar la primera por separado con
`python seleccionar_zip.py primera.json --zip primera.zip --programada`.
Usar el objeto oficial de ejecución en `run` y la lista oficial de artefactos
en `artifacts`. Para la pareja se mantiene `--anterior`, descrito abajo.
Se cotejan las seis señales, las referencias, el semáforo y los tiempos.
`minutes_to_upload` mide desde el cierre hasta la creación del artefacto.
`minutes_after_close` usa el fin de la ejecución como cota.

- La síntesis se revisa aparte. `has_report` indica presencia del fichero.
  `report_header_ok` exige fecha, semáforo, recuentos y encabezados básicos
  coincidentes. `report.status` detalla la incidencia. Los títulos de los
  suplementos no acreditan el contenido ni la disponibilidad de sus fuentes.
  Un informe ausente o contradictorio no debe utilizarse aunque el núcleo
  haya pasado sus comprobaciones.
- Se cotejó de nuevo el [ZIP recuperado del día 24](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/52010741342)
  con su huella oficial, 13 series, 20 activos y 6 señales. El informe de
  esa sesión tiene cabecera coherente. La recuperación no suma una entrega
  programada. En prueba local del 29/12 a las 08:26 UTC, el módulo multiactivo
  obtuvo 20/20 para el cierre del 28/12 sin reintentos, con GLD y BTC en su
  fecha. La prueba aislada no acredita recopilación completa ni publicación.
- [Registro por empresa](https://github.com/Alphagolf17/observatorio-6plus1/pull/78)
  comprobado con el cierre del día 28. Se conservaron 19 filas al repetir
  las diez empresas del piloto. [Ensayo histórico](https://github.com/Alphagolf17/observatorio-6plus1/pull/84)
  con 2.033 cortes, una preparación descartada y cero casos para medir resultados.
  Tras [corregir los empates nominales](https://github.com/Alphagolf17/observatorio-6plus1/pull/85),
  dos capturas de la muestra dieron los mismos 2.033 estados y pautas.
  Se mantiene separado del semáforo y de la entrega automática.

**Prioridades del 28/12/2026 · [#60](https://github.com/Alphagolf17/observatorio-6plus1/issues/60).**
La [recuperación del 24/12](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/52010741342)
fue un disparo por reparación el 26/12. En UTC, radar a las 21:24:23, señal
registrada en ese segundo, multiactivo a las 21:24:24 y ZIP subido a las 21:24:35.
Se ha vuelto a comprobar el artefacto 17936231696, su SHA-256 de GitHub,
las 13 series, los 20 activos y el registro v2. La señal solo existía desde
la recuperación. Quedan dos publicaciones programadas consecutivas con
cierres distintos por acreditar. Primeras fechas posibles 29 y 30/12.

Para documentarlas se amplía el selector existente. Usar
`python seleccionar_zip.py segunda.json --zip segunda.zip --anterior primera.json primera.zip`
con metadatos oficiales de cada `run` y lista `artifacts` de GitHub. Comprueba
disparo programado, primer intento, números de ejecución seguidos, sesiones
contiguas, integridad, nueva señal y secuencia de tiempos. Si interviene otra
ejecución se exige una pareja nueva. La hora de fin de GitHub es una cota,
no acredita recepción del aviso privado.

**Consumo en informe con consultas** · [#7](https://github.com/Alphagolf17/observatorio-6plus1/issues/7),
[#27](https://github.com/Alphagolf17/observatorio-6plus1/issues/27) y
[#28](https://github.com/Alphagolf17/observatorio-6plus1/issues/28).
`actividad_oficial.py` reutiliza CFTC y calendario del Tesoro, admite
horas con sufijo ET y distingue previsiones de anuncios. Añade la última
publicación por clase del canal de política monetaria de la Fed. La prueba
local del 28/12 recuperó comunicado, proyecciones y actas, dos observaciones
de posiciones CME y ambas fuentes del Tesoro. Sin inferencia de giro monetario,
flujos o causalidad. Las consultas son independientes y paralelas, fuera de
señales y del histórico. Pendiente comprobar entrega en ZIP de producción
junto con preapertura (#68) y opciones (#71). Si falla una fuente, solo
se marca esa lectura. No se modifica la programación.

**Actualización del 17/12/2026.** [Recuperación del cierre del 16/12](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/49968080934) en el segundo intento, 13 series y 20 activos. Los precios del día 15 se recuperaron sin crear una fotografía de señal para ese día. El [PR #31](https://github.com/Alphagolf17/observatorio-6plus1/pull/31) separa las evaluaciones por hora de registro de las anteriores. La reproducción sobre 29 fotografías da 55 ventanas vencidas, 38 cambios de entrada y 5 cambios de signo en SPY entre las 52 ventanas comunes. El [PR #32](https://github.com/Alphagolf17/observatorio-6plus1/pull/32) limita los reintentos transitorios.

**CFTC (19/12/2026).** `python cftc_btc_tff.py` consulta las dos observaciones más recientes de [TFF Futures Only](https://www.cftc.gov/dea/futures/financial_lf.htm) para futuros estándar de BTC en CME (133741), sin microcontratos ni opciones. Pruebas focales y consulta real contrastada con la tabla oficial. Separa fecha de posición y captura UTC; no infiere hora de publicación ni mide flujos. Consulta manual, fuera del ZIP, del informe y del semáforo.

**Prioridad de reintentos (24/12/2026).** Tras el fallo del 22/12, se prioriza SPY, BTC-USD y GLD antes del resto del universo: los seis intentos adicionales se habían agotado en SPY, QQQ e IWM. Se conserva el máximo de dos por símbolo y seis globales; no se cambia el proveedor, la fecha, el horario ni la puerta ZIP. Es un reparto del presupuesto, no una garantía de disponer de cierres. 51 pruebas focales, incluidas cobertura completa simulada y rechazo de referencias atrasadas. Contraste real previo al despliegue (22/12 como referencia): BTC recuperado, SPY y GLD rechazados por último cierre 21/12. Pendiente validar en ejecución programada.

**Puntualidad (19/12/2026).** Último ZIP completo verificado: sesión 16/12. En la [ejecución para el 18/12](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/50432655159), BTC seguía sin el cierre requerido y no se publicó ZIP. El aviso del radar distingue ahora sesión aún abierta de sesión cerrada con datos atrasados e identifica ambas fechas. No cambian el corte, los reintentos ni la puerta de publicación.

**Informe integrado.** Ver [uso y recuperación](README.md#informe-diario). El flujo diario combina los suplementos de mercado, los cambios de alertas, el seguimiento v2, la agenda, los saldos y variaciones cuantificados del Tesoro estadounidense y el BCE (millones USD/EUR, fuentes enlazadas), y el sentido de los cambios en Japón y China, sin sumar monedas. La disponibilidad real se comprueba por fuente y ejecución. El contexto actual se mantiene fuera del semáforo y del histórico predictivo. La síntesis pública no contiene cartera ni sustituye la comparación privada con SPYL. Queda por comprobar la puntualidad en sucesivas ejecuciones y la recepción del informe privado.

**Estado al 11/12/2026:** integridad del PR #3 verificada ([ancla](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/48255910457), [1.ª confirmación](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/48536293665) y [2.ª confirmación](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/48781073830)). Último ZIP verificado: cierre del 10/12, 20 activos y 13 series, con 23 archivos persistidos idénticos. Puntualidad aún pendiente. [PR #8](https://github.com/Alphagolf17/observatorio-6plus1/pull/8) integra RSP/SOXX como complemento, pendiente de verificar el primer ZIP que los incluya. Si la publicación falla, conservar el último ZIP válido con su fecha.

Corte de auditoría: 2026-12-04. Base de producción inspeccionada: [c776e4c](https://github.com/Alphagolf17/observatorio-6plus1/tree/c776e4c495597bbbc584ca068632575319a8ddf0). Esta hoja continúa el proyecto existente; no sustituye sus procedimientos técnicos ni autoriza a desplegar prototipos.

## Misión y contrato
Investigar qué información conocida en el momento de decidir mejora decisiones futuras y distinguir **diagnóstico**, **hipótesis predictiva**, **evidencia estadística** y **decisión de inversión**. Identificar regímenes, rotación, oportunidades, deterioros, recuperaciones, suelos y techos potenciales, y niveles o condiciones de entrada, salida e invalidación. El 20% anual es aspiracional, no un objetivo de calibración ni una promesa. Priorizar robustez, rendimiento ajustado al riesgo y preservación de capital.

La cartera y las credenciales se mantienen fuera del repositorio y de artefactos públicos. El sistema no ejecuta operaciones. No contratar fuentes ni alterar accesos o permisos sin autorización; no publicar datos personales, claves ni series sin licencia. Registrar cuotas, retención y coste operativo. No se agranda el radar por llenar una cuota si no mejora la información.

## Mapa de seis módulos: conservar y extender, no duplicar

| Módulo | Implementado en la base auditada | Falta / dependencia |
|---|---|---|
| 1. Datos y calidad | [collector.py](https://github.com/Alphagolf17/observatorio-6plus1/tree/c776e4c495597bbbc584ca068632575319a8ddf0/collector.py), [guardar_historico.py](https://github.com/Alphagolf17/observatorio-6plus1/tree/c776e4c495597bbbc584ca068632575319a8ddf0/guardar_historico.py), [calendario_radar.py](https://github.com/Alphagolf17/observatorio-6plus1/tree/c776e4c495597bbbc584ca068632575319a8ddf0/calendario_radar.py): cinco series de mercado, ocho FRED, históricos persistentes, manifiesto, revisiones desde captura, cierres independientes GLD/BTC. [Histórico ajustado semanal](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/46132788760) para SPY, QQQ, SMH, ASML y AVGO; no para todo el universo. | Sesiones y calendarios internacionales; control sistemático de anomalías, duplicados, acciones corporativas, cuotas, licencias y versiones originales; disponibilidad histórica y mayor profundidad. |
| 2. Radar y diagnóstico | [radar.py](https://github.com/Alphagolf17/observatorio-6plus1/tree/c776e4c495597bbbc584ca068632575319a8ddf0/radar.py), radar multiactivo, rotación comparable y diagnóstico. Recurrente de 20 referencias (incluye ETF, ASML y BTC). [Barrido 535](https://github.com/Alphagolf17/observatorio-6plus1/tree/c776e4c495597bbbc584ca068632575319a8ddf0/barrido_535.py) puntual con ventanas fijas, no equivale a 150 diarios. Europa, China, Taiwán y Corea están representadas por algunos ETF, no por una cobertura macro regional completa. | Ejecutar sin mezclar cierres y documentar universos diario, escáner e histórico por separado; ampliar por calidad. |
| 3. Laboratorio cuantitativo | [backtest_6plus1.py](https://github.com/Alphagolf17/observatorio-6plus1/tree/c776e4c495597bbbc584ca068632575319a8ddf0/backtest_6plus1.py), [validación](https://github.com/Alphagolf17/observatorio-6plus1/tree/c776e4c495597bbbc584ca068632575319a8ddf0/validacion_6plus1.py), [sensibilidad](https://github.com/Alphagolf17/observatorio-6plus1/tree/c776e4c495597bbbc584ca068632575319a8ddf0/sensibilidad_6plus1.py) y [regla 365d](https://github.com/Alphagolf17/observatorio-6plus1/tree/c776e4c495597bbbc584ca068632575319a8ddf0/comparativa_spy_365d.py): estudios exploratorios, no ventaja prospectiva. | Configuración versionada, registro previo, datos disponibles en el momento, comparadores homogéneos, simulación completa y control estadístico. El laboratorio no altera producción automáticamente. |
| 4. Motor de decisión | [Ficha de tesis](https://github.com/Alphagolf17/observatorio-6plus1/tree/c776e4c495597bbbc584ca068632575319a8ddf0/FICHA_DE_TESIS.md) y semáforo descriptivo. | Validar componentes 25/25/20/15/15, reglas de invalidación, evidencia y abstención. Un 0–100 no es probabilidad, y una buena empresa no es necesariamente buena compra. |
| 5. Cartera y evaluación | Identificadores y [normalizador piloto EUR](https://github.com/Alphagolf17/observatorio-6plus1/tree/c776e4c495597bbbc584ca068632575319a8ddf0/referencias_eur.py); conciliación y primer tramo de riesgo en el entorno privado. [Comparador SPYL/caja](https://github.com/Alphagolf17/observatorio-6plus1/commit/5089e5aeb5aa4a2c98ce20a51e3ef1e69dfb201a) probado en rama, no desplegado. | Cubrir cierres por ISIN y hora, completar reconstrucción y exposiciones, no asumir acceso al bróker. No usar subyacentes para reemplazar derivados. |
| 6. Auditoría y aprendizaje | [Registro de señales](https://github.com/Alphagolf17/observatorio-6plus1/tree/c776e4c495597bbbc584ca068632575319a8ddf0/registro_senales.py), [analistas](https://github.com/Alphagolf17/observatorio-6plus1/tree/c776e4c495597bbbc584ca068632575319a8ddf0/registro_analistas.py) y [estudio de acontecimientos](https://github.com/Alphagolf17/observatorio-6plus1/tree/c776e4c495597bbbc584ca068632575319a8ddf0/estudio_eventos.py) parciales. Informe privado y alertas ya activos, fuera del repositorio; no son un feed en tiempo real. | Archivo inmutable de modelos y predicciones, evaluación al vencer el horizonte, errores y oportunidades perdidas, integración de resultados y revisión prospectiva. |

## Incidente P0 y trabajo en curso
- El [PR #1](https://github.com/Alphagolf17/observatorio-6plus1/pull/1) está **desplegado** en main. El [primer run nocturno](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47215735869) falló: primero SMH venía atrasado; en el segundo intento faltó el cierre ajustado de SPY para el radar multiactivo. Los artefactos parciales sirven solo para diagnóstico.
- El [respaldo anterior verificado](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47073395222) corresponde al cierre del **2 de diciembre de 2026**: integridad, cinco cierres consistentes, 20/20 y rotación/diagnóstico concordantes. Es de una versión anterior, sin el nuevo manifiesto; no pasa como ZIP fresco ni como evidencia de estabilidad del PR.
- El [arreglo candidato](https://github.com/Alphagolf17/observatorio-6plus1/commit/b64da9f489e6329f6ba9d0a081d41e8766af023d) pasó 57 pruebas locales; las corridas aisladas de esa revisión no terminaron. Una comprobación posterior recuperó cierres numéricos de Yahoo para cinco símbolos, lo que no prueba el proceso completo. No lanzar reintentos de producción en ráfaga ni tocar main para forzar una corrida.
- **Probado localmente y en GitHub Actions con datos sintéticos, no desplegado.** El [commit 82bed84](https://github.com/Alphagolf17/observatorio-6plus1/commit/82bed846873173bd4dbe71515d081879a9b3a4c5) calcula el corte antes de recopilar y verifica una instantánea antes de persistir o publicar. Pasaron 68 pruebas locales; los artefactos reales fallidos `15779818019` y `15798486089` fueron rechazados sin crear una instantánea publicable. La [corrida aislada 47322120603](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47322120603) dejó un ZIP sintético descargado y comprobado (SHA-256 `d98a21049ccb601bd637ed17b258c0296e00da8bc8170d5b174305c8d0db71ca`). El replay local del respaldo del 2 de diciembre, con manifiesto, rotación y diagnóstico regenerados, también pasó con 13 series y 20 activos. Ninguna de estas pruebas acredita un nuevo cierre en producción.
- **Primer éxito integral de producción tras la incidencia.** La [ejecución programada 47327207019](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47327207019) ejecutó `c776e4c` sin la protección nueva, produjo el cierre del 3 de diciembre y guardó los históricos en `20ad469`. Se descargó el artefacto `15837891473`, comprobado por SHA-256 `88651825d11d814d551bd2f58e0cc9a44d92ea7756c8be0dc65de4c3308e4296`, CRC, 13 series, 20 activos, rotación y diagnóstico. El candidato del [PR #3](https://github.com/Alphagolf17/observatorio-6plus1/pull/3) también aceptó los 94 archivos idénticos de esa corrida con su corte real, en una repetición local sin proveedores.
- **Segunda protección probada en rama:** [7b62dda](https://github.com/Alphagolf17/observatorio-6plus1/commit/7b62dda6d4dce9a039abf9797d23fb8ad072ad48) verifica antes de subir y solo persiste tras una subida correcta si `main` no cambió y el contenido coincide. Las ejecuciones ajenas a `main` se etiquetan como no productivas. 73 pruebas locales, cinco sobre réplica Git sin red. [Validación aislada 47382417846](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47382417846) exitosa; se abrió y comprobó el ZIP sintético `15864772587`. No desplegado.
- **Selección del informe comprobada:** el [selector 4b4caa9](https://github.com/Alphagolf17/observatorio-6plus1/commit/4b4caa91361a05abece46e5d86a78351c4530283) excluye un run fallido aunque su ZIP tenga el nombre de producción. Probado con `47215735869` (dos parciales rechazados antes de abrirlos) y `47327207019` (ZIP válido del 03/12), y con [29 pruebas aisladas en Actions](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47408755751). El informe exige identidad, éxito, vigencia e integridad sin cambiar de horario.
- **Seguimiento reproducible de estabilidad:** [verificador b281e53](https://github.com/Alphagolf17/observatorio-6plus1/commit/b281e536e9373d6cb753396c3d77247326de37e0) excluye duplicados, lanzamientos manuales y resultados que no tengan un ZIP validado; una sesión omitida o un fallo rompe la racha. [35 pruebas en rama](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47443951417); el run real `47327207019` da 0/2 confirmaciones posteriores.
- **Regresión histórica comprobada:** siete ZIP de ejecuciones fallidas entre el 18 y el 28 de noviembre pasaron SHA-256 y CRC pero los siete tenían 19/20 activos, advertencia de `BTC-USD` y ningún diagnóstico. Ejemplos: [18 de noviembre](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/44429294223), [25 de noviembre](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/45729089437) y [27 de noviembre](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/46109793034), por sesión del radar. El cierre válido del 3 de diciembre sí conserva las fechas separadas de Bitcoin (UTC) y GLD (Nueva York). Falta comprobar esas fechas y sus estados dentro de la puerta de publicación, además de la cobertura global.
- **4 de diciembre: producción terminó en verde, pero el ZIP no fue elegible.** [Ejecución programada 47480108766](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47480108766), artefacto `15915138699` con SHA-256 y CRC comprobados: 19/20 activos, Bitcoin con último día UTC observado 3 de diciembre y esperado 4; diagnóstico parcial. El workflow vigente sí registró la clasificación y la señal del día 4 ([8259c82](https://github.com/Alphagolf17/observatorio-6plus1/commit/8259c82cc0f3938ae8d88f9631da2d2eee91efe8)); no usarlas como evidencia validada. En una repetición offline, el candidato bloqueó la publicación y no dejó destino. La racha se rompe; el último ZIP verificable sigue siendo del día 3. No se revirtió ni relanzó producción.
- **Validación independiente probada en rama:** [GitHub Actions](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47496592485), commit `416d911`: verifica días, zona, fuente, hora y estado separados de BTC y GLD. 87 pruebas locales, 38 enfocadas, y ZIP real del día 3 aceptado; rechaza un BTC atrasado incluso con ranking 20/20. No repone un cierre ausente ni está desplegada.
- **Rotación tras una foto parcial:** [verificación aislada](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47512694066), `6d987d4`. La fecha parcial se conserva para diagnóstico pero no sirve de referencia ni prolonga la persistencia. Con las fotos reales del 3 y 4 y una foto posterior sintética, la comparación usa el 3 y anota que saltó el 4. 88 pruebas locales; sin desplegar.
- **Referencia histórica dentro del ZIP:** [ejecución aislada satisfactoria](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47545612151), `1ac8f08`. 91 pruebas locales; se acepta el ZIP real del 3 de diciembre y se rechaza una copia con la foto anterior reducida de 20 a 19 activos, incluso si su resumen dice que es comparable. Sin despliegue.
- **Recuperación de la foto de la misma sesión:** [74abfa4](https://github.com/Alphagolf17/observatorio-6plus1/commit/74abfa4ab9b35dc32fc4945e09e288c1208477eb) preserva la foto parcial intacta si llega una completa posterior y bloquea un ZIP que aún tenga una foto actual incompleta. 95 pruebas locales y [CI aislada](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47580657756). ZIP real del 3 aceptado; real del 4 rechazado, como corresponde. No desplegado.
- **Siguiente paso verificable:** vigilar dos ejecuciones programadas posteriores consecutivas válidas, sin duplicar la misma sesión, y comprobar en aislamiento el circuito integrado de la protección pendiente antes de fusionar. Ante nuevos fallos se usa solo el último respaldo bueno, con su fecha explícita; no se publican parciales ni se cambian horarios.

- **Piloto BTC, fuera de producción:** [contraste offline Kraken](https://github.com/Alphagolf17/observatorio-6plus1/commit/0b0d8a4f92566e77f48ef22194285cb8a8ad1b8d). 22/22 días UTC con velas horarias completas y cierre diario idéntico al de la última hora; cuatro pruebas locales. Un día de Coinbase no concuerda con su propia última vela horaria. No equivale a certificar compatibilidad con Yahoo ni habilita un sustituto en el ranking.
- **Fuente BTC independiente, experimental:** [4a0dd8e](https://github.com/Alphagolf17/observatorio-6plus1/commit/4a0dd8e4c9bea9ce52adbcd94d9e087d5317abdb) excluye la vela provisional según su hora de captura y rechaza capturas posteriores al corte. Seis pruebas y 23/23 días completos con coincidencia del cierre diario y horario en Kraken. No sustituye a Yahoo ni alimenta el radar. Contraste retrospectivo del 6/12, 14:06 UTC: los 23 días comunes de Kraken y Yahoo vía yfinance 1.8.0 difirieron en 1,24 puntos básicos de mediana y 16,41 de máximo (4/12). Los ocho ZIP degradados registraban el día anterior; Yahoo ahora devuelve esos cierres, pero no se conoce su hora original de publicación. La comparación no autoriza a mezclar fuentes. [Sonda prospectiva](https://github.com/Alphagolf17/observatorio-6plus1/commit/7f44324226a019553e3a223d0e07656f6666b2d6): registra hora, sesión y resultado con una sola consulta, sin publicar precios ni consumir claves. Distingue sesión abierta, dato ausente e inválido; 10 pruebas del piloto. Usarla junto a la próxima corrida real, no interpretarla como hora exacta de publicación. [Log del radar parcial](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47480108766/job/145548767891): a las 04:43:31 UTC del 5/12, con yfinance 1.8.0, el último cierre utilizable por el ranking era el 3/12 aunque la sesión objetivo era el 4/12. En 10 logs programados (ocho con cobertura 19/20 y dos controles 20/20) se instaló yfinance 1.8.0. El [cierre del 25/11](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/45729089437/job/139606319219) quedó 19/20 al primer intento observado; la [ejecución del día siguiente](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/45917274567/job/140239414947) informó 20/20 para la misma sesión, sin cambio de versión. Eso descarta una diferencia de esa versión en la muestra, no identifica la causa en el proveedor ni valida el ZIP antiguo con el contrato actual. Próxima comprobación: muestra temprana el 8/12 a partir de las 00:05 UTC y contraste con el ZIP normal, sin alterar el workflow.
- **Control prospectivo de fin de semana (6/12 UTC):** la sonda [7f44324](https://github.com/Alphagolf17/observatorio-6plus1/commit/7f44324226a019553e3a223d0e07656f6666b2d6) devolvió 364 filas cerradas sin el domingo a las 01:57:42 UTC del 7/12; el último día recibido era el sábado. A las 01:58:08 UTC, Kraken sí tenía el domingo verificable con sus 24 velas horarias y coincidencia con su diario. Muestras desde entorno de diagnóstico, no desde GitHub Actions: no demuestran la hora de publicación ni que Kraken sea intercambiable. El domingo no cuenta para estabilidad NY. En local, combinar el `main` ceca7ca con el PR #3 `dc2be5e` no generó conflictos: 108 pruebas, ZIP 3/12 aceptado y ZIP 4/12 rechazado; no se fusionó ni desplegó. Segundo sondeo a las 05:04:18 UTC: mismo dato ausente. A las 05:04:30 UTC, respuesta directa de Yahoo Chart HTTP 200 para intervalo explícito, calendario UTC, tenía fila 6/12 con OHLCV y `adjclose` nulos; filas vecinas con datos (la del 7 seguía provisional). Esto verifica que no era solo un descarte local de yfinance en ese contraste, no identifica el motivo interno de Yahoo ni asegura que los ZIP previos sufrieran el mismo modo. A las 08:03:14 UTC, el mismo sondeo sí observó el domingo (365 filas). La consulta directa de las 08:03:24 también devolvió cierre numérico. Ventana observada de cambio 05:04:30–08:03:24 UTC; son muestras, no hora exacta ni garantía. La diferencia de cierre respecto a Kraken fue 4,99 pb en este caso: no se mezclan las fuentes.
- **Disponibilidad del ranking:** [bd04b42](https://github.com/Alphagolf17/observatorio-6plus1/commit/bd04b42a74e0183da5a32b2d20958ff72f458c68) rechaza un ranking supuestamente completo antes de terminar el día UTC de BTC, aunque su bloque independiente del día anterior sea válido. 97 pruebas locales. El cron nominal de 23:37 UTC cae 23 minutos antes; el ZIP parcial del 4, sin embargo, se generó 4 h 43 min después de medianoche y no se explica por ese conflicto. Sin cambios de horario ni despliegue.
- **Universo y fechas exactos:** [2d3ec95](https://github.com/Alphagolf17/observatorio-6plus1/commit/2d3ec955237f5c207c47cc6a35062e3aaf14ed92) comparte la lista oficial entre generador y puerta. No basta sumar 20: rechaza si se ha sustituido un activo o si un cierre pertenece a otra sesión. 99 pruebas locales; el ZIP bueno del 3 sigue pasando. Sin despliegue.
- **Valores de la fotografía canónica:** [2258177](https://github.com/Alphagolf17/observatorio-6plus1/commit/22581773b6967393503016483b631f0408e6a2de) exige precios positivos e historial suficiente y verifica que rotación use los valores de la foto conservada. 102 pruebas locales; ZIP bueno del 3 aceptado. Sin despliegue.
- **Integridad de las descargas:** [a89a670](https://github.com/Alphagolf17/observatorio-6plus1/commit/a89a670faf4814c1b7fbae893ea7195362316b0e) rechaza cierres duplicados por sesión antes de filtrar precios, y columnas ambiguas o de otro símbolo. 108 pruebas locales, descarga pública de SPY y BTC con esquemas correctos, ZIP real del 3/12 aceptado y el parcial del 4/12 rechazado. [CI aislada](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47714072618) exitosa con seis pruebas congeladas en pandas 2.3.3/yfinance 1.8.0 y ZIP sintético. No es una corrida integral ni despliegue.
- **Publicación integral simulada:** [a8de176](https://github.com/Alphagolf17/observatorio-6plus1/commit/a8de1763492214a0a825e0739a2f12d878a1bcd5) ejercita preparación, comprobación y escritura mediante los scripts reales, ZIP y remoto Git temporal. El candidato completo se verifica byte a byte; candidato parcial o transferencia simulada fallida preservan ZIP previo, históricos y señales. 112 pruebas locales y [CI aislada exitosa](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47776972336); no prueba fallos reales del servicio de subida ni la recopilación completa con proveedores. No despliegue; próxima corrida en el main actual.
- **ZIP subido pero no publicable:** [ba35b66](https://github.com/Alphagolf17/observatorio-6plus1/commit/ba35b66ccb8385ffacd00eb003aac1c69173dc16) simula que otro cambio llega a `main` entre la subida y la persistencia. El script aborta, conserva los históricos, las señales y el ZIP anterior, y el selector rechaza el ZIP nuevo íntegro si la ejecución acaba en fallo. 113 pruebas locales. [CI aislada](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47806738417); sin despliegue.
- **Laboratorio, piloto de calendario:** [d01e99d](https://github.com/Alphagolf17/observatorio-6plus1/commit/d01e99d1e741ed769e15222d144dbc99fd14e3b7) valida con tres barras congeladas el festivo del 24/11/2022 y el cierre anticipado del 25/11 en NYSE Arca; si falta la primera apertura elegible no se salta a la siguiente. 95 pruebas de la rama. Calendario acotado y precios ajustados: no acredita ejecución real ni rentabilidad; sin producción ni muestra reservada. En [8a9453e](https://github.com/Alphagolf17/observatorio-6plus1/commit/8a9453e647a0893144e44cd905f894ec8c78bbe6), cuatro barras de 2022 verifican las transiciones de marzo y noviembre: la apertura local 09:30 ET equivale a 13:30 o 14:30 UTC. Se rechazan tanto una zona UTC fija con precios completos como un calendario válido con la apertura ausente; 18 pruebas específicas del contrato y pilotos.
- **Precio de una misma sesión coherente:** [0460aed](https://github.com/Alphagolf17/observatorio-6plus1/commit/0460aedd6926f7852e47ec5d58ff295138bb832c) rechaza discrepancias de BTC/GLD entre el ranking y el cierre independiente si comparten fuente e instrumento y tienen la misma fecha; no obliga a igualar precios de distintas sesiones. 115 pruebas locales; ZIP del 3/12 aceptado y ZIP parcial del 4/12 rechazado con los metadatos de GitHub. Sin despliegue. En cartera se conciliaron los apuntes de los warrants, pero aún faltan sus cierres históricos por ISIN; no se usa el subyacente.
- **Reversión ensayada sin escribir a GitHub:** integración local de `0460aedd` sobre `ceca7ca` (115 pruebas), commit simulado de una entrada en cada uno de `historico/`, `historico_multiactivo/` y `registro_senales/`, y reversión del merge por su primer padre. 49 pruebas del código previo; árbol idéntico al de `ceca7ca` salvo las tres entradas posteriores conservadas. Si se despliega y aparece una regresión del código, ensayar sobre el `main` real de ese momento, revisar el diff y usar un nuevo commit de reversión, nunca reset ni force. No revertir por un retraso del proveedor por sí solo ni seleccionar un ZIP parcial como respaldo. El ensayo no prueba permisos remotos ni conflictos futuros. Esta noche sigue en el `main` actual.
- **No mezclar versiones en la racha:** [cfba4d4](https://github.com/Alphagolf17/observatorio-6plus1/commit/cfba4d4c3edf5729708d3da006a76718635563c4) añade `--version-verificada` al auditor. Para acreditar la fase 1, usar la versión del despliegue revisado: acepta el mismo commit o descendientes con actualizaciones de datos esperadas, corta la racha si cambia código o no puede verificar el SHA. Sin esa opción solo audita la secuencia de ZIP, no un despliegue. 117 pruebas locales. Con SHA reales aceptó el avance solo de históricos de `c776e4c` a `ceca7ca` y rechazó el `main` actual respecto del parche sin desplegar. No fija las versiones de dependencias ni acredita la nueva ejecución real.
- **Base de precios del laboratorio:** [7fd9bc8](https://github.com/Alphagolf17/observatorio-6plus1/commit/7fd9bc856d7da2ceaab1b26a7a1c133b0d225c67) separa rendimientos ajustados de precios nominales para ejecución e impide sumar un dividendo explícito al ajuste. Contraste puntual con una distribución SPY de diciembre de 2022 publicada por el emisor y un cierre nominal de esa fecha; no hay respaldo nominal continuo para el histórico largo. 102 pruebas de la rama; no se evaluó estrategia, no se consultó la reserva ni se tocó producción.
- **Control de la noche 7–8/12 (03:06 CET):** yfinance 1.8.0 no devolvió el cierre BTC del lunes a las 00:06 y 02:05 UTC; última fila válida del domingo. La respuesta directa de Yahoo Chart 02:06 UTC incluyó la fecha del lunes con OHLCV y ajuste nulos. Kraken sí presentó 24 horas completas y su cierre diario coincidió con la última horaria; contraste de otra plaza, no sustitución. GitHub seguía sin registrar corrida nueva del radar en main; no atribuirle el diagnóstico de esta sonda ni contar el ZIP del viernes como completo. Último respaldo elegible, cierre 3/12. [CI aislada del auditor](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/47940871105) exitosa, sin despliegue. Siguiente: cotejar hora real de generación, SHA y ZIP de la programación cuando aparezca.
- **Recuperación observada del cierre BTC del lunes:** ausente a las 04:57 UTC, presente en yfinance 1.8.0 a las 07:56:59 UTC y en Yahoo Chart a las 07:57:16 UTC. Ventana observada, no hora exacta de publicación. La diferencia frente al cierre Kraken es 0,72 pb; no autoriza sustituir la fuente. A las 07:57 UTC la corrida nocturna no aparecía. [GitHub notificó una incidencia](https://stspg.io/cnznxb68y8n8) el 7/12, resuelta a las 20:09 UTC antes del horario nominal 23:37 UTC; no hay vínculo probado. Se mantiene el respaldo 3/12 y el PR #3 en borrador.
- **La corrida programada sí llegó, pero falló el contrato de rotación:** [48020610688](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/48020610688), main `ceca7ca`, inicio 08:32:50 UTC, radar 08:33:13 UTC, ZIP `16150171013` publicado a las 08:33:22 UTC (SHA-256 `63f0bd743e633cf0a259396542b9e2f461d22ee287a97062a96c770483f84c62`, CRC sin errores). Cierre NY 7/12, 13 series, radar 20/20 y BTC del lunes ya presente, diagnóstico generado. El selector lo rechaza: la rotación usó el 4/12 (19 símbolos) como referencia. Con los datos del ZIP congelados, ejecuté scripts confiables de la rama `cfba4d4` para regenerar rotación/diagnóstico; saltó el parcial, tomó el 3/12 y comparó 20 de 20, y la puerta aceptó el resultado simulado. No se publicó ni reescribió el ZIP real; respaldo válido todavía 3/12. Es prueba sobre datos reales del arreglo de rotación, no estabilidad productiva ni autorización para repetir el run.

## Plan por fases; aceptación y dependencias

| Fase / prioridad | Tarea y dependencias | Criterio de aceptación |
|---|---|---|
| 1 · P0 | Estabilizar ZIP/workflow; antes que ampliar producción. | Pruebas de retraso, proveedor incompatible, cierre ausente, calendario/zonas, sesiones incompletas, splits, anomalías y duplicados. ZIP con CRC e inventario, manifiesto y base de precios, históricos sin contaminación, rotación y diagnóstico con fecha y cobertura acordes. Parcial/experimental no elegible. Validación aislada, luego **un éxito integral en main** con artefacto abierto y **al menos dos ejecuciones programadas posteriores consecutivas** con controles correctos; una degradada correcta no cuenta como éxito de datos frescos. |
| 2 · P1 | Consolidar datos; depende del contrato P0. Expandir a 15–25 años si existe información fiable, sin extrapolar. | Cada observación con instrumento/ISIN, mercado, divisa, calendario, hora de mercado, captura, publicación si conocida, fuente, tipo/base de ajuste, licencia y calidad. Valores originales y revisiones preservados, transformaciones reproducibles y vigencia explícita. ALFRED o fuente equivalente; sin hora conocida utilizar corte conservador. Fundamentales, resultados y componentes históricos de índices sujetos a la misma disponibilidad y control de supervivencia. Sin ese dato: exploratorio o excluido. |
| 3 · P1 | Laboratorio separado; usa datos aptos de fase 2 y los scripts existentes. | Configuración y datos identificables por versión/huella, hipótesis cerrada antes de evaluar, purga, prueba reservada y métricas reproducibles. Ver [registro](HIPOTESIS_EXPERIMENTOS.md) y [referencias](REFERENCIAS_COMPARACION.md). |
| 4 · P1 | Investigar cambios de régimen, suelos/techos, liquidez y rotación; el detector actual es piloto, no orden. | Definiciones de resultado congeladas; medir avisos acertados, falsos, omisiones, latencia y pérdida antes de recuperar. Evaluar aporte incremental, redundancia, costes, regímenes y múltiples pruebas. Conservar resultados negativos. |
| 5 · P1 | Validar finalistas, con fases 2–4 completas para cada candidato. | Resultados con costes realistas, comparadores de riesgo equivalente, test no reutilizado para elegir parámetros y seguimiento sin dinero real. Incertidumbre, episodios independientes y utilidad económica explícitos; el mejor ajuste retrospectivo no basta. |
| 6 · P2 | Integrar señales aceptadas en motor 6+1, no cambiar pesos de oficio. | 25 fundamentales, 25 valoración, 20 técnica, 15 macro/sector, 15 catalizadores/asimetría; eventos, riesgos, invalidación y ejecución aparte. Por valor: tesis, evidencia a favor/en contra, escenarios fundados, régimen, técnica, catalizadores, riesgo, entrada/salida, horizonte y calidad. Ausencia de dato no se puntúa ni se rellena; admitir abstención. |
| 7 · P1 en paralelo sin bloquear P0 | Cartera, informe y alertas; mantener horarios vigentes. | TWR y TIR de flujos (y realizado/no realizado) solo con base suficiente; riesgo, concentración, geografía, divisa, factores compartidos y exposición indirecta y apalancada; costes/fiscalidad por separado. Conciliar operaciones, dividendos, intereses y caja. Reserva no vigente: confirmar antes de utilizarla. Para un pase intradía nuevo, medir utilidad y coste, no anunciarlo antes de comprobarlo. |
| 8 · P2 | Mantener seguimiento, auditoría y revisión; trazas desde las fases anteriores. | Señal original inmutable con ID, emisión, datos entonces disponibles, versiones, activo, horizonte, hipótesis, justificación, invalidación, referencia y resultado separado al vencimiento. Incluir falsos positivos y omisiones, ventana de simulación acorde con frecuencia e incertidumbre, reglas de revisión explícitas. No recalibrar por rachas; versionar y preservar anteriores. |

[PR #6](https://github.com/Alphagolf17/observatorio-6plus1/pull/6) ya integrado: ejecución simulada en la primera apertura comprobada, precios nominales y control del doble cómputo de dividendos. 31 pruebas sobre el candidato; no es una señal validada.

**Riesgo temporal en la comparación 365d (24/12/2026):** `lab_drawdown.py` calcula además de máxima caída la duración bajo máximo, recuperación completa y caídas pendientes; ya se usa en `comparativa_spy_365d.py` sobre la misma curva, sin cambiar señales ni costes. Reproducción del corte 2017–2019 con campos anteriores idénticos; detalle en HIPOTESIS_EXPERIMENTOS.md. Herramienta descriptiva de investigación, no señal ni validación estadística.

**Otros pilotos de laboratorio:** [walk-forward con purga y reserva](https://github.com/Alphagolf17/observatorio-6plus1/commit/50bf500024ef4d5469b388a1e357c8420c55a715), siete pruebas repetidas desde GitHub. El piloto SMA20 frente a la base simple está en el registro de hipótesis. [Panel macro por hora de corte](https://github.com/Alphagolf17/observatorio-6plus1/commit/d7ee8f9aec2e7868a317243e310f3189b3c8938d), 18 pruebas repetidas, impide usar revisiones futuras y aplica un corte conservador si falta la hora. [Caso real de empleo estadounidense](https://github.com/Alphagolf17/observatorio-6plus1/commit/2c3a1722cf3dcbaa6b691930abce1e1ed1cf5680): cuatro ediciones de ALFRED, ausencia previa y tres versiones contrastadas con BLS. 21 pruebas del laboratorio y repetición independiente del verificador en vivo. [Auditoría de crédito high yield](https://github.com/Alphagolf17/observatorio-6plus1/commit/510293b79871f2eb19e3607078a018a7abd88e04): 2016–2022 excluido porque FRED/ALFRED no acreditaron cobertura. El control de elegibilidad rechaza cortes ausentes; 25 pruebas, sin usar la reserva. No hay señal validada. [Alternativa de crédito amplia NFCICREDIT](https://github.com/Alphagolf17/observatorio-6plus1/commit/4667d353cc0e33589ca034e5692be12ff2dedc55): repetidas 77 pruebas del repositorio y tres pares reales de ediciones ALFRED, incluidas fechas de 2016, 2020 y 2022. Verifica solo esas ventanas de disponibilidad. [Muestra predefinida posterior](https://github.com/Alphagolf17/observatorio-6plus1/commit/326aaae33a6aaf2cb1f1150594b3bb4a9f4efb7e): 6/6 pares martes–miércoles (12 consultas sin reintentos), nueve semanas distintas verificadas al sumar el piloto. 80 pruebas repetidas desde el SHA. No acredita cobertura continua ni hora intradía; NFCICREDIT no sustituye al spread high yield ni entra en el radar. [Precios de ejecución posteriores a la señal](https://github.com/Alphagolf17/observatorio-6plus1/commit/8c67c4774a7b3a444d55c6c0cb441dc562016666): una prueba confirma que el comparador 365d ya usa aperturas de las siguientes barras observadas; el contrato nuevo exige orden temporal estricto y zonas explícitas. 85 pruebas repetidas en la rama. No valida continuidad del calendario, liquidez o precios nominales ejecutables; no se usó la reserva. [Primera apertura conocida](https://github.com/Alphagolf17/observatorio-6plus1/commit/84186da35e20770bb52b0b97c3ca8116edadbcd3): el simulador rechaza si falta el precio de la primera apertura elegible, en lugar de saltar de sesión; el llamador debe suministrar un calendario fiable y completo. 91 pruebas repetidas; no se modificó la comparativa ni se usó la reserva.

### Cola de fuentes y universo
Calidad y utilidad antes que cantidad: ampliar de 20 a 150 por lotes, sin mezclar el radar y el universo de investigación. RSP/SOXX: integrados como complemento; no equivalen a flujos. Japón (EWJ) e India (INDA) amplían el suplemento con tres horizontes frente a SPY, sin sustituir mercados locales ni ampliar el denominador de 20. Son ETF en USD al cierre regular de EE. UU.; calendarios cotejados para 2026–2027. Una descarga fallida no bloquea la publicación del núcleo. El [saldo diario del Tesoro](TGA_DIARIO.md) se consulta con un comando independiente; no sustituye a WTREGEN ni afecta al radar. No hay disponibilidad histórica verificable hora a hora. El balance semanal oficial del Eurosistema está disponible por separado con `python bce_balance_semanal.py`: activo total en millones de euros, semana ISO y fecha de captura. No es liquidez neta ni incluye hora de publicación o ediciones históricas; no se suma a la Fed ni alimenta el semáforo. El [Banco de Japón](https://www.boj.or.jp/en/statistics/boj/other/acmai/release/index.htm) también se consulta separadamente con `python boj_balance.py` (miles de yenes, fecha de balance y fecha local de publicación sin hora); compara los dos últimos comunicados, no mide liquidez neta ni cambia el radar.
El [balance del Banco Popular de China](https://www.pbc.gov.cn/diaochatongjisi/116219/116319/2026ntjsj/hbtjgl/index.html) se consulta con `python pboc_balance.py` (o `--year AÑO`). Exige unidad original, meses cerrados y activo igual al pasivo publicado. Devuelve millones de CNY y variación solo respecto al mes inmediatamente anterior disponible en la misma tabla. Registra la captura, no infiere fecha de publicación ni datos disponibles históricamente. Uso descriptivo local; no descarga datos al repositorio, no publica tablas ni interviene en el radar.

**Plazos de volatilidad de SPX:** `python volatilidad_plazos.py --sesion AAAA-MM-DD --vix VIX_History.csv --vix3m VIX3M_History.csv` compara cierres de una sesión y rechaza datos ausentes o duplicados en lugar de mezclar fechas. Usa archivos locales de [Cboe](https://www.cboe.com/tradable-products/vix/vix-historical-data) cuya identidad debe comprobar quien los aporta (ambos CSV tienen la misma cabecera). No descarga, archiva ni redistribuye tablas. La diferencia es VIX3M (93 días) menos VIX (30 días) en puntos de volatilidad. No es la curva de futuros VIX, ni mide una probabilidad, ni aporta señal validada. No modifica radar ni semáforo.

**Agenda macro de EE. UU.:** `python calendario_bls.py --dias 7` lee el [iCal oficial del BLS](https://www.bls.gov/help/hlpiCAL.htm), con horas previstas en UTC y Madrid, UID del evento y fecha de captura. Es una agenda, no acredita publicación efectiva ni cobertura fuera de la ventana del feed. Con `--fuente bea` usa el [iCal oficial del BEA](https://www.bea.gov/news/schedule/icalendar) para publicaciones como PIB y renta y gasto personal; interpreta la hora UTC explícita del feed. BLS sigue siendo el valor por defecto. No crea alertas ni cambia el calendario bursátil del radar. Por separado, `python calendario_fed_g17.py --mes AAAA-MM` consulta la publicación mensual de producción industrial en el [calendario oficial de la Fed](https://www.federalreserve.gov/data/releaseschedule.htm) y conserva hora prevista UTC/Madrid y fecha de captura. No deduce fechas si el mes no está disponible, ni incluye revisiones anuales identificadas como tales o resultados empresariales. Con `--fomc` incorpora las filas inequívocas de reunión, rueda y actas del mismo calendario oficial; la vista común lo activa por defecto sin otra consulta ni cambio de fuente. Distingue las tres horas previstas y omite filas ambiguas conservando G.17 y las demás filas verificadas. No confirma celebraciones ni decisiones. Contraste del 24/12: actas del 8–9/12 previstas el 30/12 a las 20:00 CET. Con `--h41` incluye el calendario de balances/reservas H.4.1 (activado en la vista común): valida las fechas múltiples explícitas, no inventa jueves ni fecha de observación. Contraste del 24/12: publicación desplazada al lunes 28/12 a las 22:30 CET según el calendario oficial, no acredita publicación efectiva.

**Agenda del BCE:** `python calendario_bce.py` consulta la [agenda semanal oficial](https://www.ecb.europa.eu/press/calendars/weekly/html/index.en.html) para decisión de tipos y rueda de prensa. Expone su cobertura y horarios previstos en UTC/Madrid, sin inferir fechas fuera del período ni publicación efectiva. Contraste del 13/12/2026: el día 17, decisión a las 14:15 y rueda a las 14:45 CET. No activa alertas ni cambia el radar.

**Vista común para el informe:** `python agenda_macro.py --dias 7` ordena BLS, BEA, Fed G.17 y BCE por UTC y muestra Madrid, procedencia y cobertura por fuente. Si falla una fuente conserva el resto e indica el fallo; una consulta correcta no certifica que todo el intervalo esté cubierto. Prueba real 13/12: cuatro fuentes, PPI el 15, G.17 el 16, decisión y rueda del BCE el 17 y PIB/renta-gasto de BEA el 23. Horas previstas, no publicación efectiva. Se usa en el informe diario desde el 15/12 y no toca el radar. Añade solo ventas minoristas adelantadas del [calendario del Census](https://www.census.gov/retail/release_schedule.html): conserva el mes de referencia, separa fechas todavía no anunciadas y aplica las 08:30 de Nueva York con su zona horaria. No lee la segunda tabla de ventas/inventarios ni confirma publicaciones.

**Coherencia del histórico ajustado:** `python auditar_historico_ajustado.py` verifica metadatos declarados y orden de fechas por archivo, y muestra fechas que difieren de SPY. Los cinco CSV del corte 11/12/2026 coinciden en 2.752 fechas entre 04/01/2016 y 11/12/2026. La coincidencia no valida el calendario oficial, huecos compartidos, precios o disponibilidad histórica; no cambia el downloader ni el workflow. Con `--calendario-2026`, contrasta cierres de sesión principal de [NYSE Arca](https://www.nyse.com/trade/hours-calendars) y [Nasdaq](https://www.nasdaq.com/market-activity/stock-market-holiday-schedule) hasta la primera captura del lote, solo para 2026 y con ASML de Nasdaq, no Euronext. En el lote al 11/12 se esperaban 238 sesiones y constaban en los cinco símbolos, sin fechas adicionales. No cubre años anteriores ni fecha de publicación.

1. Liquidez Fed/Tesoro/RRP y global (BCE, Banco de Japón, China); tipos nominales/reales, curvas, dólar/divisas.
2. Crédito HY/IG y tecnológico, estructura de volatilidad, amplitud/concentración, rotación, flujos de ETF/fondos y CFTC.
3. Calendarios macro, resultados y vencimientos; valoraciones y revisiones de beneficios con sello temporal; opciones/GEX, dealers, CTA, 0DTE y profundidad solo si fuente, metodología y licencia lo permiten. Marcar observado, estimado, proxy o no disponible. Precio, volumen o fortaleza relativa no equivalen a flujos.

### Lectura diaria y fuentes humanas
Orden del informe: calidad de datos, régimen, cambios, liquidez/crédito/volatilidad/amplitud, rotación, catalizadores, oportunidades, posiciones, condiciones de entrada/salida/invalidez, evidencia e incertidumbre. Distinguir cierre/intradía y descriptivo/experimental/validado; alertar solo por cambios materiales. Mantener el seguimiento de Cava, La Pizarra de Andrés y otras fuentes verificables, sin inferir tesis por títulos. Registrar predicciones concretas antes de su resultado. Para acontecimientos políticos distinguir propuesta, anuncio, firma y aplicación, hora y mercado; observar los activos expuestos y no inferir causalidad. No introducir narrativas no reproducibles en el modelo.

## Estados, evaluación y mantenimiento
Usar estados separados por componente: **pendiente · en desarrollo · desarrollado · probado localmente · validado mediante ejecución integral · desplegado en producción · en seguimiento prospectivo · validado estadísticamente para un uso concreto · descartado/suspendido**. Una ejecución integral en rama no es despliegue; código desplegado no implica estabilidad ni ventaja. Añadir a cada avance fecha, alcance, evidencia (archivo, commit, test, ejecución o artefacto), dependencia restante, siguiente prueba y criterio de reversión. Actualizar esta hoja y los registros en cambios materiales; revisar permisos y presupuesto de ejecución. Los resultados sin ventaja quedan registrados, no se borran ni se redefinen retrospectivamente.

**Validación de comparaciones en el informe integrado (18/12/2026):** `informe_diario.py` exige USD, misma sesión y diferencias finitas para RSP/SOXX/Asia. Omite solo el dato no comparable; no cambia el radar, la puerta de publicación ni sus umbrales. Pruebas focales y reproducción con el ZIP íntegro del 16/12. Cierre en producción: verificar su primer informe adjunto a un ZIP íntegro.

- **Comparador SPY 365d (25/12/2026):** volatilidad, Sharpe y Sortino descriptivos, con referencia
  0%, 252 intervalos observados/año y exclusión de la marca inicial de capital sin
  operación. Prueba descriptiva 2017–2019 con histórico recortado antes de 2020:
  753 intervalos por estrategia; volatilidad 8,36% frente a 12,82%, Sharpe 0,96
  frente a 1,14. No certifica continuidad de sesiones ni ventaja de la regla.

- **Cartera (25/12/2026):** TWR de cuenta separado del benchmark; solo con totales y
  flujos completos conciliados al instante. Pruebas de ingreso/retiro, ausencia de
  marcas y comparación de cierre sin flujos. Sin esas marcas no se publica TWR real.

- **Cartera (MWR, 25/12/2026):** cálculo XIRR ACT/365 con libro externo conciliado y saldos
  documentados EUR. Agrupa días, certifica unicidad antes de resolver y comprueba
  acotación y residual. Pruebas sintéticas y contraste con libro y saldo documental privado; no publicar
  ni inferir la MWR de saldos indicativos.

- **Comparador SPY 365d (25/12/2026):** Calmar descriptivo, CAGR ACT/365 dividido
  por magnitud de máxima caída sin redondeo previo; nulo sin caída válida.
  No cambia reglas, costes ni muestra reservada.

- **Cartera, concentración directa EUR:** utilidad de valor nominal por ISIN
  aprovechando el control de cobertura; pesos, top 1/3/5 y HHI por instrumento,
  tanto sobre invertido como sobre total (si se suministra caja). Sin imputar
  faltantes: resultado parcial sin porcentajes. Pruebas sintéticas; no mide
  look-through, riesgo de derivados o exposición económica.

- **Comparador SPY 365d (26/12/2026):** métricas descriptivas de ciclos completos
  compra/venta, tasa de positivas, medias netas USD y retorno, ratio económico.
  Excluye posiciones abiertas y señales sin ejecución; no modifica reglas o costes.

- **Cartera, grupos directos:** `grupos_cartera_eur.exposicion_directa` usa
  los pesos de concentración. Una clasificación exclusiva por ISIN con tipo,
  grupo, fuente y disponibilidad declarada; distingue sector de acción, mandato
  del fondo/ETC y derivado. Desconocidos conservados, cobertura en número y
  peso; caja separada y abstención si faltan marcas. No inferir look-through,
  nominal del derivado ni exposición cuantitativa a BTC de una empresa.

- **Etiquetas de trayectoria posterior (26/12/2026):** `lab_trajectory.py`
  mide retorno final, excursiones y orden de toques a cierres con calendario
  independiente, siguiente apertura proxy, abstención ante huecos y reserva.
  Piloto descriptivo SPY 2017–2019 registrado; disponibilidad histórica no
  acreditada, pendiente antes de usar como etiqueta de validación.

- **Producción, sesión regular (26/12/2026):** `collector.market` filtra fechas
  Alpha Vantage no negociables, futuras o todavía sin cierre a STAMP UTC,
  antes del CSV. Exige el último cierre regular esperado; muestra cada descarte.
  Calendarios oficiales NYSE/Nasdaq comunes comprobados 2026–2027; años no
  acreditados no se incorporan al CSV. Run 51963969655 falló en radar multiactivo
  con referencia 25/12 festivo; fixture reproduce fecha con fila sintética,
  último cierre 24/12 a 13:00 ET documentado. Sin reintento ni cambio de horario.
  No certifica hora de publicación ni calidad del dato intradía ni sanea
  históricos anteriores; pendiente próxima ejecución integral.

- **Auditoría de histórico ajustado (26/12/2026):** nueva opción `--calendario-2025` de solo lectura, compatible con `--calendario-2026`. Coteja calendario común Arca/Nasdaq, incluido cierre extraordinario 9 de enero y anticipados. Contraste local de copia previa capturada 19/12/2026: 250 sesiones 2025 y 243 sesiones 2026 hasta 18/12, 5/5 series sin huecos ni fechas extra; no certifica el posterior commit 2d890f5. No valida precios ni disponibilidad ni modifica datos o producción.

  Contraste adicional tras reconexión: cinco blobs exactos de d73c6b7,
  captura 26/12 15:39 UTC y 2761 filas por serie. Auditoría de fechas y
  metadatos: 250/250 sesiones 2025 y 247/247 sesiones 2026 hasta 24/12,
  ninguna fecha extra (incluido 25/12) ni hueco. No se validaron precios.

- **Auditoría descriptiva de detectores (27/12/2026):** `lab_detector_audit.py`
  cuenta aciertos, falsos positivos y oportunidades no detectadas en cohortes
  explícitas completas; ausencias aparte, referencia nunca alerta y prevalencia
  observada. Reutiliza solape estructural sin inferir independencia. Piloto
  SPY 2017–2019 registrado; no genera señales ni valida inversión.

- **Cartera, escenario estático EUR:** `escenario_cartera_eur` reutiliza
  concentración y grupos directos; shock de precio EUR explícito por ISIN o
  grupo exclusivo, incluso cero. Abstención si faltan marcas, clasificación
  necesaria o shocks. Pérdida firmada y porcentajes sobre invertido y total con
  caja inmóvil cuando existe. Pruebas sintéticas; no VaR, probabilidad,
  correlación, exposición cambiaria, señal o valoración del subyacente.

- **Auditoría FRED point-in-time (27/12/2026):** `python auditar_fred_vintages.py
  --file historico/fred_vintages/fred_VIXCLS.csv --as-of 2026-12-08T23:59:59Z
  --expect 2026-11-27 --expect 2026-12-08 --expect 2026-12-05` reutiliza
  selección de versiones existente; verifica conflictos incluso antiguos,
  fechas y coherencia de captura. Metadatos de cobertura, no exporta valores.
  Archivo exacto de main 0ef8fdc (2798 versiones, 2794 fechas): primera
  captura 04/12/2026 11:40 UTC, antes de ella 0 fechas conocidas. Al corte
  08/12: 2781 fechas capturadas, 13 primeras capturas posteriores y 17 versiones
  posteriores (incl. revisiones). Observación 27/11 conserva captura 04/12
  hasta revisión registrada 09/12 07:54 UTC; 08/12 no capturada hasta 10/12,
  05/12 no figura. Información posterior solo para diagnóstico retrospectivo,
  nunca insumo as-of. No acredita hora de publicación ni reconstruye historia.

- **Complemento sectorial EE. UU. (27/12/2026):** `python sectores_complementarios.py
  --reference 2026-12-24` compara XLY, XLC, XLB y XLRE frente a SPY, 5/20/60
  sesiones completas, USD ajustado, NYSE Arca comprobada en fichas del emisor.
  Reutiliza cálculo de amplitud y descargador existente, cinco consultas
  acotadas sin reintentos propios; si falla un sector, los demás permanecen.
  Prueba real 27/12 08:05–08:07 UTC: 12/12 ventanas disponibles, tres tests
  focales. Solo CLI manual, no graba nuevas series ni modifica núcleo 20,
  fotografía, radar, workflow o gate. No mide flujos ni genera señales;
  revisar licencia y cobertura prospectiva antes de integrar en producción.

- **Investigación H-REG-001/v2 (27/12/2026):** piloto ejecutado de primera
  transición a corrección SPY desde máximo de 63 cierres, etiqueta H20 ±5%.
  670 fechas válidas 2017–19 y dos alertas (1 positiva, 1 falsa); 65
  oportunidades omitidas. Criterio descriptivo positivo pero evidencia
  insuficiente, no promover. Protocolo y CLI reproducible en hipótesis,
  sin alterar v1, reserva ni producción.

- **Agenda Tesoro EE. UU. (27/12/2026):** `python calendario_tesoro.py --dias 7`
  consulta dos tablas oficiales FiscalData v2 (calendario semanal y anuncios).
  Última fotografía semanal, confirmaciones por CUSIP y fecha de subasta,
  autoridad del anuncio; fecha ET y hora UTC solo cuando consta cierre competitivo.
  CLI separado de agenda_macro (que exige horas); no inventa hora de anuncio o
  liquidación. Prueba real 27/12 17:05 UTC: 27 eventos en 7 días, ambas fuentes
  disponibles. 13 semanas, cierre competitivo 28/12 18:00 UTC e issue 31/12,
  contrastado con PDF oficial A_20261223_2.pdf; 17 semanas previsto 29/12
  anuncio y 30/12 subasta según calendario tentativo. Cuatro tests focales,
  degradación si fuente falla/vence. No importes, flujos, compras Fed ni
  cambios en agenda conjunta/producción.

- **Sondeo histórico previo a 2016 (27/12/2026):** `python sondear_historico.py
  --symbol SPY --start 2002-01-01 --end 2016-01-01` (fin exclusivo).
  Consulta manual única, reutiliza validación OHLCV y exige índice diario,
  símbolo inequívoco, fechas dentro de ventana sin duplicados. SPY creación
  y listado 22/01/1993, USD, según ficha del emisor
  https://www.ssga.com/us/en/institutional/etfs/state-street-spdr-sp-500-etf-trust-spy.
  Contraste Yahoo/yfinance 1.8.0, 27/12 20:02:13 UTC: 3525 filas
  observadas 02/01/2002–31/12/2015; cuatro pruebas focales. Solo metadatos,
  sin guardar ni redistribuir cotizaciones; no certifica calendario,
  continuidad, disponibilidad histórica ni constituye ampliación del CSV.
  Pendiente cotejo oficial de sesiones, ajustes, licencia y continuidad
  antes de incorporar datos. Sin cambio en START, escritor semanal o reserva.

- **Cartera, atribución de escenarios:** contribuciones firmadas de pérdida EUR
  por ISIN o grupo, incluida contribución cero; listados de pérdidas y
  compensaciones ordenados. Suma de contribuciones sin redondeo individual
  y abstención si faltan marcas, clasificación o shocks. No atribución
  causal, correlaciones ni probabilidades.

- **H-REG-001/v2-T1 (28/12/2026):** mismo detector de corrección 63 cierres,
  10%, H20 ±5% en QQQ 2017–19, opción explícita --symbol QQQ, SPY
  reproducido intacto. 670 fechas válidas, 3 positivos detectados/5 falsas
  alertas/146 omisiones, 37,5% vs prevalencia 22,2388%. Criterio
  descriptivo favorable pero no validación, muestra correlacionada y
  solapada. Cinco pruebas focales, reserva intacta; no producción.

- **Auditoría de solape histórico SPY (28/12/2026):** `python auditar_empalme_spy.py
  --archive historico_inicial/market_SPY_adjusted.csv` (solo lectura 2016).
  Reutiliza normalización de sondeo/validador OHLCV; exige mismas fechas,
  ≥20 observaciones, mismo símbolo, base y fuente; moneda USD según ficha
  SPY (CSV sin campo moneda, rechaza contradicción si existe). Criterio
  predeclarado: desviación relativa >0,10% del ratio OHLC normalizado a
  ratio de primer cierre o de cociente de retornos diarios = material.
  Contraste snapshot 19/12 14:57:21 UTC vs recaptura Yahoo/yfinance 1.8.0
  28/12 04:57:57 UTC, 252/252 fechas 04/01–30/12/2016; cero diferencias
  de cobertura observada y cero materiales (máx OHLC 0,00007569%,
  retorno relativo 0,00009048%). Cuatro focales + cuatro regresión sondeo.
  No comprueba calendario independiente/huecos comunes, disponibilidad
  histórica ni autorizaciones; no empalma ni graba precios, no usa reserva.
  Repetir con descarga de extensión y validar ajustes/calendario antes de
  ampliar archivo. No modifica escritor, radar/cron/workflows.

- **Candidato de extensión SPY en un mismo lote (28/12/2026):**
  `python auditar_empalme_spy.py --archive historico_inicial/market_SPY_adjusted.csv --candidate`.
  Una consulta Yahoo/yfinance 1.8.0, [2002-01-01, 2017-01-01), mismo lote
  validado para segmento anterior y solape. Criterio previo del PR66
  sin cambiar: 10 pb, fechas coincidentes, mínimo 20; guardia de extremos
  del candidato a ≤7 días de límites (no acredita continuidad).
  Contraste 28/12 07:59:05 UTC: candidato 3525 filas 02/01/2002–31/12/2015;
  solape 252/252 fechas 2016, cero discrepancias materiales (máx OHLC
  0,00005808%, retorno relativo 0,00009730%). Snapshot previo 19/12 14:57 UTC.
  Dos nuevos tests, diez focales incl. regresión. Candidato observado,
  no validación de calendario, ajustes fuera del solape, disponibilidad
  histórica ni licencia. Pendiente cotejo oficial y licencia antes de
  guardar/ampliar archivos. No precios publicados, ni escritor/producción.

- **Escáner manual de industrias EE. UU. (28/12/2026):**
  `python sectores_complementarios.py --reference 2026-12-24 --group industries`
  compara XSW (software/servicios), XAR (aeroespacial/defensa), KRE (banca
  regional), XBI (biotecnología) frente a SPY, 5/20/60 sesiones completas.
  Los cuatro mandatos, USD y NYSE Arca cotejados con fichas oficiales
  State Street enlazadas; reutiliza calendario, cálculo y descarga
  existentes, máximo cinco consultas y degradación independiente.
  Prueba real 28/12 14:06–14:07 UTC: cierre 24/12, 12/12 ventanas,
  diferencias a 20 sesiones −1,317/+9,142/−14,806/−3,275 pp en ese orden.
  Dos tests nuevos y tres regresión. Valores descriptivos, no flujos
  ni señales; licencia de redistribución, ajustes integrales y PIT
  no acreditados. No persiste precios ni altera grupo sectorial por defecto,
  núcleo 20, radar, workflow, foto o gate.

- **Cartera, atribución de cambio EUR entre cortes:** contribuciones firmadas
  por ISIN con unidades idénticas, marcas válidas en cada sesión, misma
  plaza/divisa y tipo. Abstención del total si algún par no es comparable;
  subtotal comparable etiquetado aparte. No implica simultaneidad ni ausencia
  de operaciones, y no calcula rentabilidad, caja ni beneficio fiscal.

- **Radar de empresas · 28/12/2026 · #60, #28 y #27.** Primera prueba con
  `python informe_diario.py --archivo --consultas --empresas`, sesión del
  24/12, consulta del 28/12 a las 18:50 UTC. Cobertura de precios 19/19,
  incluidas las diez prioritarias. En pruebas independientes se obtuvieron
  12/12 de ciberseguridad, 8/8 referencias sectoriales e industriales y
  GDX frente a GLD y SPY. La jornada reducida dejó el volumen relativo
  sin comparación. Evidencia descriptiva con una sola fuente de mercado,
  sujeta a revisiones, sin prueba prospectiva. Consultas locales y
  opcionales mientras se comprueba la estabilidad del ZIP de producción.
  No se copian las series ni se amplía el denominador de 20. Quedan las
  plazas de París y Corea con calendarios, divisas y comparadores propios.
  Véanse reglas y límites en [el registro](HIPOTESIS_EXPERIMENTOS.md#rotacion-ia-001).

- **Caja y valoración por empresa · #28 y #60.** [Prueba del 28/12 con
  cierre 24/12](PILOTO_IA_20261224.md) tras [#73](https://github.com/Alphagolf17/observatorio-6plus1/pull/73).
  Consulta local con `--empresas --cuentas`. Disponibles 16 de 19 flujos
  anuales aproximados y un acumulado separado. Quedan la conciliación de
  informes extranjeros y cambios de partidas, guía y calendario de emisores,
  beneficio normalizado, revisiones, arrendamientos, coste y vencimientos de
  deuda. No se presupone que una serie de CDS esté disponible. La clasificación
  sigue fuera del núcleo y de las alertas.

- **Liquidez observada · #7, #27, #28.** El 28/12/2026 se ejecutó
  `python informe_diario.py --archivo --consultas` con el cierre del 24/12.
  Ensayo en 30 segundos, dentro del presupuesto de 55 del informe. Se obtuvo
  la curva del 24/12, ambas ventanas publicadas de repos del 28/12 y el
  programa de compras del 14/12 al 14/01. Tres adjudicaciones de letras
  observadas en ese período hasta la consulta, con detalle conciliado, sin
  atribución automática por finalidad. El resumen del BCE se limita a dos
  semanas tras agotar el tiempo con cuatro. Recuperadas W50 y W51. Las doce
  empresas de ciberseguridad tenían precios. Comunicaciones de la SEC 7/8
  y algunos servicios parciales. Prueba local sin señales retrospectivas.
  Falta verificar ambas entregas programadas de #60 y sus suplementos.

- **Plazas locales · #60.** [Prueba de Seúl y París](PILOTO_IA_20261224.md#comprobación-internacional-por-separado).
  El piloto cubre las tres acciones por separado con fondos comparables
  en EUR y KRW. Consultar con `--archivo --consultas --internacional`.
  No se mezclan las sesiones con Nueva York. Por validar las referencias
  y la continuidad diaria, la conciliación fundamental y el calendario
  de Corea de 2027. Se mantienen los mismos límites de publicación.

- **Caja manual ASML/TSM (28/12/2026):** CLI `finanzas_ia_extranjeras.py`
  explícita FY+9M−9M comparable, convierte unidades locales a millones,
  excluye fecha de presentación igual/posterior a referencia, períodos
  incoherentes, bases mezcladas y PPE neta. TSM anual 6-K Taiwan-IFRS
  en vez de 20-F IASB, ASML US GAAP. Contraste de estados SEC primarios,
  FCF proxy LTM ASML 21.162,3 M EUR, TSM 1.480.748,731 M TWD;
  fuentes/fechas y contrato en PILOTO_IA_20261224.md. Cuatro focales,
  entrada CLI real 28/12 20:00 UTC con transcripción local; sin datos
  embebidos, no autentificación automática ni múltiplos/FX, no señal.
  Pendiente automatización y conciliación con valoraciones antes de
  integración; sin cambiar piloto USD, radar o workflow.

- **Consistencia de fechas candidato SPY 2002–2015 (29/12/2026):**
  `python auditar_empalme_spy.py --archive historico_inicial/market_SPY_adjusted.csv --candidate --calendar-model`.
  Modelo independiente XNYS_Rule51_2002_2015_v1, reglas NYSE 51.10
  y cierres generales SEC 11/06/2004, 02/01/2007, 29–30/10/2012
  (fuentes en código); 1/1 sábado no elimina 31/12 viernes (regla
  excepción año contable). No extrapola a otros años ni es calendario
  de plaza certificado: prospecto SPY SEC 2009 acredita traslado de
  NYSE Alternext a NYSE Arca 24/02/2009, antes AMEX.
  Consulta única 28/12 22:59:42 UTC: 3525/3525 fechas exactas 2002–15,
  ninguna faltante/adicional; 252/año salvo 2006/07 251, 2008 253,
  2012 250. Solape 2016 252/252 y sin discrepancias materiales;
  tres nuevos tests, 13 focales incl. regresión. Una fecha faltante
  y otra extra se detectan pese a mismo conteo y bloquean candidato.
  Consistencia con modelo, no continuidad oficial de negociación,
  ajustes, disponibilidad histórica ni licencia. Sin datos persistidos,
  reserva, cron o producción; no modifica el comportamiento por defecto.

- **Cartera, FIFO descriptivo EUR:** contravalores y comisiones documentados,
  lotes parciales por instrumento exacto, coste vendido/restante y realizado.
  Requiere saldo inicial cero acreditado, libro íntegro con orden inequívoco
  y ausencia de eventos no modelados. Conserva coste a céntimos. No fiscalidad,
  valoración de derivados/subyacentes, rentabilidad ni saldo de caja.

- **Calendario empresarial Q4 2026 ASML/TSMC (29/12/2026):**
  `python calendario_resultados_ia.py` consulta manual dos IR oficiales,
  período explícito sin renovación automática. TSMC conferencia
  14/01/2027 14:00 Taipei = 06:00 UTC = 07:00 Madrid; la hora de
  publicación no está acreditada. ASML resultados Q4/año 27/01/2027
  solo fecha (sin hora/zona inferida). Contraste 29/12 04:59 UTC:
  TSMC HTTP 200 y parser real, ASML HTTP 403 (IR oficial visible por
  búsqueda; evidencia manual separada, no acceso directo).
  Opción `--asml-evidence <JSON local>` con campos source (URL IR exacta
  de código), period="Q4 2026", event_type="quarterly_and_full_year_results_date",
  date_announced ISO, captured_utc ISO UTC de consulta oficial, máximo
  48h; no embebe fecha capturada ni autentifica transcripción.
  Sin evidencia o tras caducar: parcial, no bloquea TSMC. Cuatro tests
  focales y CLI real 2/2 (1 directo, 1 manual). Agenda programada,
  no resultados confirmados ni dato live de ASML; no integra agenda
  macro/informe ni modifica cron/producción.

- **FIFO, extractos netos:** entrada alternativa de cargo/abono documental
  firmado sin desglose bruto/comisión; distingue procedencia de cada lote y
  venta, rechaza signos ambiguos e importes no conciliables. Sin imputar
  comisión cero ni cambiar las entradas desglosadas existentes.

- **Observaciones repetidas · #60.** El registro voluntario local del
  radar, probado el 28/12 en un directorio temporal, dio 19 observaciones
  iniciales y 19 repetidas al repetir el cierre del 24/12. Cero cambios y
  19 filas finales. La primera apertura de referencia queda en el 29/12,
  posterior a la captura. Sin escritura de históricos públicos, tareas
  nuevas ni alertas. Ver [uso](README.md#registro-voluntario-por-empresa).

- **Panel opcional sectores/industrias en lectura de archivo (29/12/2026):**
  `python informe_diario.py --archivo --consultas --sectores` (o
  `--sectores industries`). Una familia explícita por llamada, reutiliza
  PR59/69 con una consulta SPY y cuatro ETF; referencia de la fotografía,
  cobertura de 12 ventanas y abstención si fecha, moneda o dato inválidos.
  Contraste CLI real 29/12 13:57 UTC, blobs de archivo 24/12 comprobados
  frente a main; industrias 12/12 ventanas, 20 sesiones XAR +9,14 pp
  y KRE −14,81 pp frente a SPY. Otras consultas aisladas con mocks para
  concentrar la prueba en el nuevo panel; tres tests focales.
  Complemento manual descriptivo, no flujos ni señal, sin activar
  consultas adicionales por defecto, sin --diario, ZIP o semáforo.

- **Cartera, P/L no realizado indicativo EUR:** compara marca nominal válida
  por ISIN con coste restante FIFO documental de unidades idénticas; conserva
  fecha de corte del libro. Desglosa comparables y subtotal, total solo con
  cobertura íntegra. Igual cantidad no certifica vigencia del coste, no
  rentabilidad/fiscalidad ni inferencia de operaciones posteriores.

- **H-REG-SMA-001 (30/12/2026):** ensayo SPY 2017–19, 2016 calentamiento,
  transición bajista SMA50/200, objetivo adverso −5% antes de +5% H20.
  Reutiliza calendario, etiquetas y matriz (dirección explícita).
  734 fechas válidas, una alerta 12/12/2018 (1 TP, 0 FP, 643 TN, 90 FN),
  prevalencia 12,3978%; criterio descriptivo favorable pero n=1 y
  90/91 omitidas, no promueve. Tres nuevos tests, 11 focales con
  regresión; CLI real, reserva intacta. Sin producción ni predicción.

- **Informe, cuentas extranjeras (opcional):** `python informe_diario.py
  --archivo --consultas --cuentas-extranjeras a.json b.json` reutiliza PR79
  con fecha del ZIP como referencia y fuentes SEC visibles. Transcripción
  manual local por emisor, degradación independiente, sin FX/valoraciones
  ni consultas nuevas para ese panel. Sin cambios del workflow diario.

- **Informe, agenda ASML/TSMC (opcional):** `python informe_diario.py --archivo
  --consultas --agenda-resultados [--asml-evidence evidencia.json]` reutiliza
  PR82. Fechas programadas y horas solo donde consten, seguimiento UTC/Madrid,
  fuente y modo de captura; 0/2 o 1/2 no bloquea el informe. Sin cambiar workflow.

- **Informe, cartera EUR privada (solo lectura local):** `python informe_diario.py
  --archivo --cartera-eur <JSON local>` reutiliza cobertura/concentración EUR.
  JSON: `sesion` ISO, `esperados` mapa ISIN/MIC, `posiciones` lista de ISIN,
  MIC, moneda, sesión, tipo, cantidad/precio nominal como texto decimal,
  instante ISO con zona opcional; `efectivo` opcional con importe decimal
  texto, moneda EUR, sesión coincidente y confirmado booleano. Solo stdout;
  no publicar entrada ni salida privada, no pasar a workflow/ZIP/Telegram.
  Cobertura parcial no da total/HHI, sin TWR ni retornos.

- **Informe privado, P/L documental opcional:** en JSON de `--cartera-eur`,
  `costes_fifo` mapa por ISIN con instrumento idéntico, fecha_corte ISO,
  cantidad_restante y coste_restante_eur como texto decimal, procedentes de
  FIFO acreditado. Reutiliza cálculo PR89 y concentración base una sola vez.
  Agregado solo con pares completos; subtotal comparable separado. No
  recalcula lotes, no infiere fiscalidad o vigencia de costes.

- **H-REG-RS-001 (30/12/2026):** pérdida de liderazgo relativo QQQ/SPY
  a 20 intervalos, cruce >=0 a <0, objetivo deterioro SPY H20
  (−5% antes de +5%). Cohorte 2017–19 y calentamiento 2016.
  734 fechas válidas, 37 alertas válidas (2 TP/35 FP), 608 TN, 89 FN;
  precisión 5,4054% < prevalencia 12,3978%, resultado negativo,
  no promover ni optimizar. Dos alertas adicionales sin maduración.
  Dos nuevos tests, nueve focales; CLI real, reserva intacta.
  No flujos, no señal ni producción.

- **Informe privado, escenario explícito opcional:** en JSON de `--cartera-eur`,
  `escenario` lleva `modo: activo` y `shocks` mapa ISIN a fracción de precio
  EUR como texto decimal, o `modo: grupo`, `clasificaciones` por ISIN con
  tipo/grupo/fuente/disponible_desde y `shocks` lista tipo/grupo/shock.
  Reutiliza PR57/64; requiere cobertura y shocks íntegros, cero explícito,
  caja fija, pérdidas/compensaciones firmadas y detalle solo stdout privado.
  Hipótesis elegida, no señal, probabilidad, FX ni exposición indirecta.

- **Informe privado, grupos directos opcionales:** JSON de `--cartera-eur`
  admite `clasificaciones` por ISIN con tipo, grupo, fuente y disponible_desde
  ISO (nota_indirecta opcional cualitativa). Reutiliza agrupación PR51 sobre
  concentración ya validada, sin revalorar. Desconocidos/futuros separados,
  peso sobre invertido y total con caja aparte, sin porcentajes si marcas
  incompletas. No GICS ni look-through; sólo stdout privado.

- **Informe privado, cambio de valoración opcional:** JSON de `--cartera-eur`
  admite `corte_previo` con sesión anterior, mismo mapa esperados ISIN/MIC
  y posiciones con el esquema del corte actual. Reutiliza el control final
  ya calculado y PR70; contribuciones firmadas de unidades iguales, sin
  total si pares incompletos y sin inferir flujos, caja ni rentabilidad.

- **Posicionamiento CFTC BTC opcional en informe de archivo (31/12/2026):**
  `python informe_diario.py --archivo --consultas --cftc`.
  Reutiliza captura/validación de PR35, una consulta TFF Futures Only
  CME Bitcoin estándar 133741; comparación de dos observaciones,
  OI, neto y porcentaje OI, captura UTC y sin fecha/hora de publicación
  inferida. Ausencia o ambigüedad no bloquea el informe.
  Prueba CLI real contra fotografía 29/12 exacta, 31/12 08:04:24 UTC
  (resto de consultas aisladas): 28/12 OI 16.404, neto −4.845
  (−29,5355% OI), 21/12 OI 17.633, neto −5.273 (−29,9042%);
  cambio +428 contratos/+0,3687 pp. Cotejo HTML oficial
  https://www.cftc.gov/dea/futures/financial_lf.htm (posiciones y cambios).
  Dos nuevos tests más regresión validación, no flujos ni señal,
  no activa por defecto ni modifica --diario, ZIP, semáforo o workflow.

- **Agenda de subastas Tesoro opcional en informe de archivo (31/12/2026):**
  `python informe_diario.py --archivo --consultas --subastas-tesoro`
  reutiliza PR62, una agenda (dos consultas oficiales acotadas) a 7 días.
  Fecha ET, estado anunciado/tentativo y PDF o foto semanal; hora UTC
  y Madrid solo para cierre competitivo acreditado. Captura UTC,
  cobertura parcial y ausencia sin bloquear el resto. CLI real
  31/12 11:03:50 UTC contra archivo 29/12 exacto, resto consultas
  aisladas: 2/2 fuentes, 18 eventos; 4/8 semanas anunciadas con cierre
  competitivo 31/12 15:00 UTC / 16:00 Madrid y emisión 05/01 sin hora.
  Tres tests nuevos, siete focales incl. regresión. No confundir emisión
  con importe, flujo neto ni compras Fed; no se confirma ejecución.
  Complemento manual separado de TGA, no --diario, ZIP o workflow.

- **Informe privado, P/L documental por posición:** cuando se aporta
  `costes_fifo`, el panel muestra el desglose de PR89 por ISIN ascendente
  (nominal, coste FIFO y latente firmado en EUR), con estado explícito
  y rayas sin imputación para pares no comparables. Los totales conservan
  abstención parcial y redondeo tras agregar. Solo stdout privado, no fiscalidad.

- **Seguimiento prospectivo opcional en informe de archivo (31/12/2026):**
  `python informe_diario.py --archivo --seguimiento`, solo lectura sin consultas,
  reutiliza auditoría v2 H=5. Periodo, registro UTC y cobertura por color;
  exige última fotografía auditada idéntica a la del archivo (fecha y SHA256).
  Si falta o no concuerda, abstención independiente. CLI sobre blobs de
  main b1d7957: 27/10–30/12, 33 fotografías, 75 resultados v2 (5/10/20);
  H5 29/33 (verde 4/8, amarillo 17/17, rojo 8/8), 29 ventanas distintas,
  1 grupo solapado, cero repeticiones adicionales. Sin resultado no
  equivale a vencido ni falso positivo; grupos no independientes.
  Sin copia anterior no acredita inmutabilidad, no mide eficacia ni
  recalcula retornos. Sin alterar escritor, ZIP, alertas ni --diario.

- **Informe privado, MWR histórico opcional:** `--archivo --rentabilidad-eur JSON`
  independiente de marcas indicativas de cartera. Esquema: inicio y fin_real
  (fecha, total_eur texto decimal, moneda, verificado); flujos_externos
  (fecha, importe_eur texto decimal con signo de cuenta, moneda, conciliado);
  libro_completo y convencion_fechas=inicial_antes_terminal_despues.
  Referencia tipo SPYL+efectivo: ISIN, moneda EUR, fecha_inicio/fecha_fin iguales,
  terminal_eur texto decimal, metodo explícito, terminal_documentado y
  mismos_flujos_y_saldo_inicial certificados. PR46 calcula ambos XIRR ACT/365;
  no re-simula ni autentica el terminal hipotético; sin TWR o riesgo ajustado.
  Abstención si falta identidad, conciliación o comparabilidad. Solo stdout privado.

- **Rotación local opcional en informe de archivo (01/01/2027):**
  `python informe_diario.py --archivo --rotacion`, reutiliza cálculo
  de `analisis_rotacion.py` sin guardar artefactos. Corta en la última
  fotografía completa del informe, exige identidad del mapa de activos,
  universo/base y fechas coherentes; no usa archivos futuros. Las
  parciales no son referencia completa y rompen rachas. CLI real contra
  33 fotografías archivadas exactas a main 8fd83cb (32 completas),
  30/12 vs 29/12, 20/20 comunes: CIBR +23,72 pp (puesto 1),
  FXI +1,89 (mejora 6 puestos), SMH −5,18 (pierde 4), BTC −15,29 (20).
  Comparación real de salida JSON/MD del escritor existente antes/después
  idéntica (salvo fecha de generación). Persistencia de signo en fotos,
  no sesiones, ventanas solapadas, sin flujos ni señal. Abstención si
  falta comparación compatible, panel separado sin red ni --diario.

- **H-REG-REC-001 (01/01/2027) · confirmación de recuperación**:
  protocolo previo, reutiliza detector de corrección, trayectorias
  y auditoría con calentamiento 2016, cohorte 2017–19, reserva 2020+
  intacta. Dos episodios; confirmación >máximo de cinco cierres previos
  dentro de 20 sesiones, una alerta por episodio. Mismo resultado que
  alerta directa: precisión 1/2, prevalencia 68/734, 67/68 omitidas.
  No aporta mejora descriptiva; n=2, no señal validada. CLI
  `experimento_correccion_spy.py --prices <SPY CSV> --detector recovery5`.
  12 tests focales (3 nuevos), detalles en HIPOTESIS_EXPERIMENTOS.

- **Cobertura de fechas del registro prospectivo (01/01/2027):**
  `auditar_registro_senales.py --version 2 --horizonte 5 --sesiones`
  y panel `informe_diario.py --archivo --seguimiento`. Reutiliza
  calendario SPY/NYSE Arca; consulta local, no extrapola años.
  36 blobs cotejados con main 4d5771a, 33 fotos y 75 resultados v2.
  Rango auditado 27/10–30/12/2026: 33/45 sesiones con fecha registrada,
  12 ausentes (incluye cierre temprano 27/11; 24/12 registrado);
  0 fotos fuera de calendario, festivos 26/11 y 25/12 excluidos.
  Distingue fotos fuera de calendario sin borrar ni imputar; cobertura
  no acredita contenido completo, puntualidad, entrega o señal.
  Fechas ausentes visibles en CLI. No cambia escritor/ZIP/workflows.

- **Novedades macro entre fotos (01/01/2027):**
  `python informe_diario.py --archivo --cambios-macro` compara únicamente
  `macro_latest` de las dos fotos completas, fecha de observación y valor,
  sellos UTC ordenados y edad según radar (14 días WALCL/WTREGEN, 7 restantes).
  Identidades/unidades FRED por serie; WTREGEN media semanal en millones USD,
  RRPONTSYD miles de millones USD, tasas en %, diferencia en pp, VIX y dólar
  índice en puntos. Fuentes: https://fred.stlouisfed.org/series/RRPONTSYD ,
  https://fred.stlouisfed.org/series/WTREGEN ,
  https://fred.stlouisfed.org/series/DTWEXBGS ; restantes por identificador.
  CLI real 4 blobs cotejados con main cb6c628: fotos 29→30/12, 5 nuevas
  fechas (RRP −0,125 miles de millones USD, VIX +1,39 puntos, HY +0,04 pp,
  nominal10 +0,03 pp, real10 +0,02 pp), 3 sin novedad (omitidas), 0
  incompatibles. Cambios entre fotos, no cambios diarios ni fecha de
  publicación; misma fecha con otro valor no certifica revisión oficial.
  Ausentes/antiguos/retrocesos/incompatibles se abstienen, sin sumas,
  flujos o señales ni consultas externas en CLI. No toca --diario, ZIP o escritor.

- **Frescura DTWEXBGS H.10 (01/01/2027):** parcial real
  [53166957884](https://github.com/Alphagolf17/observatorio-6plus1/actions/runs/53166957884)
  por antigüedad natural, última observación FRED 24/12 (actualización 28/12).
  H.10 publica normalmente el lote de días hábiles de semana anterior
  lunes 16:15 ET o siguiente hábil. Contratos separados: calendario de
  releases Board mensual oficial noviembre-diciembre 2026 y 2027, días
  de observación Reserva Federal NY (FRB holiday schedules, no bolsa).
  https://www.federalreserve.gov/releases/h10/ ;
  https://www.federalreserve.gov/newsevents/2027-january.htm ;
  https://www.frbservices.org/about/holiday-schedules/ ;
  https://fred.stlouisfed.org/series/DTWEXBGS .
  Manifiesto v2 identifica política, fecha exigida, release nominal
  anterior/siguiente (no publicación observada), parte y gate recomputan.
  Exige también todos los días hábiles del lote y coteja CSV en gate; un hueco interior bloquea. No acepta fecha atrasada o adelantada respecto al lote, fuera de
  calendario acreditado se abstiene. 24/12 válido hasta justo antes
  04/01 21:15 UTC; desde entonces se exige 31/12. Sin modificar
  otros umbrales, semáforo, horarios o workflow. ZIP legado v1 sigue
  legible, publicación diaria nueva exige v2.
  Fixture sintético sesión31/12 y corte01/01 16:30 UTC, colector/manifiesto,
  parte y verificación ZIP integral en memoria: 24/12 completo, 23/12,
  31/12 prematuro, 02/01 futuro y hueco interior 22/12 parciales bloqueados; semáforo intacto.
  Pruebas stage diaria en CI aislada. No equivale a recuperación real;
  requiere próxima ejecución programada para validar producción.

- **Panel macro alineado con H.10 (01/01/2027):** reutiliza
  `calendario_h10.expected` en la fecha UTC de generación de cada
  fotografía, sin aplicar umbral genérico de 7 días a DTWEXBGS.
  Si última fecha nominal no coincide o calendario no acreditado,
  no compara. Foto aislada no demuestra lote completo ni publicación;
  el ZIP v2 verifica ese lote por separado. CLI real del archivo
  30→31/12 sobre main cdd0a14: 5 novedades, 3 iguales/0 incompatibles
  (DTWEXBGS 24/12 sin novedad pese 8 días naturales).
  Prueba frontera 04/01 21:15 UTC y abstención, sin cambio en reglas
  del resto de macro, gate, ZIP, semáforo o workflow.

- **Replay de eventos local (02/01/2027):**
  `python informe_diario.py --archivo --evento ejemplo_aranceles_20250409.json`
  reutiliza `estudio_eventos.medir`, un JSON por invocación.
  Coteja foto/registro y excluye evento o marca posterior al primer sello
  radar/multiactivo/registro; si falta sello o marcas incompatibles, abstiene
  sin afectar el informe. Muestra clase, reloj UTC declarado, referencia,
  marcas comparables, fuentes declaradas (sin parámetros), reacción y
  tramos disponibles. Caso archivado exacto: anuncio 09/04/2025,
  reacción SP500 +9,515%, previo −12,135%, control −3,461%, acumulado
  +5,725%. Documento oficial GovInfo DCPD-202500452 confirma fecha y clase,
  no acredita hora exacta; marcas y hora del JSON local no autenticadas.
  No es disponibilidad PIT, ejecución, causalidad ni señal; sin
  consultar red, escribir artefactos, o activar diario. Tres focales
  (dos nuevas), CLI real con foto31/12/2026 y cuatro blobs cotejados.

- **Informe privado, ficha de tesis opcional:** `--archivo --tesis JSON
  --tesis-as-of ISO-con-zona` reutiliza `ficha_tesis.validar` con su esquema
  ficha/pruebas/revision. Corte explícito no futuro separado del archivo,
  ID/huella, carril y condiciones, evidencia conocida, calidad de precio,
  concentración, revisión y estado; abstención si inválida. Sin confirmar
  publicación ni veracidad, puntuación, señal u orden; solo stdout local.

- **Panel de analistas local (02/01/2027):** `python informe_diario.py
  --archivo --analistas <NDJSON> --analistas-as-of <ISO con zona>`,
  reutiliza `registro_analistas.informe` (ventana fija 3 días).
  Corte explícito no futuro separado del archivo, cobertura por analista,
  captura/publicación declarada, enlaces y evidencia. Títulos sin tesis;
  si no se acredita hora de publicación no cuenta como novedad ni tesis.
  CLI real foto31/12/2026, corte 02/01/2027 05:04:29 UTC: metadato
  público del vídeo de Cava https://www.youtube.com/watch?v=L_q7QbxBYhg
  (resultado YouTube indica día 27/11, hora exacta no acreditada;
  recogida de metadatos de búsqueda, no transcripción). 0 publicaciones
  fechadas, 1 captura sin fecha verificada, no ausencia real de publicaciones.
  Replay solo en memoria; no guardar registro privado ni atribuir tesis.
  Tres pruebas focales (dos nuevas); no red en CLI, ZIP, semáforo o workflow.

- **Volatilidad por plazos local en archivo (02/01/2027):**
  `python informe_diario.py --archivo --volatilidad-plazos <VIX CSV> <VIX3M CSV>`
  reutiliza la entrada de `volatilidad_plazos.py`; misma sesión exacta
  de la foto, dos ficheros distintos, identidad declarada (cabecera común
  no autentica índices). Cierres faltantes, duplicados o incompatibles
  se abstienen independientemente. Diferencia VIX3M−VIX y pendiente
  en puntos de volatilidad implícita anualizada; no curva de futuros,
  señal ni sustituto de VIXCLS FRED. Prueba real con CSV Cboe locales
  previamente cotejados hasta 11/12: replay foto11/12 correcto,
  foto31/12 sin cierre compatible se abstiene. Seis pruebas focales
  incl. regresiones; no descargar, archivar ni redistribuir tablas
  o valores, no modificar radar/ZIP/workflows.

- **H-REL-EXT-001 · extremos de relativo 5 sesiones (02/01/2027):**
  `python informe_diario.py --archivo --anomalias` muestra actual,
  mínimo/máximo de últimas 20 fotos completas precedentes, 18 activos
  USD fijos excluidos SPY y BTC. Reutiliza lectura de rotación y
  controles de foto/precios; fecha y sello UTC anteriores, base
  ajustada y mismas referencias. Sin 20 elegibles, abstención.
  Replay real31/12: 32 elegibles/1 parcial excluida; 20 previas
  17/11–30/12, 0/18 extremos estrictos, 18 dentro de rango. No
  valida señal ni anticipación de noticias. Regla registrada antes
  del cálculo, sin consultar noticias ni tocar reserva, semáforo,
  ZIP, flujo diario. Ver HIPOTESIS_EXPERIMENTOS.

- **Petróleo spot EIA manual (02/01/2027):** `python energia_eia.py`,
  dos peticiones HTTPS acotadas a series diarias RWTC (WTI Cushing)
  y RBRTE (Brent Europe): https://www.eia.gov/dnav/pet/hist/RWTCD.htm
  y https://www.eia.gov/dnav/pet/hist/RBRTED.htm .
  Identidad, unidad USD/barril y cabecera diaria cotejadas, semanas
  y fechas exactas, duplicados/ausencias/futuras inválidas; dos
  observaciones reales por serie, separación en días y captura UTC.
  Contraste CLI real 02/01 14:07 UTC: 2/2, ambas últimas fecha29/12,
  WTI previa28/12, Brent previa24/12; release página30/12 sin hora
  ni disponibilidad por dato. Diferencia Brent−WTI solo última fecha
  igual, sin afirmar simultaneidad. No futuros, intradía, ETF XLE,
  flujos, causalidad ni señal. Tres tests focales. Consulta efímera:
  https://www.eia.gov/about/copyrights_reuse.php exceptúa material de
  terceros; no copiar tablas/valores ni activar ZIP/workflow.

- **H-REG-VOL-001 (02/01/2027):** detector exploratorio manual
  `experimento_correccion_spy.py --prices ... --detector volume20`.
  Evalúa caída diaria −1% y filtro volumen 1,5× mediana 20 previas,
  cohorte común SPY 2017–19 (calentamiento 2016), H20 deterioro.
  734 ventanas maduras, base 9TP/42FP, filtro 6TP/26FP; reduce FP
  38,10% pero retiene solo 66,67% TP frente a criterio previo 75%:
  resultado negativo, no promover. Volumen no flujo, muestra
  solapada, proxy ajustado, no PIT. 15 tests focales, reserva intacta.
  HIPOTESIS_EXPERIMENTOS conserva protocolo, blob y matrices.
