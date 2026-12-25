# Referencias de comparación y protocolo reproducible
Parte de [ROADMAP](ROADMAP.md). Una referencia es un cálculo especificado, no una recomendación. Congelar parámetros antes de evaluar cada experimento y no elegir retrospectivamente la referencia más débil.

| ID | Referencia | Contrato |
|---|---|---|
| B-SPY-USD/v1 | Comprar y mantener SPY, USD | Cierre ajustado por dividendos y splits para rentabilidad total, apertura en la misma base cuando se simula ejecución. Arranque desde la primera apertura elegible tras el corte común; cash inicial, mismo horizonte, comisiones/diferencial. No compara directamente con una cartera EUR. El índice S&P 500 de precio no es un ETF total-return ejecutable. |
| B-SPYL-EUR/v1 | Comprar y mantener SPYL, Xetra en EUR | IE000XZSV718, XETR EUR desde 01/11/2023 según [State Street](https://www.ssga.com/ie/en_gb/intermediary/etfs/state-street-spdr-sp-500-ucits-etf-acc-spyl-gy). Usar precio de mercado etiquetado, no NAV o SPY convertido como si fuera él. En fecha anterior, no calcular salvo proxy explícito, separado y con base comparable. |
| B-CASHFLOW/v1 | SPYL EUR + efectivo y flujos iguales | [Modelo probado en rama](https://github.com/Alphagolf17/observatorio-6plus1/commit/5089e5aeb5aa4a2c98ce20a51e3ef1e69dfb201a). Inicio en una foto: igual patrimonio e inversión inicial, asignación sintética a SPYL y caja; declarar si incluye coste de inicio. Desde apertura de cuenta: empezar en cero y aplicar el primer aporte como los demás. Aplicar transferencias externas verificadas, no compraventas, dividendos, bonos ni interés; si falta hora, simular ejecución al cierre elegible siguiente, sin usar el cierre del mismo día como compra conocida. Fijar antes la fracción de aportes invertida (ejemplo 50%; 100% es sensibilidad, no mismo riesgo). Cubrir retiros con caja y vender solo lo necesario, sin saldo negativo. |
| B-APORT/v0, B-MA/v0, B-MOM/v0 | DCA, media móvil y momentum | Diseños pendientes de preinscripción: igual flujo/calendario y coste; periodicidad y tamaño explícitos; umbral/medias y universo fijos; orden como pronto siguiente precio accesible. Alternativa DCA: presupuestos por fechas reales o calendario sintético fijo, nunca mezclar. |
| B-RIESGO/v0 | Referencias con exposición y volatilidad comparables | Pendiente. Definir presupuesto de riesgo y ventana de estimación al entrenar, congelar regla y estimar con datos previos; no igualar a posteriori la volatilidad observada en el test. Informar beta/exposición, peso en caja, rotación y limitaciones junto a la rentabilidad. |

## Entradas verificables
Serie de sesiones/horas de cada plaza y zona, ISIN, moneda, proveedor, tipo de precio, base de ajuste y calendario contemplando festivos y cierres tempranos; precios finitos y no duplicados; captura y disponibilidad; huella del archivo, versión del código, configuración y tramo. No usar huecos en sesiones abiertas como valores repetidos. En comparativas privadas, no subir operaciones o datos personales. Marcar un activo por su instrumento: nunca sustituir un warrant por el índice. En inventario real cobrar los dividendos observados por separado y no contarlos también en precios ajustados; normalizar splits con la base de las cantidades.

## Ejecución, costes y flujos
Para señales emitidas al cierre t, simular primera apertura realmente accesible posterior en esa plaza, y comprobar retrasos/precios no disponibles, comisiones, medio diferencial, deslizamiento, impuestos, dividendos, FX y efectivo según evidencia. Para la reconstrucción retrospectiva con aportaciones sin hora, diferenciar fecha real de entrada de dinero y fecha posterior de compra simulada. La caja no remunera en el escenario base si no se disponga de tasa histórica reproducible; documentar sensibilidad. No doble contar costes incorporados en precio, ni etiquetar neto de impuestos sin modelo verificable. Mostrar resultados brutos, netos de costes y, cuando proceda, netos de impuestos por separado.

## Cálculos y controles
- Rendimiento del patrimonio, acumulado y anualizado (si horizonte y datos lo permiten), TWR con subperíodos y flujos según su momento; en marcas solo de cierre, declarar la convención y probar sensibilidad. Si no existen marcas contemporáneas, no afirmar TWR diaria completa.
- Rentabilidad ponderada por dinero: XIRR con flujos externos reales y valor terminal, días/365, comprobar raíz y casos inexistentes/múltiples. No confundirla con beneficio monetario, FIFO o TWR.
- Volatilidad sobre retornos comparables, caída desde máximo y duración/recuperación, Sharpe/Sortino con tasa/objetivo documentados y Calmar solo si aplicable al período. Distribución, pérdidas extremas, tasa de aciertos, relación ganancia media/pérdida media, exposición, rotación, frecuencia y oportunidad de la caja. Sin fechas de precio suficientes, reportar tramo/cobertura en lugar de extrapolar un drawdown de toda la cartera.
- Incluir n, períodos coincidentes, episodios independientes, cambios de régimen, costes y retrasos. Las entradas de control son datos sintéticos, replay congelado y cotejo de una muestra de mercado contrastada. Reproducir métricas en entorno separado antes de publicar señales.

**Cobertura antes de comparar.** `cobertura_cartera_eur.cobertura` toma una lista local de ISIN/plaza esperados y metadatos de marcas ya comprobadas, sin cantidades ni precios de cartera. Señala faltas, otra fecha, otra plaza/divisa y tipo no observado; conserva la diferencia entre último cruce y cierre. Verifica por separado si la referencia SPYL/Xetra/EUR tiene la misma sesión. Una fecha común no prueba simultaneidad, flujos, efectivo ni TWR. No sustituir instrumentos, convertir divisas ni rellenar huecos con este control.

### Riesgo descriptivo del comparador SPY 365d
Se aplican los mismos cálculos a la regla y a comprar y mantener, sobre retornos
simples entre marcas de cierre del valor de cartera, netos de los costes simulados.
No se cuenta el capital inicial como un cierre adicional. Volatilidad: desviación
muestral × √252. Sharpe: media / desviación muestral × √252. Sortino: media /
raíz de la media de los retornos negativos al cuadrado (ceros en los restantes
intervalos) × √252. Referencia 0%; sin dos intervalos o sin denominador se devuelve
nulo en el indicador correspondiente. 252 es una convención, no una validación de
calendario. Calmar = rentabilidad anualizada ACT/365 / magnitud de caída máxima
entre las marcas observadas de la misma curva, sin redondeo previo; nulo si no
hay caída positiva válida. No se infiere ventaja estadística.

### TWR de cuenta

`rentabilidad_twr.calcular_twr` encadena los tramos entre flujos externos, con
valoración total inmediatamente anterior y posterior al mismo instante y
diferencia igual al flujo. Exige totales verificados en una moneda y un
criterio comparable, horas con zona y un libro completo. No infiere el momento
del flujo ni valora la cuenta a partir de cotizaciones indicativas.
Los extremos no admiten flujos ambiguos. A diferencia del simulador SPYL,
no presupone ni imputa ejecuciones o flujos al cierre.

### MWR de cuenta

`rentabilidad_mwr.calcular_mwr` usa fechas contables ACT/365 y perspectiva del
inversor (aportación con signo negativo, retirada positiva). Agrupa importes
del mismo día; saldo inicial antes de cualquier flujo de ese día y terminal
posterior a sus flujos. El llamante debe acreditar esa convención, EUR, libro
externo completo y saldos documentados. No considera compras, ventas, intereses,
dividendos ni gastos como transferencias externas.

Certifica unicidad por una alternancia de signos del polinomio descontado o
por prefijos no positivos y suma positiva. Si no puede certificarla, si no hay
acotación numérica fiable o si falla el residual, se abstiene. La tasa es
anualizada, no TWR ni beneficio monetario; en horizontes cortos puede resultar
muy sensible. No valida por sí sola el libro ni el patrimonio suministrado.

### Operaciones cerradas del comparador SPY 365d
Solo ciclos compra y venta ejecutadas; excluye posición abierta y orden pendiente.
P/L = caja tras venta menos caja antes compra, neto de costes modelados, USD;
retorno = P/L / caja antes compra × 100. Medias aritméticas sin ponderar por
duración, ganancias positivas y pérdidas negativas separadas; media de retorno
sobre todos los ciclos. Tasa de positivas incluye ciclos planos en denominador.
Ratio = media USD de ganancias / magnitud media USD de pérdidas; nulo si falta
alguna categoría o no hay operaciones cerradas. No incluye impuestos ni infiere
ventaja estadística.
