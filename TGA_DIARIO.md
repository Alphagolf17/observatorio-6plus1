# Saldo diario del Tesoro de EE. UU. (piloto)

Fuente: [Daily Treasury Statement, tabla I](https://fiscaldata.treasury.gov/datasets/daily-treasury-statement/operating-cash-balance). No sustituye a WTREGEN ni modifica el radar.

`python tga_diario.py respuesta-dts.json --retrieved-at <captura-ISO-8601-con-zona>`

Consulta directa: `python tga_diario.py --latest` consulta una ventana de 14 días naturales sin credenciales y registra la hora real de captura. No rellena días ausentes, aporta al informe diario la dirección frente al parte anterior cuando hay dos observaciones y no añade señales. La consulta opcional está aislada del ZIP obligatorio.

Entrada: respuesta completa de `/v1/accounting/dts/operating_cash_balance`, sin filtrar por nombre de cuenta. Para plazos largos, usar ventanas acotadas o implementar paginación completa, no combinar páginas parciales. La unidad son millones de USD.

- Antes del 01/10/2021: fila Federal Reserve Account, columna close_today_bal.
- Del 01/10/2021 al 17/04/2022: fila Treasury General Account (TGA), misma columna.
- Desde el 18/04/2022: fila Treasury General Account (TGA) Closing Balance, columna open_today_bal. Ese campo representa el cierre por el nombre de la fila, no la apertura.

Contraste con API real en seis fechas: 04/01/2016, 30/09/2021, 01/10/2021, 15/04/2022, 18/04/2022 y 01/12/2026. El cierre coincide con la columna Today de los [PDF del 15/04](https://fiscaldata.treasury.gov/static-data/published-reports/dts/DailyTreasuryStatement_20220415.pdf), [18/04](https://fiscaldata.treasury.gov/static-data/published-reports/dts/DailyTreasuryStatement_20220418.pdf) y [01/12](https://fiscaldata.treasury.gov/static-data/published-reports/dts/DailyTreasuryStatement_20261201.pdf).

La fecha en el PDF y la de captura no demuestran cuándo se publicó originalmente ni si hubo revisiones; se conserva `published_at: null`. No usar este archivo retrospectivo como información disponible para una señal histórica. Para el piloto en tiempo real se necesitarán capturas fechadas, deduplicación y comprobación con el calendario de publicaciones del Tesoro; no rellenar festivos ni declarar caducidad usando el calendario bursátil.
