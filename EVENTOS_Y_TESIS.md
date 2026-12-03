# Anuncios políticos, tesis y reacción observada

Registrar por separado declaraciones, anuncios de medidas, publicación oficial, entrada en vigor, y tesis publicadas por analistas. Para un mismo anuncio con varias etapas, enlazar los registros en vez de contar varias reacciones independientes. Un vídeo editorial puede comentar un movimiento ya ocurrido; no usar la fecha de grabación como fecha de disponibilidad ni el título como evidencia. Registrar tesis e invalidación antes de medir sus resultados. Los comentarios sin previsión verificable se conservan como contexto.

Para cada evento: fuente directa, hora con zona y precisión, mercado y sesión, medida esperada frente a la anunciada (solo si está documentado), alcance y noticias simultáneas. Preferir precios negociados justo antes y a los 15 y 60 minutos, además del primer cierre posterior y la siguiente sesión. Si el activo está cerrado, indicar qué sesión se compara y no llamar «inmediata» a una reacción de cierre. No mezclar futuro, índice, USD, EUR y cotizaciones sin verificar; en cripto respetar el reloj de la serie. Para cambios de VIX usar puntos y distinguirlos de porcentajes. Un caso llamativo no valida una regla: archivar también episodios sin reacción, controlar tendencia previa y comparar clases de evento.

## Ejemplo: anuncio arancelario, 9 de abril de 2025

El [archivo oficial](https://www.govinfo.gov/content/pkg/DCPD-202500452/pdf/DCPD-202500452.pdf) confirma el contenido de la pausa; la [carta del Senado que enlaza los mensajes originales](https://www.schiff.senate.gov/wp-content/uploads/2025/04/2025.04.10-Sens.-Schiff-Gallego-Letter-to-WH-OGE-on-Insider-Trading-and-Tariffs.pdf#page=2) recoge la hora del anuncio (13:18 de Nueva York) y permite separarlo de un mensaje matinal. La [orden de la Casa Blanca](https://www.whitehouse.gov/presidential-actions/2025/04/modifying-reciprocal-tariff-rates-to-reflect-trading-partner-retaliation-and-alignment/) registra la entrada en vigor a las 00:01 del día 10 para las medidas descritas.

Al cierre del día del anuncio, el S&P 500 ganó aproximadamente 9,5% frente al cierre anterior; la siguiente sesión perdió alrededor de 3,5%, quedando todavía 5,7% por encima del cierre previo al anuncio. Entre el cierre del 2 y el del 8 de abril ya había retrocedido aproximadamente 12,1%. Son [cierres publicados por FRED](https://fred.stlouisfed.org/data/SP500), no una atribución causal ni una estimación a 15 minutos.

```sh
python estudio_eventos.py ejemplo_aranceles_20250409.json
python -m unittest -v test_estudio_eventos
```

El cálculo exige que el evento quede entre las marcas, valida la comparabilidad y devuelve el tramo previo y la persistencia solo si hay referencias. Su resultado es una comparación descriptiva y no genera órdenes, ingesta en vivo ni cambios al informe publicado.

## Contrastes: reacción general moderada o concentrada en un sector

Estas son comparaciones exploratorias, no una muestra representativa. «Primer cierre» significa el primer cierre de la sesión regular después de la referencia horaria indicada; no mide una reacción intradía. Las tres observaciones usan [cierres diarios del S&P 500](https://fred.stlouisfed.org/data/SP500).

| Evento | Referencia y alcance | Primer cierre | Siguiente sesión |
| --- | --- | ---: | ---: |
| 8 mayo 2025: acuerdo marco EE. UU.–Reino Unido | [Conferencia a las 10:48 de Nueva York](https://www.govinfo.gov/content/pkg/DCPD-202500573/html/DCPD-202500573.htm), con [adelanto previo](https://www.presidency.ucsb.edu/documents/pool-reports-may-8-2025) y comentarios simultáneos sobre China; [implementación posterior](https://www.ons.gov.uk/economy/nationalaccounts/balanceofpayments/bulletins/uktrade/may2025). | +0,58% | −0,07% |
| 30 mayo 2025: arancel al acero del 25% al 50% | [Discurso iniciado a las 17:40 de Nueva York](https://www.govinfo.gov/content/pkg/DCPD-202500649/html/DCPD-202500649.htm), después del cierre del viernes; el primer cierre es el del lunes 2 de junio. [Firma el 3 y entrada en vigor el 4](https://www.whitehouse.gov/fact-sheets/2025/06/fact-sheet-president-donald-j-trump-increases-section-232-tariffs-on-steel-and-aluminum/). | +0,41% | +0,58% |
| 7 agosto 2025: activos alternativos en planes 401(k) | [Fecha de la orden](https://www.govinfo.gov/content/pkg/DCPD-202500834/html/DCPD-202500834.htm), sin hora de firma verificada; el resultado es **variación del día**, no primer cierre después de la firma. [Otros aranceles entraron en vigor el mismo día](https://apnews.com/article/29c11e9dc5119afb28cdcd098bb43c3e). La orden pide revisar normas, no implica compras inmediatas. | −0,08% del día | +0,78% |

En el caso del acero, [Cleveland-Cliffs cerró alrededor de un 23% arriba el lunes](https://finance.yahoo.com/video/p-closes-higher-trade-hopes-224700721.html): un índice estable o con cambios moderados no sustituye el seguimiento del sector directamente expuesto. No extrapolar un solo valor al sector entero ni atribuir al anuncio todos los movimientos del día.

```sh
python estudio_eventos.py ejemplo_acuerdo_reino_unido_20250508.json
python estudio_eventos.py ejemplo_arancel_acero_20250530.json
```

Para ampliar la muestra sin seleccionar por resultado, fijar por adelantado la fuente oficial, el período y los criterios de inclusión; conservar observaciones con reacción pequeña o datos insuficientes. No dar una hora artificial al caso 401(k) para hacerlo compatible con el código.
