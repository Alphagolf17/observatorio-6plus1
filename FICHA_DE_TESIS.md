# Ficha de tesis y revisión

1. **Antes del resultado:** identifica instrumento, mercado y divisa; separa plan estructural de hipótesis táctica. Escribe el plazo, un contraargumento, la condición observable que confirmaría la tesis y la que la invalidaría. Indica qué exposición directa e indirecta habría que revisar y conserva las fuentes y cuándo se conocieron. Archiva la ficha original con su huella; cambiar la tesis produce otra huella, no reescribe el pasado.
2. **Al revisar:** anota fecha de corte, fuente, precio comparable o razón de que falte, y si la exposición es admisible según límites acordados, elevada o desconocida. No deduzcas un límite personal de un dato aislado. Un precio que bajó, una opinión de un analista o un rango del semáforo no confirman por sí solos.
3. **Al informar:** distingue tesis invalidada, plazo vencido, concentración a revisar, contraste favorable, sin confirmar y datos insuficientes. Un contraste favorable no es una orden; aun con evidencia a favor faltan decisión humana, precio ejecutable y costes. Cuando falta un dato material, no conviertas la abstención en «mantener»: explica qué falta. Documenta también el coste de no actuar y una alternativa comparable.

```sh
python ficha_tesis.py ejemplo_ficha_tesis.json --as-of 2026-10-05T12:00:00Z
python -m unittest -v test_ficha_tesis
```

El ejemplo es sintético. El programa valida estructura y coherencia de fechas, no comprueba por sí mismo la veracidad ni firma el momento de creación; guarda versiones sin sobrescribirlas. La fecha conocida de una fuente no debe ser la fecha de la observación ni una publicación inferida. Un evento (por ejemplo, un anuncio arancelario) puede documentarse por separado con [el estudio de eventos](EVENTOS_Y_TESIS.md). No se conectan órdenes, datos privados, informes programados ni GitHub Actions externos a esta utilidad.
