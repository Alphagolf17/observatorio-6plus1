# Piloto de referencias en EUR

| ISIN | Símbolo en Xetra | Moneda de negociación | Ficha oficial |
| --- | --- | --- | --- |
| IE000XZSV718 | SPYL | EUR | [Deutsche Börse](https://live.deutsche-boerse.com/en/etf/state-street-spdr-s-p-500-ucits-etf-acc?mic=XETR) |
| IE00B5BMR087 | SXR8 | EUR | [Deutsche Börse](https://live.deutsche-boerse.com/en/etf/ishares-core-s-p-500-ucits-etf-usd-acc?mic=XETR) |

[State Street](https://www.ssga.com/lu/en_gb/intermediary/etfs/state-street-spdr-sp-500-ucits-etf-acc-spyl-gy) distingue la divisa de la clase de SPYL (USD) de la cotización de su listado alemán (EUR). Xetra puede servir de referencia, no sustituye al precio de ejecución, al bid/ask ni al precio de otro mercado para el mismo ISIN. [Trade Republic](https://support.traderepublic.com/es-es/705-On-which-trading-market-will-my-orders-be-executed) distingue modos de ejecución y [describe LS Exchange para operaciones fraccionarias](https://support.traderepublic.com/es-es/1420); para una ejecución concreta, consultar su confirmación. No inferir cobertura de divisa a partir de la moneda negociada.

## Entrada local o privada

```sh
python referencias_eur.py --csv /ruta/privada/referencias.csv
python -m unittest -v test_referencias_eur
```

Cabecera exacta (UTF-8, separador coma):

```text
isin,mic,moneda,tipo,precio,observado_en,recibido_en,retraso_nominal_min,fuente_url
```

- `tipo`: `ultima_operacion` o `cierre` oficial de la plaza indicada. No introducir NAV, conversiones FX, bid/ask ni precios de ejecución particulares.
- `precio`: decimal positivo con punto. Las fechas incluyen hora, segundos y zona; la hora de observación es la del mercado y la de recepción es la de captura. No rellenar la primera con la segunda. `--as-of` permite reproducir un corte; nunca incorporar datos que entonces aún no se habían recibido.
- `retraso_nominal_min`: información declarada por la fuente para la entrega utilizada; si no se conoce, dejar el campo vacío. No confundirlo con la antigüedad observada al corte. `--max-antiguedad-min` fija un umbral de reloj (60 por defecto); no pretende modelar festivos, cierres ni representar «tiempo real».
- La salida JSON distingue `sin_dato`, `antigua` y `disponible`. Si no se entrega CSV, ambos registros quedan sin dato. Un fichero inválido o contradictorio termina con código 2 sin emitir JSON. No se convierte a euros ni se sustituye ningún instrumento por SPY.
- Usar únicamente datos con permiso para el uso concreto y mantenerlos fuera del repositorio y de los artefactos públicos. El CSV no autentica por sí mismo a su proveedor; validar allí plaza, identidad y procedencia antes de importarlo.

Deutsche Börse ofrece [ficheros oficiales MiFID II](https://mds.deutsche-boerse.com/mds-en/real-time-data/MiFID-II-Disaggregated-Information-Products-delayed--1520116) de Xetra con 15 minutos de retraso nominal. Son un candidato para ingesta privada, [sujeto a su licencia](https://mfs.deutsche-boerse.com/DETR-posttrade); la disponibilidad pública de los ficheros no autoriza cualquier redistribución, uso comercial o integración. El piloto no descarga esos datos, no publica precios y no activa ninguna ingesta en Actions. Las pruebas usan únicamente datos sintéticos.
