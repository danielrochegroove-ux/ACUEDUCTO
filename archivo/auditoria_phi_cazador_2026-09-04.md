# Auditoría de datos — PHI v2 y CAZADOR v2

**Fecha de auditoría:** 2026-09-04
**Alcance:** Verificación de los valores fuente contra las páginas oficiales de FRED (fred.stlouisfed.org), el reporte TFF de la CFTC y datos de precios de mercado (SPY/SMH), comparados contra los outputs reportados por el sistema.
**Método:** Fetch en vivo de cada serie/fuente primaria al momento de la auditoría; no se revisó el código fuente, solo los datos de salida.

---

## Resumen ejecutivo

| Bloque | Estado | Detalle |
|---|---|---|
| FRED — WALCL, WRESBAL, WTREGEN, NFCI | ✅ OK | Coinciden exactamente |
| FRED — RRPONTSYD | 🟡 Menor | Valor correcto, un día atrasado respecto al dato ya disponible |
| FRED — DFF | 🟡 Menor | Valor correcto, fecha inflada (no hay dato real más reciente que el usado) |
| FRED — DGS10, DGS2 | 🔴 Error de valor | Los valores no coinciden con el último dato real publicado |
| FRED — TOTLL | 🔴 Error grave | Fecha imposible para la serie (no es miércoles) y valor sin correspondencia con ningún dato publicado |
| CFTC / COT (CAZADOR v2) | ✅ OK | Los tres valores (LevFunds, AssetMgr, Open Interest) coinciden exactamente contra la fuente oficial |
| Precios SPY/SMH — valores "previo" | ✅ OK | Coinciden exactamente |
| Precios SPY/SMH — valores "actual" (hoy) | 🟡 Menor | Dentro del rango real del día pero no coinciden con el cierre; parece ser snapshot intradía |
| Reglas evaluadas (lógica) | ✅ OK | Las 3 reglas están bien evaluadas dado el input que reciben |
| Texto "tendencia: estable/mixto" | 🔴 Revisar | El calificativo "mixto" no es consistente con los tres deltas de tendencia, que son casi idénticos |

---

## 1. PHI v2 — Verificación de series FRED

### 1.1 Coinciden exactamente

| Serie | Fecha panel | Valor panel | Valor real FRED | Link |
|---|---|---|---|---|
| WALCL | 2026-09-02 | 6.7372e+06 | 6,737,204 | https://fred.stlouisfed.org/series/WALCL |
| WRESBAL | 2026-09-02 | 2.89453e+06 | 2,894,531 | https://fred.stlouisfed.org/series/WRESBAL |
| WTREGEN | 2026-09-02 | 967,935 | 967,935 | https://fred.stlouisfed.org/series/WTREGEN |
| NFCI | 2026-08-28 | -0.558 | -0.558 | https://fred.stlouisfed.org/series/NFCI |

### 1.2 RRPONTSYD — dato de un día atrasado

- Panel: fecha 2026-09-02, valor 0.525
- Real (verificado): 2026-09-02 = 0.525 → **coincide**
- Pero ya existía una observación más reciente al momento del corte: **2026-09-03 = 0.702** (publicada el mismo 3 de septiembre)
- **Hallazgo:** el pipeline no está tomando el dato diario más reciente disponible; se queda un día atrás.

### 1.3 DFF — fecha inflada, valor casualmente correcto

- Panel: fecha reclamada 2026-09-04, valor 3.63
- Real: la última observación publicada en FRED es **2026-09-02 = 3.63** (actualizado Sep 3, 3:16pm CDT). No existe observación DFF para 09-03 ni 09-04 al momento del corte.
- El valor coincide solo porque la tasa lleva varios días plana en 3.63. La fecha está mal etiquetada.

### 1.4 DGS10 — error de valor

- Panel: fecha reclamada 2026-09-04, valor **4.77**
- Real: última observación publicada (2026-09-02) = **4.79**
- Diferencia: **-0.02 pts**. No es solo un problema de fecha; el valor numérico no corresponde al dato oficial más reciente.

### 1.5 DGS2 — error de valor

- Panel: fecha reclamada 2026-09-04, valor **4.34**
- Real: última observación publicada (2026-09-02) = **4.39**
- Diferencia: **-0.05 pts**.

**Impacto en el score:** el componente `x_curve` usa la pendiente 10y-2y.
- Pendiente real (09-02): 4.79 - 4.39 = **0.40**
- Pendiente implícita del panel: 4.77 - 4.34 = **0.43**
- Esto puede estar moviendo el score de `x_curve` (reportado en 0.62) respecto al valor que resultaría con los datos reales de FRED.

### 1.6 TOTLL — error grave (fecha imposible + valor sin corresponder)

- Panel: fecha reclamada **2026-09-04**, valor **14,033.9**
- TOTLL es una serie **semanal, con corte los miércoles**. El 4 de septiembre de 2026 es **viernes** — esa fecha no puede corresponder a ninguna observación real de esta serie.
- Última observación efectivamente publicada en FRED al momento del corte: **2026-08-19 = 14,016.4598** (actualizada el 28 de agosto). La actualización correspondiente a la semana del 26 de agosto estaba programada para publicarse el mismo 4 de septiembre pero **no se reflejaba aún** en FRED al momento de esta auditoría.
- **Es el mismo tipo de error de TOTLL que ya se había identificado en auditorías anteriores del sistema** (ver notas históricas del proyecto) — parece ser un bug recurrente, no un caso aislado.
- **Impacto:** este es el dato que más pesa en la capa "Reservas → Préstamos" (la capa que el propio sistema marca como más débil / en estrés, con `c2_direction = 0`). Cualquier lectura de esa capa debe tratarse con cautela hasta corregir esto.

---

## 2. CAZADOR v2 — Verificación CFTC / COT

**Resultado: ✅ Verificado al 100%, sin errores.**

Fuente localizada: reporte TFF **"S&P 500 Consolidated" (código CFTC #13874+)**, que agrupa el contrato E-mini + estándar + micro. Corte oficial: 2026-09-01.

| Métrica | Long | Short | Neto calculado | Neto panel | Estado |
|---|---|---|---|---|---|
| Leveraged Funds | 150,561 | 484,997 | -334,436 | -334,436 | ✅ exacto |
| Asset Managers | 1,159,145 | 222,834 | +936,311 | +936,311 | ✅ exacto |
| Open Interest | — | — | 2,079,148 | 2,079,148 | ✅ exacto |

**Reconstrucción de la semana previa (2026-08-25)** a partir de los deltas semanales que trae el mismo reporte:

| Métrica | Neto calculado (reconstruido) | Neto panel | Estado |
|---|---|---|---|
| Leveraged Funds | -328,531 | -328,532 | ✅ (diff. de 1 por redondeo) |
| Asset Managers | +954,976 | +954,976 | ✅ exacto |
| Open Interest | 2,074,931 | (implícito) | ✅ cruza contra reporte Legacy independiente para la misma fecha |

Los cambios semanales reportados (-5,904 y -18,665) cierran aritméticamente contra estos valores. **No se requiere ninguna corrección en esta sección.**

---

## 3. CAZADOR v2 — Verificación de precios (SMH / SPY)

| Dato | Panel | Real verificado | Fuente | Estado |
|---|---|---|---|---|
| SPY 2026-08-28 | 769.35 | 769.35 (cierre) | stockanalysis.com / twelvedata | ✅ exacto |
| SMH 2026-08-28 | 553.11 | 553.11 (cierre) | investing.com | ✅ exacto |
| SPY 2026-09-04 | 770.19 | 769.74 (cierre) | stockanalysis.com | 🟡 diff. $0.45 |
| SMH 2026-09-04 | 567.01 | ~565.53–566.73 (cotizaciones intradía, rango del día 557.72–569.40) | finviz / stockanalysis.com | 🟡 dentro de rango, no coincide con cotizaciones puntuales encontradas |

**Hallazgo:** los valores "previo" (base de comparación, ya cerrados) coinciden exactamente. Los valores "actual" (del mismo día de la corrida) caen dentro del rango real de negociación pero no coinciden con el cierre oficial — es consistente con que el pull vía Yahoo Finance chart API esté tomando una cotización intradía en vez de esperar el cierre.

**Recomendación:** si las reglas comparan contra datos backtesteados con cierres históricos, el dato del día actual debería usar también el cierre (o, si se necesita intradía por diseño, dejarlo documentado explícitamente para que no se mezclen fuentes de distinta naturaleza dentro del mismo cálculo).

El cálculo de `rel_SMH_chg_1w` (+2.4%) es matemáticamente correcto dado los inputs que usa el propio panel — el problema no está en la fórmula, está en el precio "actual" que alimenta la fórmula.

---

## 4. Reglas evaluadas — verificación lógica

| Regla | Condición | Valor evaluado | Resultado esperado | Resultado del sistema | Estado |
|---|---|---|---|---|---|
| COT_up_30K → SMH 60d | `chg_1w > 30,000` | -5,904 | False | ESPERAR | ✅ correcto |
| DIV_bear_CO_AssetMgr_10K_SMH_2pct → SMH 60d | `AssetMgr_chg < -10,000 AND rel_SMH_chg > 2%` | -18,665 y +2.4% | True | CONFIRMAR | ✅ correcto |
| COT_CO_AssetMgr_up_20K → NVDA 60d | `AssetMgr_chg > 20,000` | -18,665 | False | ESPERAR | ✅ correcto |

La lógica de evaluación está bien implementada. La única salvedad: la regla 2 depende del precio "actual" de SMH/SPY señalado como snapshot intradía en la sección 3 — si el cierre real de hoy mueve `rel_SMH_chg_1w` por debajo del 2%, la señal podría no sostenerse al cierre del día.

---

## 5. Texto generado — "Tendencia: estable / mixto"

Los tres deltas de tendencia reportados en el dashboard son:

- 4 semanas: -0.035
- 12 semanas: -0.033
- 26 semanas: -0.036

Las tres ventanas coinciden en signo y magnitud (variación de solo 0.003 entre la más corta y la más larga). Esto es una tendencia bajista leve **consistente**, no "mixta".

**Hipótesis de causa:** es probable que la palabra "mixto" no dependa de comparar los tres deltas entre sí, sino que venga de otra parte del sistema (p. ej. un conteo de capas con score bajo — hay 1 de 4 capas en estrés). Si es así, el texto está combinando dos conceptos distintos (consistencia temporal vs. composición por capas) en una sola etiqueta, lo cual es engañoso para quien lee el dashboard.

**Recomendación:** revisar la función que genera el string de tendencia y separar explícitamente:
1. Calificador de consistencia temporal (basado en comparar los 3 deltas entre sí)
2. Calificador de composición por capas (basado en cuántas capas están en estrés/fuerte)

---

## 6. Priorización sugerida para el programador

1. **Alta — TOTLL:** corregir la lógica de fecha/valor para esta serie. No debería poder generar una fecha que no sea miércoles. Revisar si hay un fallback que reutiliza el `known_date` del panel PIT en vez de la fecha real del último dato de FRED.
2. **Alta — DGS10 / DGS2:** investigar por qué el valor no coincide con el último dato oficial de FRED. Verificar si se está usando una fuente distinta (p. ej. un feed de mercado en vivo) en lugar de la serie constante-maturity de FRED, o si hay un desfase en el índice de la serie temporal al leer el CSV/API.
3. **Media — DFF / RRPONTSYD:** revisar el sello de fecha (`fecha fuente`) para que refleje la fecha real de la última observación disponible, no la fecha de corrida del sistema.
4. **Media — Precios SMH/SPY "actual":** decidir explícitamente si el pull del día en curso debe ser cierre o intradía, y documentarlo, dado que las reglas se backtestean contra cierres.
5. **Baja — Texto "estable/mixto":** separar el calificador de tendencia temporal del calificador de composición por capas.
6. **Sin acción necesaria:** CFTC/COT (Leveraged Funds, Asset Managers, Open Interest) y las reglas de decisión — verificados exactos.

---

## Apéndice — Fuentes consultadas

- https://fred.stlouisfed.org/series/WALCL
- https://fred.stlouisfed.org/series/WRESBAL
- https://fred.stlouisfed.org/series/RRPONTSYD
- https://fred.stlouisfed.org/series/WTREGEN
- https://fred.stlouisfed.org/series/TOTLL
- https://fred.stlouisfed.org/series/NFCI
- https://fred.stlouisfed.org/series/DFF
- https://fred.stlouisfed.org/series/DGS10
- https://fred.stlouisfed.org/series/DGS2
- https://www.tradingster.com/cot/futures/fin/13874+ (CFTC TFF, S&P 500 Consolidated)
- https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm
- https://stockanalysis.com/etf/spy/history/
- https://www.investing.com/etfs/holdrs-merrill-lynch-semiconductor-historical-data
