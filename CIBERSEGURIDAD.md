# Seguimiento de ciberseguridad y recuperación

El objetivo es distinguir tres preguntas. ¿Hay señales de interrupción de servicios o de tensión financiera? ¿Resisten mejor las empresas de seguridad? ¿Empieza a cambiar la estimación de sus beneficios?

## Lectura del cierre

El informe usa las mismas fotografías y fechas del radar. Presenta las rentabilidades de CIBR, QQQ, GLD y BTC-USD y las resta en puntos porcentuales a 5, 20 y 60 sesiones. BTC cierra después en UTC. XLF y CIBR se comparan también con SPY. El diferencial de crédito de alto rendimiento, VIX y el balance de la Fed llevan su fecha y cambio frente a la observación anterior. FRED puede revisar los datos. El balance del Eurosistema aparece en el contexto oficial con su propia unidad y frecuencia.

Usar **python informe_diario.py --archivo** para esta lectura sin red. En el [flujo diario](.github/workflows/observatorio.yml), la opción **--consultas** añade los datos siguientes al informe de la publicación válida. También se puede solicitar con **--archivo**. Los datos recuperados después del cierre no sirven para evaluar una decisión histórica. Cada grupo tiene un límite de 16 segundos y se ejecuta en paralelo con los otros grupos del panel.

## Cobertura de las consultas

- **Mercado.** Cierres ajustados en USD de Yahoo Finance mediante yfinance, con el calendario de bolsa del radar. HACK menos QQQ, KRE y KBE menos SPY. MOVE refleja volatilidad implícita de bonos y puede tener otro calendario. Se exige ventana completa, incluida la sesión de referencia. Se omiten valores ausentes o no positivos. Las doce empresas se ordenan por rentabilidad en 20 sesiones y se comparan con CIBR. Los componentes de los ETF pueden solaparse con las acciones.
- **Beneficios.** Para CVLT, RBRK, NTAP y FTNT se consulta la [tendencia del BPA](https://ranaroussi.github.io/yfinance/reference/api/yfinance.Ticker.get_eps_trend.html) del siguiente ejercicio fiscal frente a la estimación de hace 30 días. El cambio está en dólares por acción. La muestra de analistas y el ejercicio de referencia pueden variar. Los datos dependen de la cobertura de Yahoo.
- **Financiación.** [SOFR](https://markets.newyorkfed.org/api/rates/secured/sofr/last/10.json) menos [EFFR](https://markets.newyorkfed.org/api/rates/unsecured/effr/last/10.json) en puntos básicos. Última fecha efectiva común de la Fed de Nueva York, hasta cinco días naturales de antigüedad. Las tensiones de fin de mes también pueden moverlo.
- **Servicios.** Partes públicos de [Starling Bank](https://starlingbank.statuspage.io/), [Wise](https://status.wise.com/) y [Cloudflare](https://www.cloudflarestatus.com/). Se cuenta lo que la página marca abierto, distinguiendo impacto alto o crítico. Una incidencia local o un mantenimiento pueden aparecer en el recuento. Es una muestra puntual de servicios financieros e infraestructura. No mide la disponibilidad de la banca española ni identifica al causante.
- **Comunicaciones.** [SEC EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) de JPM, BAC, C, WFC, V, MA, MSFT y AMZN. Cuenta por separado los emisores que presentaron al menos un 8-K original con [apartado 1.05](https://www.sec.gov/newsroom/speeches-statements/gerding-cybersecurity-incidents-05212024) en dos semanas consecutivas de siete días hasta ayer en Nueva York. Excluye enmiendas. La publicación puede ser posterior al incidente. Las coincidencias justifican revisar los documentos antes de inferir propagación. Un emisor sin datos se excluye de ambos periodos.

## Qué contrastar en los próximos resultados

| Actividad | Empresas | Señal que respaldaría la hipótesis | Riesgo |
|---|---|---|---|
| Restauración de datos e identidades | Commvault (CVLT), Rubrik (RBRK) | Más ingresos recurrentes nuevos y caja por acción | Descuentos, dilución y competencia |
| Almacenamiento y copias protegidas | NetApp (NTAP) | Crecen servicios y margen además de ventas de equipos | Ciclo del hardware y coste de memoria |
| Redes y sistemas industriales | Fortinet (FTNT), Check Point (CHKP) | Pedidos seguidos de renovaciones | Reposición temporal de equipos |
| Identidad y accesos | Okta (OKTA), Zscaler (ZS) | Contratos adicionales y retención | Funciones incluidas en plataformas mayores |
| Plataformas, detección y respuesta | Palo Alto Networks (PANW), CrowdStrike (CRWD), SentinelOne (S) | Crecimiento orgánico y caja por acción | Compras de empresas, incentivos en acciones y valoración |
| Aplicaciones y continuidad de red | F5 (FFIV), Cloudflare (NET) | Crecen contratos de seguridad y margen | Coste de infraestructura y fallos propios |

## Interpretación y límites

Si los bancos caen, se amplían los diferenciales de crédito y sube la volatilidad, revisar el riesgo de mercado antes de interpretar una subida relativa de CIBR. Una empresa puede superar a CIBR perdiendo dinero. Contrastar la cotización con la evolución de contratos, estimaciones y valoración. Los precios por sí solos no atribuyen el movimiento a la IA.

Una raya o «sin verificar» indica cobertura insuficiente. No se asigna un cero. Los datos complementarios no cambian el universo base, el semáforo, el histórico ni las condiciones de publicación. Para repetir las pruebas sin proveedores, ejecutar **python -m unittest test_riesgo_ciber test_informe_diario test_validar_zip**.

## Cobertura de los índices de la SEC

El 28/12/2026, el índice de presentaciones de JPM ocupaba 4.663.973 bytes y
superaba los 4 MB que admitía el lector. Se aceptan hasta 12 MB por índice
de `data.sec.gov/submissions/`, con rechazo explícito si se excede el límite.
Las demás consultas conservan 4 MB. Se escalonan las peticiones y se acota
la espera según el tiempo restante, manteniendo el límite externo de 16 s.

Ensayo del 28/12 con `python informe_diario.py --archivo --consultas`.
Cierre de precios del 24/12 con 12/12 empresas y comunicaciones de 8/8
emisores para las dos ventanas semanales completas hasta el 27/12. Tardó
29,4 s en local. Son coberturas de pruebas distintas. Se conserva el control
de CIK, período, formulario y apartado. La ausencia de una notificación
en la muestra no permite descartar un incidente.
