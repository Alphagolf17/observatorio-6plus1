# Comparador de cartera: SPYL en Xetra (EUR) y efectivo

Referencia pasiva reproducible para comparar con cualquier estrategia, no
recomendación ni ejecución. Inicializar con el mismo valor invertido y efectivo
que la estrategia en una fecha común: simula una asignación inicial sintética,
sin coste inicial de conversión. Aplicar los mismos flujos externos confirmados
a ambas. Una compra, venta, interés o dividendo no equivale por sí mismo a un
flujo externo. Una aportación destina una fracción documentada a SPYL y deja el
resto en caja. Una retirada consume caja antes de vender. No hay reequilibrio,
interés en caja, impuestos ni apalancamiento.

El comprador paga el cierre más medio diferencial, el vendedor recibe el cierre
menos medio diferencial; los dos pagan comisión por orden teórica. Estos costes
son parámetros, no datos observados. El valor día a día se marca al precio de
cierre. Las aportaciones/retiradas se aplican al final de sesión, ajustando el
retorno con el flujo externo: (valor final − flujo) / valor anterior − 1. Para una
comparación justa, ambas series han de tener un corte comparable. Si solo constan
extractos puntuales, no se puede estimar volatilidad o caída máxima real de la
cartera entre ellos ni inferir la rentabilidad diaria.

Fuente de identidad y fecha de inicio en EUR (no fuente de operaciones):
[State Street, SPYL IE000XZSV718](https://www.ssga.com/ie/en_gb/intermediary/etfs/state-street-spdr-sp-500-ucits-etf-acc-spyl-gy).
El módulo recibe cierres SPYL Xetra ya verificados y ordenados y flujos cuya
disponibilidad ya se contrastó. No importa archivos externos ni valida por sí
mismo calendario, frescura, licencias, fecha efectiva del flujo o ajustes por
splits. No usar antes del 1 de noviembre de 2023 ni rellenar huecos con SPY USD,
un NAV o una plaza diferente. Probar sensibilidades de coste y de aportación
separadamente; no seleccionar a posteriori la referencia que peor salió.

## Reproducción local (solo datos sintéticos)

`python -m unittest -v test_benchmark_spyl_eur`

El caso de retirada comprueba que una cartera con dos patas que paga primero
desde caja no es una mezcla a posteriori de dos carteras (100% SPYL y 100% caja).
La mezcla retira proporcionalmente de ambas patas; no conserva las mismas
participaciones. Esta prueba usa únicamente precios e importes inventados.
