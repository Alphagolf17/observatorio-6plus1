# Apertura siguiente: horario de Nueva York y UTC

Complemento acotado al piloto anterior. [NIST, regla estadounidense desde 2007](https://www.nist.gov/pml/time-and-frequency-division/popular-links/daylight-saving-time-dst): segundo domingo de marzo y primer domingo de noviembre. Para 2022 son 13/03 y 06/11. El [calendario original de NYSE Group](https://ir.theice.com/press/news-details/2019/NYSE-Group-Announces-2020-2021-and-2022-Holiday-and-Early-Closings-Calendar/default.aspx) y la [sesión principal Arca](https://www.sec.gov/files/rules/sro/nysearca/2024/34-101985.pdf#page=3) son el marco de las cuatro sesiones ordinarias, no del horario extendido.

| Cierre–apertura siguiente | Reloj local | UTC |
|---|---|---|
| 11/03/2022 → 14/03/2022 | 16:00 EST → 09:30 EDT | 21:00 → 13:30 |
| 04/11/2022 → 07/11/2022 | 16:00 EDT → 09:30 EST | 20:00 → 14:30 |

`python piloto_apertura_arca_dst_2022.py historico_inicial/market_SPY_adjusted.csv` comprueba ambos pares con el mismo contrato de ejecución. Se ejecutó usando solo cuatro barras congeladas de ese archivo en `d01e99d1e741ed769e15222d144dbc99fd14e3b7`; no se publica ningún precio ni se toca la reserva. Las cuatro barras validan cobertura en esas fechas, no el instante en que Yahoo publicó el precio, liquidez o ejecutabilidad nominal. La disponibilidad al abrir se modela para probar orden, no se afirma como observada. Una zona fija se rechaza incluso con barras completas y, con el calendario válido, una apertura ausente también se rechaza. Dieciocho pruebas entre los pilotos y contrato, tres nuevas. Sin retornos, modelo ni producción.
