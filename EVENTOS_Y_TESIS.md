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
