# Observatorio 6+1
Sistema de diagnóstico e investigación financiera. No ejecuta operaciones ni accede a cuentas de inversión.

- [Hoja de ruta y estado comprobado](ROADMAP.md)
- [Hipótesis, experimentos y resultados](HIPOTESIS_EXPERIMENTOS.md)
- [Referencias de comparación reproducibles](REFERENCIAS_COMPARACION.md)

El [workflow diario](.github/workflows/observatorio.yml) recopila cinco series de mercado y ocho macro, y calcula el radar y la rotación por separado. Su horario está declarado en el propio workflow. El [workflow de históricos ajustados](.github/workflows/historico_inicial.yml) mantiene un núcleo de cinco instrumentos; eso no equivale a disponer de históricos ajustados del universo completo. El repositorio conserva históricos y señales a través del proceso validado; los artefactos descargables tienen una retención limitada.

Abrir **Actions → Observatorio 6+1** para verificar conclusión, rama y artefacto. Para consumir el ZIP no basta con que el colector marque complete: verificar inventario, fecha del radar, cobertura y diagnóstico tal como define la hoja de ruta. No usar parciales como resultados nuevos. Los precios del radar son referencias de cierre y no necesariamente en EUR; las observaciones macro pueden tener retraso y revisiones. Reservar el laboratorio para pruebas reproducibles fuera de producción. No guardar claves, datos personales o series sin derecho de redistribución en el repositorio ni en artefactos innecesarios.

## Desarrollo y configuración
Instalar las dependencias del repositorio y ejecutar `python -m unittest discover -v` para probar cambios de código. Configurar `ALPHAVANTAGE_API_KEY` y `FRED_API_KEY` como secretos de Actions cuando corresponda; nunca usar valores reales en pruebas locales publicables. Las ramas de investigación no deben escribir históricos en `main`.
