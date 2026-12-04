# Piloto descriptivo de estrés y rebote en SPY (v1)

No clasifica suelos, no mide flujos y no sugiere operaciones. Solo etiqueta un
episodio observado de precio y volumen. SPY en USD no equivale a SPYL en EUR.

- Candidato: caída de al menos 10% frente al máximo de los 63 cierres previos,
  caída diaria de al menos 2,5%, volumen de al menos 1,5 veces la mediana de las
  20 sesiones previas. Los tres filtros deben cumplirse.
- Durante las siguientes 10 sesiones, por este orden: un cierre inferior al
  cierre del candidato invalida; un cierre al menos 2% superior al candidato
  y superior a su media de 10 cierres (inclusive) etiqueta rebote técnico;
  si ninguna condición se cumple al cierre de la décima, expira. No se
  apilan candidatos; no se abre otro en la sesión que resuelve el anterior.
- El calendario NYSE Arca filtra cierres provisionales según la hora de
  corte. Un hueco de precio o volumen interrumpe el episodio y reinicia
  las ventanas: no se reconstruye un cierre ni se ignora una sesión perdida.
- Usar cierre ajustado por dividendos y splits y volumen publicado del
  mismo proveedor. El corte filtra sesiones, no demuestra cuándo se publicó
  un valor ni elimina revisiones históricas. No contempla correcciones
  posteriores de proveedor, acciones corporativas en el volumen ni otros
  mercados. El archivo debe tener una única fuente y el esquema del histórico
  ajustado ya existente.

Ejemplo reproducible con la copia archivada en noviembre:

```bash
python capitulacion_spy.py historico_inicial/market_SPY_adjusted.csv \
  --desde 2026-01-02 --corte 2026-11-28T10:00:00+00:00
```

Ese recorrido verifica que funciona con el histórico disponible. **No es una
validación predictiva**. Para una prueba futura no se ajustan umbrales sobre
ese recorrido: congelar el método, guardar observaciones de cada fecha con
fuente y sello real, y comparar contra el mismo universo y período (incluidos
episodios sin rebote). Un eventual backtest ejecutaría como pronto en la
apertura siguiente y descontaría comisiones y spread. Mantener el piloto
fuera de producción hasta que haya muestra suficiente y una evaluación
independiente.
