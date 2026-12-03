# Registro de fuentes de analistas

- José Luis Cava: [canal oficial verificado](https://www.youtube.com/@JoseLuisCavatv).
- La Pizarra de Andrés: [página del autor](https://www.lapizarradeandres.com/mis-cosas) que enlaza al [canal principal](https://www.youtube.com/@lapizarradeandres), al [canal de directos](https://www.youtube.com/@lapizarradeandreslive) y a la [newsletter](https://news.lapizarradeandres.com/).

El registro no descarga vídeos, no se suscribe y no supone que haya texto accesible. [YouTube permite leer la transcripción en un vídeo con subtítulos](https://support.google.com/youtube/answer/15930243); su [API de descarga requiere permiso para editar ese vídeo](https://developers.google.com/youtube/data/reference/rest/v3/captions/download). Si no se puede revisar un pasaje o un texto público del autor, registrar solo metadatos. Un título, una descripción promocional o los capítulos no bastan para atribuir una tesis. Confirmar siempre canal, autor y, en entrevistas, quién habla: el validador no autentica el vídeo ni la interpretación.

Ejecutar sobre un archivo local y privado: `python registro_analistas.py --registro /ruta/privada/analistas.ndjson --dias 3`. Una observación JSON por línea con:

- `analista`: `cava` o `pizarra`.
- `url`: enlace directo al vídeo (no a la portada del canal) o a una edición pública concreta de la newsletter, si existe y es accesible. No introducir enlaces con tokens.
- `titulo`, `publicado_en`, `capturado_en`: la hora de publicación no es la de captura; usar ISO 8601 con zona horaria. Dejar `publicado_en` en `null` si no se verifica la hora exacta; se muestra aparte, nunca fingiendo novedad fechada.
- `evidencia`: `solo_metadatos` (sin tesis), `subtitulos_revisados` (paráfrasis breve en `tesis` y `segundo` del pasaje) o `texto_autor_revisado` (paráfrasis breve y enlace directo a la edición). No guardar texto completo, credenciales ni datos de cartera.
- Añadir otra observación si mejora la evidencia. Se agrupa por analista e identificador del contenido y se usa la última captura conocida en la hora de corte. Con `--as-of` se puede reproducir lo que constaba antes de una revisión posterior.

El JSON separa evidencia, metadatos y fecha no comprobada; una tesis describe la opinión del autor y no una recomendación del Observatorio. Sin entradas válidas, deja constancia de falta de cobertura, no de que nadie haya publicado. El piloto no cambia el informe diario ni GitHub Actions. Pruebas: `python -m unittest -v test_registro_analistas`.
