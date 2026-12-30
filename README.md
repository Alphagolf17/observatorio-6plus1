# Observatorio 6+1
Sistema de diagnóstico e investigación financiera. No ejecuta operaciones ni accede a cuentas de inversión.

- [Hoja de ruta y estado comprobado](ROADMAP.md)
- [Hipótesis, experimentos y resultados](HIPOTESIS_EXPERIMENTOS.md)
- [Referencias de comparación reproducibles](REFERENCIAS_COMPARACION.md)

El [workflow diario](.github/workflows/observatorio.yml) recopila cinco series de mercado y ocho macro, y calcula el radar y la rotación por separado. Su horario está declarado en el propio workflow. El [workflow de históricos ajustados](.github/workflows/historico_inicial.yml) mantiene un núcleo de cinco instrumentos; eso no equivale a disponer de históricos ajustados del universo completo. El repositorio conserva históricos y señales a través del proceso validado; los artefactos descargables tienen una retención limitada.

Abrir **Actions → Observatorio 6+1** para verificar conclusión, rama y artefacto. Para consumir el ZIP no basta con que el colector marque complete: verificar inventario, fecha del radar, cobertura y diagnóstico tal como define la hoja de ruta. No usar parciales como resultados nuevos. Los precios del radar son referencias de cierre y no necesariamente en EUR; las observaciones macro pueden tener retraso y revisiones. Reservar el laboratorio para pruebas reproducibles fuera de producción. No guardar claves, datos personales o series sin derecho de redistribución en el repositorio ni en artefactos innecesarios.

## Entrega diaria con Telebro

[Observatorio 6+1](https://github.com/Alphagolf17/observatorio-6plus1/actions/workflows/observatorio.yml) busca el cierre de Nueva York de la víspera de martes a sábado a las 08:07 UTC. A las 10:37 UTC reintenta la captura si quedó incompleta. Si ya hay señal y fotografía archivadas, se omite la captura. El horario indica el disparo solicitado. GitHub puede retrasarlo u omitirlo.

[Entrega diaria por Telebro](https://github.com/Alphagolf17/observatorio-6plus1/actions/workflows/entrega_diaria.yml) espera a que termine correctamente una ejecución programada o manual de producción. Comprueba el origen del ZIP, su identidad, su huella y su inventario. Si la publicación ya se había archivado, recupera el ZIP oficial de esa sesión. No ejecuta archivos descargados. Un fallo de Telegram no invalida el cierre.

- **Completo**. La leyenda y `output/parte_diario.md` muestran señales, variaciones y cobertura. El ZIP oficial requiere las 13 series, las 20 referencias, los seis indicadores y la validación integral original. La síntesis local en `output/informe_diario.md` es opcional. Las consultas externas de contexto y los estudios históricos quedan disponibles bajo demanda.
- **Parcial**. Un `parcial-AAAA-MM-DD.zip` lleva solo `parte_diario.md` con los datos disponibles y sus huecos. Una ausencia de BTC o CIBR no invalida las seis señales. Si falta un dato crítico se bloquea el color. No se actualizan históricos ni se acepta el parcial como ZIP oficial. Si se completa la sesión se envía una única actualización.
- **Sin cierre verificable**. Una captura sin precios de la sesión, con fechas contradictorias o con errores de integridad no se entrega. Las sesiones no se antedatan. Tras un festivo del mercado estadounidense no se repite el informe anterior.

### Configuración y recuperación

Configurar `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID` en los secretos de Actions o del entorno `observatorio-telegram`. El envío diario usa solo el chat privado configurado. Evitar la clave temporal de vinculación tras la prueba. Para recuperar un cierre aún vigente utilizar **Run workflow** en **Observatorio 6+1** sobre `main`. El flujo de prueba independiente no cuenta para las entregas y no debe usarse como reintento.

El fichero `entregas.json` de la rama `estado-telebro` reserva cada envío antes de contactar con Telegram. Guarda el cierre, tipo, hora UTC, ejecución, estado y una referencia opaca del acuse. No registra el ID del chat ni el del mensaje en claro. No fusionar ni borrar esa rama. Una escritura concurrente incompatible detiene el segundo envío.

- Un rechazo explícito deja el estado `rechazado`, apto para reintento.
- Una petición sin respuesta fiable o una interrupción puede dejar `reservado`. Comprobar el chat y la ejecución antes de intervenir. Solo si se ha descartado la entrega se puede cambiar ese estado a `rechazado` y repetir desde Actions. Si llegó, no volver a enviar. Verificar la evidencia antes de registrar manualmente `confirmado` con la hora UTC real.
- Tras `confirmado`, un fallo del control externo solo requiere repetir el aviso al control. Los diez últimos cierres elegibles se cuentan por calendario, incluidos los silencios, en el resumen de entrega. Una entrega a tiempo es una aceptación de Telegram anterior a la apertura siguiente de las 09:30 de Nueva York. Se muestran por separado los informes completos. El objetivo es 9 de 10 a tiempo y aviso ante los fallos. El acuse no demuestra lectura.

### Aviso externo

En [Healthchecks.io](https://healthchecks.io/docs/configuring_checks/) configurar un control de tipo Cron con `7 8 * * 2-6`, zona UTC, margen de cuatro horas y notificación por correo. Guardar la URL individual de ping HTTPS con UUID en el secreto `HEALTHCHECKS_URL`. Sin este secreto la entrega sigue activa pero el correo de vigilancia no está conectado. Confirmar el primer ping y comprobar la notificación de prueba en Healthchecks. No publicar la URL ni usar una clave de administración.

El ping de entrega se emite después de guardar la confirmación de Telegram. Un festivo programado se identifica aparte como `festivo-sin-sesion` para evitar falsas alarmas y no suma una entrega. El control externo debe detectar ausencias incluso si Actions no llega a arrancar. La alerta prevista es a las 12:07 UTC.

### Análisis bajo demanda

Para leer el último cierre archivado sin red, ejecutar `python informe_diario.py --archivo`. Añadir `--consultas` para incluir el contexto oficial y las consultas complementarias del momento de lectura. No usar ese contexto posterior como evidencia de una señal antigua.

Para contrastar el radar por empresa con las cuentas públicas disponibles
antes de la sesión, ejecutar `python informe_diario.py --archivo --consultas --empresas --cuentas`.
Es una consulta local opcional. Para descargar solo el detalle contable y sus referencias
en JSON, usar `python finanzas_ia.py --group ampliado --json`. Véanse el
[primer corte](PILOTO_IA_20261224.md) y el
[método](HIPOTESIS_EXPERIMENTOS.md#cuentas-ia-001). No se vuelcan resultados al registro de alertas.

El [panel de ciberseguridad y recuperación](CIBERSEGURIDAD.md) compara CIBR con QQQ y oro con bitcoin. La consulta opcional añade bancos, volatilidad de bonos, financiación, comunicaciones a la SEC, partes de servicio, revisiones de beneficios y doce empresas. Distingue la fecha del cierre de la hora de consulta y mantiene las seis señales originales.

Ante un fallo, el resumen de Actions indica la incidencia y el ZIP oficial se mantiene sin actualizar. Si la consulta anual a Yahoo llega atrasada, se vuelve a pedir la serie diaria ajustada con fechas explícitas (365 y 180 días de margen). Cada respuesta se verifica por separado, sin empalmar precios. Se mantienen los límites de dos reintentos por referencia y seis en total. Si falta un día del registro, recuperar sus precios no crea una alerta retroactiva.

Para recuperar el último cierre pendiente, ejecutar **Run workflow** en `main`. Si se integra una reparación de `collector.py`, `calendario_radar.py` o `radar_multiactivo.py`, también se puede solicitar esa ejecución al empezar el título del commit de integración por `[recuperar-radar AAAA-MM-DD]`. La fecha debe ser el último cierre de Nueva York, con el día UTC de Bitcoin ya terminado y sin fotografía ni señal de esa fecha o posterior. Se aplica el mismo proceso de validación y publicación. La recuperación no cuenta como confirmación programada. Los commits ordinarios y la escritura de históricos no solicitan recuperaciones.

## Desarrollo y configuración
Instalar las dependencias del repositorio y ejecutar `python -m unittest discover -v` para probar cambios de código. Configurar `ALPHAVANTAGE_API_KEY` y `FRED_API_KEY` como secretos de Actions cuando corresponda; nunca usar valores reales en pruebas locales publicables. Las ramas de investigación no deben escribir históricos en `main`.

## Preapertura y riesgo extraordinario

El semáforo pertenece a la fecha del cierre. Un ataque, un bloqueo o una decisión
de emergencia posterior puede ser relevante incluso con cero señales adversas.

- Ejecutar `python preapertura.py` para consultar el pulso del mercado por separado,
  incluso un lunes. También aparece con `python informe_diario.py --archivo --consultas`
  en una lectura local con consultas. Sin `--consultas` la lectura sigue siendo local.
- El panel compara cierres de barras de cinco minutos separadas por una hora.
  Exige 13 barras completas consecutivas y descarta la ventana si la última
  empezó hace más de 30 minutos. Las horas son de Madrid. Un hueco, un proveedor
  inaccesible o una pausa pueden impedir la comparación. La ausencia de datos
  deja la referencia sin verificar y nunca cuenta como calma.
- Yahoo Finance puede retrasar o limitar las consultas. Los símbolos de futuros
  son continuos y pueden cambiar de vencimiento. El panel se usa para orientación.
  Verificar el contrato concreto contra su liquidación anterior y contrastar
  con otra fuente antes de interpretar una apertura. VIX al contado y futuros
  de volatilidad son referencias diferentes.
- La vigilancia privada de noticias y avisos funciona aparte de GitHub. Este
  repositorio no incluye destinatarios, carteras, titulares ni credenciales.
  El ZIP tampoco acredita que se haya comprobado la actualidad geopolítica.
  En una revisión externa exigir dos fuentes independientes, fechar el hecho,
  separar confirmación y reacción y agrupar por acontecimiento. Repetir solo
  ante cambios materiales o una rectificación. Con los mercados cerrados,
  indicar reacción pendiente. Preservar el semáforo y los históricos originales.

## Opciones del S&P 500

El apartado aparece en `informe_diario.md` con `--consultas`. Para verlo aparte,
ejecutar `python opciones.py` o indicar la sesión con `--cierre AAAA-MM-DD`.
Las fechas de OPEX y fin de trimestre se cuentan desde el cierre indicado, con
el calendario estadounidense de `calendario_radar.py`. Se aproxima el vencimiento
mensual con el tercer viernes ajustado por festivos. Confirmar el contrato y su
hora de liquidación en [Cboe](https://optionsfacts.cboe.com/).

- Se consulta a Cboe para SPX, VIX, VIX3M, SKEW y put/call por volumen del
  conjunto SPX + SPXW + SPXO y del total de productos de la página. El cálculo
  contrasta el volumen de puts y calls con el ratio redondeado del mismo día.
  La estructura VIX/VIX3M compara horizontes de 30 y 93 días. SKEW recoge
  información sobre la asimetría implícita. Las variaciones exigen la sesión previa.
- Las fuentes ausentes o discordantes quedan sin verificar. La hora de consulta
  es distinta del cierre. Una consulta histórica puede incluir revisiones posteriores.
  Ni la curva, ni una subida del índice con caída del VIX, ni el volumen permiten
  identificar por sí solos el signo de las posiciones de los intermediarios.
  El panel queda fuera del semáforo, del histórico y de las alertas.

### Estimaciones opcionales de uso local

El informe automático deja los niveles del collar y las sensibilidades sin verificar
hasta disponer de fuentes adecuadas. Para investigar datos autorizados ejecutar
`python opciones.py --cierre AAAA-MM-DD --suplemento /ruta/privada/datos.json`.
Mantener el fichero fuera de Git y de los artefactos. Las claves opcionales
`collar` y `dealers` contienen objetos independientes. Cada uno requiere
`as_of` igual al cierre, `published_at` en ISO 8601 con zona horaria entre cierre
y consulta, `source` HTTPS y `underlying` igual a SPX. El contenido es declarado
por quien aporta el fichero. Verificarlo por separado antes de interpretarlo.

- Para `collar` se exige `fund` JHEQX, una publicación de JPMorgan o la SEC,
  `expiry` posterior al cierre y los strikes ordenados de menor a mayor
  `short_put`, `long_put`, `short_call`. El [calendario de la estrategia](https://am.jpmorgan.com/us/en/asset-management/adv/funds/hedged-equity-fund-series/)
  por sí solo no confirma la renovación ni sus precios.
- Para `dealers` aportar `basis` igual a `signed_dealer_estimate`, `spot` en
  puntos del índice y `contracts` con las series de la muestra. Cada fila lleva
  `root` SPX o SPXW, `expiry` en AAAA-MM-DD posterior a mañana respecto al
  cierre, `type` C o P, `strike` y `net_contracts` con signo, positivo para
  largos. Nunca sustituirlo por el interés abierto. Para una opción larga
  indicar `gamma_per_point`, `delta_change_1d` al avanzar un día natural y
  `delta_change_1vol_pt` al sumar un punto porcentual de volatilidad, manteniendo
  lo demás fijo. Para GEX se aproxima el cambio de delta multiplicando gamma
  por el 1 % del índice. Para Charm y Vanna se usan los dos cambios de delta
  aportados. Cada cambio se multiplica por contratos netos, 100 y spot y se
  suma en millones de USD. El resultado solo describe la muestra.

## Liquidez de EE. UU.

El informe con consultas incluye [la curva nominal del Tesoro](https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics),
los [repos a un día](https://www.newyorkfed.org/markets/desk-operations/repo),
el [plan de reinversiones y compras para reservas](https://www.newyorkfed.org/markets/domestic-market-operations/monetary-policy-implementation/treasury-securities/treasury-securities-operational-details)
y [adjudicaciones de letras](https://markets.newyorkfed.org/static/docs/markets-api.html).
También se pueden consultar con `python liquidez_eeuu.py --json`.
SOFR y EFFR se leen una sola vez en el apartado de financiación.
Cada dato conserva su propia fecha y su hora de consulta. La curva compara
vencimientos de la misma observación. En enero y otros cambios de mes se
admite una referencia anterior explícita de hasta cinco días.

Las operaciones se limitan a las diez últimas respuestas de repo y veinte
del Tesoro en la API. Se filtran dirección, instrumento, hora de actualización
y adjudicación. El detalle se concilia con el total. La suma observada se
limita al período del plan, sin afirmar integridad, desglose por finalidad,
liquidación efectiva ni equivalencia con QE. Una falta de resultados queda
sin verificar. Se hacen cuatro peticiones públicas en paralelo y una quinta
los primeros cinco días del mes, con límite total de 22 segundos en el
informe. El BCE utiliza dos semanas para la comparación y mantiene la
consulta completa para el uso independiente.

## Samsung Electronics, SK hynix y Schneider Electric

Consultar `python radar_internacional.py` para la última sesión local admitida,
o añadir `--internacional` a `python informe_diario.py --archivo --consultas`
para usar la fecha archivada como límite. El informe indica la fecha local
que utilizó y mantiene estas tres empresas fuera del ranking de EE. UU.
`python radar_internacional.py --hasta 2026-12-24 --json` muestra los
extremos de cada ventana, fechas ausentes, errores y hora de consulta.

- En Seúl se usan el [TIGER S&P 500](https://investments.miraeasset.com/tigeretf/ko/product/search/detail/index.do?ksdFund=KR7360750004)
  y el [KODEX Semiconductor](https://m.samsungfund.com/etf/product/view.do?id=2ETF07)
  en KRW. La exposición de Samsung va más allá de los semiconductores.
- En París se usan [Amundi S&P 500](https://live.euronext.com/en/product/etfs/LU1681048804-XPAR/market-information)
  y [Amundi STOXX Europe 600 Industrials](https://live.euronext.com/en/product/etfs/LU1834987890-XPAR/market-information)
  en EUR. Los fondos son comparadores aproximados, sujetos a costes,
  tipo de cambio y negociación local. No replican el cierre simultáneo de SPY.
- Calendarios de [Euronext](https://www.euronext.com/en/trading/trading-hours-holidays)
  y [KRX](https://www.tradinghours.com/markets/krx) para 2026 y 2027, con
  [2027 provisional en Corea](https://koreamarketsbrief.com/krx-holidays-2027/).
  Comprobar cambios extraordinarios. Se espera hasta las 17:30 de Seúl y
  las 18:30 de París como margen conservador. Se excluyen del volumen las
  medias sesiones parisinas, los primeros días de enero y, por precaución
  ante cambios de horario por exámenes, los jueves de noviembre en Corea.
- Siete consultas locales a Yahoo Finance sin persistir series. Para cada
  acción se exigen 121 cierres ajustados consecutivos. Si falta el último,
  se indica la fecha previa disponible y se omiten rendimientos. Para cada
  ETF se comparan solo parejas de extremos observados, indicando los huecos
  interiores. Sin interpolaciones, conversiones ni señales operativas.

## Registro voluntario por empresa

Para conservar lecturas locales en SQLite, ejecutar
`python radar_empresas.py --group ampliado --registro-local ~/observatorio-privado`.
El directorio debe quedar fuera del proyecto. Sin esa opción el radar
no escribe. No se registra una consulta con fecha elegida ni se reconstruye
una alerta pasada. La clave es empresa y sesión, común entre listas del
piloto. Una segunda lectura puede cubrir una ausencia. Los datos revisados
se señalan sin sobrescribir la primera observación. Si falta un precio se
conserva el último estado verificado, con su fecha.

La tabla `observation` en `observatorio_empresas_v1.sqlite3` guarda la hora
real, la primera apertura regular posterior, el estado, la observación
previa y los campos técnicos para auditoría. `changed = 1` identifica un
cambio de estado respecto a la lectura válida anterior. No se envían
avisos ni se modifica el histórico del semáforo.

## Comprobación histórica de la rotación por empresa

Ejecutar `python ensayo_rotacion_ia.py` para el ensayo de 19 empresas de
2026 o añadir `--json` para inspeccionar las exclusiones y la sensibilidad
a los costes. La descarga es manual. Consultar el [diseño y los resultados](HIPOTESIS_EXPERIMENTOS.md#rotacion-ia-lab-001--diseño-de-comprobación)
antes de interpretar la muestra. Sin casos admisibles, el rendimiento
queda sin estimar. El ensayo no emite alertas ni afecta al ZIP diario.

## Empates de precio en el radar por empresa

La versión `ROTACION-IA-001.1` compara máximos, mínimos y cierres con
un factor común dentro de cada tramo de la ventana cerrada. Toma el
cociente entre cierre ajustado y nominal de la última sesión del tramo.
Al retroceder, abre otro tramo ante dividendos, desdoblamientos o una
diferencia relativa del factor superior a cuatro veces el épsilon de
precisión simple. La comparación siempre se hace contra la misma ancla.
Esta tolerancia numérica se aplica al factor, nunca al precio. Evita que
dos precios nominales idénticos generen por redondeo una ruptura o un
barrido de soporte. No subsana eventos corporativos omitidos por la fuente.

Las rentabilidades, los puestos y el ensayo histórico de [#84](https://github.com/Alphagolf17/observatorio-6plus1/pull/84)
siguen usando los ajustes originales. El JSON identifica la versión.
El registro local respeta la primera captura y separa una actualización
del método de una revisión de datos o un cambio de estado de mercado.
