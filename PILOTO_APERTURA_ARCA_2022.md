# Piloto de apertura siguiente · NYSE Arca, noviembre de 2022

Se acota al tramo 23–28/11/2022 de la sesión **principal**, no premercado/extendida. [NYSE Group, calendario original publicado por ICE](https://ir.theice.com/press/news-details/2019/NYSE-Group-Announces-2020-2021-and-2022-Holiday-and-Early-Closings-Calendar/default.aspx): 24/11 festivo y 25/11 cierre a las 13:00 de Nueva York. La [regla 7.34-E de Arca, descrita en el expediente SEC](https://www.sec.gov/files/rules/sro/nysearca/2024/34-101985.pdf#page=3), fija inicio de la sesión principal a las 09:30. [State Street](https://www.ssga.com/us/en/institutional/etfs/state-street-spdr-sp-500-etf-trust-spy) identifica la plaza de SPY como NYSE Arca.

Entrada: `python piloto_apertura_arca_2022.py historico_inicial/market_SPY_adjusted.csv`. Datos congelados en ese archivo de la revisión `84186da35e20770bb52b0b97c3ca8116edadbcd3`: se leyeron solo las tres barras del 23, 25 y 28 de noviembre, sin redistribuir precios ni calcular retornos. En el fixture de integración se representa la disponibilidad hipotética del precio de apertura con la hora de la sesión principal: el CSV ajustado no acredita ni la hora real de publicación ni que ese precio nominal fuera accesible en un bróker. No se usó como señal un retorno ni se evaluó la reserva.

- Cierre miércoles 23, 16:00 EST (21:00 UTC) → apertura viernes 25, 09:30 EST (14:30 UTC).
- Cierre anticipado viernes 25, 13:00 EST (18:00 UTC) → apertura lunes 28, 09:30 EST (14:30 UTC).
- Una barra del jueves festivo se rechaza; si falta la apertura del viernes, no se toma la del lunes.

`python -m unittest -v test_lab_execution test_piloto_apertura_arca_2022`: 15 casos pasaron, cuatro nuevos. No extrapolar este calendario manual a otras fechas, mercados, interrupciones ni sesiones extendidas.
