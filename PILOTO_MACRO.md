# Piloto de valor incremental macro

Compara SPY en USD y precios ajustados: técnico (retornos 5 y 20, distancia a SMA50) frente al mismo técnico con WALCL o WTREGEN por separado. Ambos modelos entrenan y se evalúan sobre las mismas filas. Característica macro: cambio de 28 días en observaciones semanales, con corte ALFRED del día natural anterior en Nueva York y tolerancia de antigüedad de 12 días. Entrada próxima apertura, salida cierre del horizonte, 15 pb por lado como supuesto. La métrica principal es Brier a 10 sesiones; 5 y 20 son secundarios. Diferencia negativa significa menor error al añadir macro, no más rentabilidad. Regresión logística L2 fija, entrenamiento expansivo por años previos, con purga de etiquetas que salen después de comenzar el nuevo año.

`python piloto_macro.py historico_inicial/market_SPY_adjusted.csv DIRECTORIO_ALFRED resumen.json`

El histórico ajustado no modela la ejecución real de SPYL en EUR ni la fiscalidad. Este análisis no es confirmación independiente o prospectiva, no considera reglas operativas y no modifica las señales del Observatorio. El intervalo por bloques de 40 registros es descriptivo, no corrige comparaciones múltiples ni la dependencia entre horizontes. Solo se conserva un resumen agregado; los archivos ALFRED no deben comprometerse ni subirse al artefacto.
