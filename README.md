# Observatorio 6+1
Sistema de diagnóstico e investigación financiera. No ejecuta operaciones ni accede a cuentas de inversión.

- [Hoja de ruta y estado comprobado](ROADMAP.md)
- [Hipótesis, experimentos y resultados](HIPOTESIS_EXPERIMENTOS.md)
- [Referencias de comparación reproducibles](REFERENCIAS_COMPARACION.md)

El [workflow diario](.github/workflows/observatorio.yml) recopila cinco series de mercado y ocho macro, y calcula el radar y la rotación por separado. Su horario está declarado en el propio workflow. El [workflow de históricos ajustados](.github/workflows/historico_inicial.yml) mantiene un núcleo de cinco instrumentos; eso no equivale a disponer de históricos ajustados del universo completo. El repositorio conserva históricos y señales a través del proceso validado; los artefactos descargables tienen una retención limitada.

Abrir **Actions → Observatorio 6+1** para verificar conclusión, rama y artefacto. Para consumir el ZIP no basta con que el colector marque complete: verificar inventario, fecha del radar, cobertura y diagnóstico tal como define la hoja de ruta. No usar parciales como resultados nuevos. Los precios del radar son referencias de cierre y no necesariamente en EUR; las observaciones macro pueden tener retraso y revisiones. Reservar el laboratorio para pruebas reproducibles fuera de producción. No guardar claves, datos personales o series sin derecho de redistribución en el repositorio ni en artefactos innecesarios.

## Informe diario

Abrir el resumen de la última ejecución correcta de [Observatorio 6+1](https://github.com/Alphagolf17/observatorio-6plus1/actions/workflows/observatorio.yml) en `main` o buscar `output/informe_diario.md` dentro del ZIP. La síntesis compara alertas con la foto anterior, muestra fuerza relativa a 5, 20 y 60 sesiones, fechas macro y cobertura de evaluaciones. El apartado oficial añade los cambios del saldo del Tesoro y de los balances del Eurosistema, Japón y China por separado. La agenda usa la hora de Madrid. Cada fuente puede quedar sin verificar sin bloquear el resto.

Para leer el último cierre archivado sin red, ejecutar `python informe_diario.py --archivo`. Añadir `--consultas` para incluir el contexto oficial y las consultas complementarias del momento de lectura. No usar ese contexto posterior como evidencia de una señal antigua.

El [panel de ciberseguridad y recuperación](CIBERSEGURIDAD.md) compara CIBR con QQQ y oro con bitcoin. El informe diario añade bancos, volatilidad de bonos, financiación, comunicaciones a la SEC, partes de servicio, revisiones de beneficios y doce empresas. Distingue la fecha del cierre de la hora de consulta y mantiene las seis señales originales.

Ante un fallo, el resumen de Actions indica la incidencia y el ZIP oficial se mantiene sin actualizar. Si la consulta anual a Yahoo llega atrasada, se vuelve a pedir la serie diaria ajustada con fechas explícitas (365 y 180 días de margen). Cada respuesta se verifica por separado, sin empalmar precios. Se mantienen los límites de dos reintentos por referencia y seis en total. Si falta un día del registro, recuperar sus precios no crea una alerta retroactiva.

Para recuperar el último cierre pendiente, ejecutar **Run workflow** en `main`. Si se integra una reparación de `collector.py`, `calendario_radar.py` o `radar_multiactivo.py`, también se puede solicitar esa ejecución al empezar el título del commit de integración por `[recuperar-radar AAAA-MM-DD]`. La fecha debe ser el último cierre de Nueva York, con el día UTC de Bitcoin ya terminado y sin fotografía ni señal de esa fecha o posterior. Se aplica el mismo proceso de validación y publicación. La recuperación no cuenta como confirmación programada. Los commits ordinarios y la escritura de históricos no solicitan recuperaciones.

## Desarrollo y configuración
Instalar las dependencias del repositorio y ejecutar `python -m unittest discover -v` para probar cambios de código. Configurar `ALPHAVANTAGE_API_KEY` y `FRED_API_KEY` como secretos de Actions cuando corresponda; nunca usar valores reales en pruebas locales publicables. Las ramas de investigación no deben escribir históricos en `main`.

## Preapertura y riesgo extraordinario

El semáforo pertenece a la fecha del cierre. Un ataque, un bloqueo o una decisión
de emergencia posterior puede ser relevante incluso con cero señales adversas.

- Ejecutar `python preapertura.py` para consultar el pulso del mercado por separado,
  incluso un lunes. También aparece con `python informe_diario.py --archivo --consultas`
  y en la síntesis diaria con consultas. Sin `--consultas` la lectura sigue siendo local.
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
