# Resultado exploratorio · PILOTO-SPY-DIRECCION-001

Protocolo inscrito antes de calcular en `28530db9d0f4ed6e78509a4cae3345aee13afaba`. Reproducción desde la raíz: `python lab_spy_direccion.py historico_inicial/market_SPY_adjusted.csv`. Huella del archivo fijo en la versión especificada: `7ca1e10f43751c7baf8eaa9116c09ad23324a9899efd82d37b5fecd9048d5e4e`. No se añadió ni redistribuyó ningún CSV; para reproducir, usar el histórico ya disponible y autorizado para el usuario.

| Medida en validación | Regla de media de 20 cierres | Referencia siempre «no negativo» |
|---|---:|---:|
| Aciertos / casos | 520 / 1.005 | 559 / 1.005 |
| Exactitud | 51,74 % | 55,62 % |
| Aciertos en clase no negativa (559) | 65,12 % | 100 % |
| Aciertos en clase negativa (446) | 34,98 % | 0 % |
| Exactitud balanceada | 50,05 % | 50,00 % |

Ocho bloques, señales del 02/01/2020 al 28/12/2023. Ambos acertaron 364 veces; solo la regla, 156; solo la referencia, 195; ninguno, 290. Diferencia emparejada de exactitud: −3,88 puntos porcentuales. La única etiqueta que cruza la reserva quedó fuera; el programa no interpreta precios de la reserva. Se calcula la huella de los bytes del archivo completo para verificar identidad, sin utilizar esos precios para evaluación.

**Conclusión del piloto:** la regla fija no superó a la referencia en exactitud y su exactitud balanceada prácticamente coincide. No se optimizó la regla, no se afirma significación ni rentabilidad, no se genera señal de producción. Las sesiones son observadas; no se certifica ausencia de huecos bursátiles ni versión histórica de la fuente retrospectivamente ajustada. No prescribe modificar una cartera.
