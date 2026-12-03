# Verificación de la rama de mejoras

Verificación local del 3 de diciembre de 2026 sobre `d3e49ab4cce80e5dd654b256b4aecf34c4287e6f` (Python 3.12.16; Actions conserva Python 3.11):

- `python -m unittest discover -v`: 34 pruebas correctas. El workflow de la rama usa ahora ese mismo comando antes de recopilar datos.
- Se reprodujeron nueve etapas locales con un ZIP real con cierre de mercado del 2 de diciembre, en un directorio temporal: histórico, radar principal, registro de señales, rotación, diagnóstico, backtest, comparativa SPY, validación y sensibilidad. La rotación y el diagnóstico conservaron su fecha; había 20 activos comunes entre las dos últimas observaciones. El radar multiactivo también se ejercitó con datos emulados en la suite; el ZIP aportó su salida real ya guardada, no todas las series de Yahoo necesarias para regenerarlo offline.
- Se ejecutó el colector en otro directorio de prueba sin claves. Dejó un diagnóstico de recopilación incompleta y no reutilizó un CSV anterior como si fuera de ese día. No se verificaron descargas autenticadas, un Actions completo de la rama ni una entrega del informe diario.

## Cómo interpretar las salidas

- El manifiesto de series señala fuente, fecha observada y antigüedad. La hora de captura no equivale a la de publicación.
- Las versiones FRED se conservan desde la primera captura verificada. Un ZIP anterior no demuestra qué revisiones estaban disponibles entonces.
- La comparativa de la regla de 365 días usa SPY en USD y costes declarados; no representa SPYL en EUR ni una recomendación.
- Los cierres de GLD y BTC tienen relojes distintos. Los cambios de puesto de rotación comparan activos comunes, y no prueban entradas o salidas de dinero.
- [Referencias EUR](REFERENCIAS_EUR.md) y [registro de analistas](FUENTES_ANALISTAS.md) son utilidades de entrada local y privada; no descargan precios o subtítulos automáticamente ni están conectadas al informe diario.
- Esta verificación no modifica el proceso que se ejecuta en `main`.

## Repetir la verificación local

En un checkout separado, ejecutar `python -m unittest discover -v`. Para reproducir las etapas con un ZIP, copiar su contenido a un directorio temporal junto con los CSV de `historico_inicial/` del repositorio. Desde ese directorio, ejecutar los scripts en este orden, usando sus rutas en el checkout: `guardar_historico.py`, `radar.py`, `registro_senales.py`, `analisis_rotacion.py`, `diagnostico_mercado.py`, `backtest_6plus1.py`, `comparativa_spy_365d.py`, `validacion_6plus1.py`, `sensibilidad_6plus1.py`. El radar comprueba la antigüedad al ejecutarse: un ZIP viejo necesita simular explícitamente un reloj cercano al corte para una reproducción del radar, no cambiar fechas almacenadas.
