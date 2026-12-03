# Detección de novedades de YouTube

Este piloto consulta el feed Atom público de los canales originales: [José Luis Cava](https://www.youtube.com/channel/UCvCCLJkQpRg0NdT3zNcI08A) y [La Pizarra de Andrés](https://www.youtube.com/channel/UCEXbEm8RUvRkKUEo2RjKd9w). Usa los identificadores de canal y vídeo definidos en la [documentación de YouTube](https://developers.google.com/youtube/data/guides/push_notifications); no sigue canales por coincidencia del nombre.

```sh
python publicaciones_youtube.py --dias 3
python -m unittest -v test_publicaciones_youtube
```

La salida distingue fuente no verificada, fuente leída sin publicaciones recientes y publicaciones registradas como metadatos. Deduplica por vídeo, conserva publicación original y hora de captura por separado, y no trata una edición como nueva publicación. No presupone que el feed incluya todos los directos o vídeos. Cuando falla una fuente, intenta la otra y recomienda revisar el canal oficial; «no se pudo leer» no significa que el autor no publicara.

`--ndjson` emite solo entradas aptas para el [registro privado](FUENTES_ANALISTAS.md) y muestra el estado de cada canal por stderr. No envía notificaciones ni copia transcripciones. No incorpora conclusiones ni modifica Actions o el informe diario. Cinco pruebas sin red cubren entrada duplicada, fecha original, ausencia, canal parecido y formato XML erróneo. La red de prueba no permitió descargar estos feeds en directo; no dar por activa su ingesta de producción.
