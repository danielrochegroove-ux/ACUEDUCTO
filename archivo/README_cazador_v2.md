# Cazador v2 — Documento Fundacional

**Para el auditor.** Junio 2026.

---

## 1. Propósito

Este proyecto nace de una intuición simple: **barrer historiales financieros buscando
patrones que predigan retornos con significancia estadística real.** No machine
learning, no redes neuronales. Más bien un método artesanal: agarrar datos macro
semanales, cruzarlos contra retornos de activos, y encontrar qué combinación de
variable + umbral + activo + horizonte sobrevive todos los chequeos.

El primer prototipo (Cazador v1) ya produjo un hallazgo operativo. Este documento
cuenta **el camino que recorrimos para llegar ahí** — lo que intentamos, lo que
tiramos a la basura, lo que sobrevivió, y las lecciones que nos dejó. La idea es
que vos, como auditor, entiendas de dónde venimos para pensar juntos el segundo
prototipo.

---

## 2. Lo que intentamos y descartamos (las 5 oleadas)

El proceso duró aproximadamente una semana intensiva (22-28 de junio de 2026) y
pasó por 5 fases. Cada una dejó algo aprendido.

### Oleada 1: Correlaciones puras

| Qué hicimos | Por qué no funcionó |
|---|---|
| Correlación de Pearson entre ~45 variables macro y retornos de 9 activos a múltiples horizontes (4w, 12w, 26w) | Te dice que hay relación en el pasado pero no te da un **umbral para actuar hoy**. Una correlación r=0.3 no te dice "comprá cuando X > Y". |
| Correlación de Spearman como chequeo de robustez | Mismo problema. Es una medida de asociación, no un plan de acción. |
| Lead-lag: ¿la variable X adelanta al activo Y por N semanas? | Las señales de lead-lag eran inestables entre períodos. Lo que "adelantaba" en 2010-2015 desaparecía en 2016-2020. |
| Matriz de correlación completa + clustering de variables redundantes | Identificamos variables muy correlacionadas entre sí (r > 0.7), pero no encontramos una forma de traducir eso a una regla operativa. |

**Lección:** La correlación es una pista, no una respuesta. Hace falta una metodología
que traduzca datos crudos en señales accionables con umbrales concretos.

### Oleada 2: Señales tácticas diarias

| Qué hicimos | Por qué no funcionó |
|---|---|
| Señales basadas en gaps diarios: "si NVDA abre >1.5% abajo y cierra verde, comprar" | Muy pocas señales (0.5 a 3 por año). Con tan pocas muestras, cualquier backtest es ruido estadístico. |
| Combos: gap + VIX + RSI + breadth | Las condiciones triples filtraban tanto que casi nunca se activaban. Y cuando se activaban, el resultado no era mejor que reglas más simples. |
| Patrones de velas (hammer, closing strength, overnight vs intraday) | Inconsistentes entre períodos. Lo que funcionaba en 2018 no funcionaba en 2022. |
| Análisis de volumen (expansiones de 3+ días, ratio NVDA/SPY) | Sin significancia estadística. Las muestras eran demasiado chicas. |
| Optimización de salidas (stops, trailing, MFE, VIX normalization exit) | **Ningún stop mejoró el resultado.** Los drawdowns se recuperaban solos en el 79% de los casos. Vender antes solo cortaba ganadores. |
| "Second gap" (falsa aurora), "sleep gap" (calma antes de tormenta) | Demasiado raros para validar. |

**Lección:** La frecuencia importa. Si una señal da menos de 5 entradas por década,
es imposible saber si funciona o es ruido. Además, el edge está en la **entrada**,
no en la salida. Optimizar salidas es overfitting.

### Oleada 3: Scores compuestos

| Qué hicimos | Por qué no funcionó |
|---|---|
| Score macro = VIX×0.4 + NFCI×0.4 + liquidez×0.2 | Los pesos eran arbitrarios. Cambiar un peso 5% cambiaba completamente el ranking de señales. |
| Grilla de pesos: probar todas las combinaciones de pesos que sumen 1.0 | Explosión combinatoria. Y aún así, los pesos "óptimos" cambiaban según el período. |
| Score con normalización min-max de cada variable a [0,1] | Funcionaba, pero la normalización min-max es frágil: un outlier te comprime todo el resto del rango. |

**Lección:** No sirve optimizar pesos. Es mejor **calibrar cada variable por separado**
contra umbrales con sentido económico, y después darles pesos fijos basados en
importancia relativa, no en optimización. De acá nació `score_bad_good`.

### Oleada 4: Descubrimiento del COT

| Qué hicimos | Resultado |
|---|---|
| Bajamos datos del Commitment of Traders (CFTC) — posicionamiento semanal de Leveraged Funds en futuros del S&P 500 | **Esto fue el punto de inflexión.** Los datos COT mostraron poder predictivo real sobre retornos de equities. |
| Correlacionamos cambios en COT vs retornos forward de 9 activos (SPY, QQQ, NVDA, SMH, AAPL, IWM, XLF, XLK, XLE) a 4w, 12w, 26w | Las señales basadas en cambios absolutos (>30K contratos) funcionaban mejor que percentiles o correlaciones. |
| Analizamos el COT por tipo de participante (Leveraged Funds, Asset Managers, Dealers) | Leveraged Funds resultó ser el participante con mayor poder predictivo. |

**Lección:** Los datos de posicionamiento institucional (no precio, no volumen —
**posicionamiento real reportado**) fueron la fuente más robusta de todas las que
probamos. La frecuencia semanal resultó ideal: suficientes muestras para validar,
sin el ruido del día a día.

### Oleada 5: PHI + Cazador (lo que sobrevivió)

Esta fase ya fue de **consolidación y auditoría**. No se descartó nada — se refinó
y se validó. El resultado son los dos artefactos que existen hoy (ver sección 3).

---

## 3. Lo que sobrevivió: PHI y Cazador

### 3.1 PHI — Pipeline Health Index (el termómetro)

**Qué es:** Un indicador semanal (0 a 1) que mide la salud de la tubería de
transmisión de liquidez: ¿el dinero que imprime la Reserva Federal llega realmente
a los mercados?

**Cómo se construye:** 13 componentes en 4 capas. Cada componente se calibra con
`score_bad_good(valor, umbral_malo, umbral_bueno)` — una interpolación lineal entre
0 (malo) y 1 (bueno). Los umbrales vienen de teoría económica y observación empírica,
no de optimización.

| Capa | Peso | Qué mide | Componentes |
|------|------|----------|-------------|
| **C1: Fed → Reservas** | 30% | ¿La liquidez que crea la Fed llega a los bancos? | c1_r52 (rolling 52w Fed vs Reservas), c1_rrp (drenaje Reverse Repo), c1_ratio (transmisión), c1_tga (drenaje TGA) |
| **C2: Reservas → Préstamos** | 25% | ¿Los bancos prestan o acumulan? | c2_r52 (rolling 52w Reservas vs Préstamos), c2_direction (misma dirección?), c2_drt (tightening crediticio SLOOS) |
| **C3: Préstamos → Mercados** | 25% | ¿El crédito llega a los activos financieros? | c3_r52 (rolling 52w NFCI vs COT), c3_nfci_driver (¿NFCI activo?), c3_cot_spy_same (¿COT y SPY misma dirección?) |
| **Cross: Entorno macro** | 20% | Condiciones financieras generales | x_nfci (nivel NFCI), x_dff (dirección tasas Fed), x_curve (curva 10Y-2Y) |

**Clasificación:**
| PHI | Estado | Significado |
|-----|--------|-------------|
| > 0.65 | FUERTE | Liquidez abundante, todos los eslabones funcionan |
| 0.55 – 0.65 | SALUDABLE | Fluye bien, vigilar eslabones débiles |
| 0.45 – 0.55 | FRÁGIL | Transmisión justa, sin margen |
| 0.35 – 0.45 | ESTRÉS | Al menos un eslabón comprometido |
| < 0.35 | CRISIS | Tubería rota, modo defensa |

**Validación:** 12 tests automatizados (`test_phi.py`). Cobertura explícita
(`PHI_coverage` y `PHI_full`). 1,277 semanas desde enero 2002 sin NaN.

**El PHI NO es una señal de trading.** Es contexto. Te dice cómo está el sistema.
No filtra entradas ni salidas — simplemente informa.

### 3.2 Cazador — La señal COT (el gatillo)

**Qué es:** Una regla operativa simple detectada por barrido sistemático.

**La regla:**
| Elemento | Valor |
|----------|-------|
| Señal | COT_up_30K: Leveraged Funds aumentan su posición neta larga en S&P 500 en >30,000 contratos en una semana |
| Activo | SMH (VanEck Semiconductor ETF) |
| Entrada | Lunes siguiente a la publicación del COT (viernes 3:30 PM ET) |
| Salida | 20 días hábiles después |
| Solapamiento | Una posición a la vez. Si hay nueva señal con posición activa, se ignora. |
| Tamaño | 2-5% del capital |
| Stop loss | No se usa. Drawdowns se recuperan en el 79% de los casos. |

**Evidencia (33 entradas no solapadas, 2010-2026):**
| Activo | Retorno 20d | Win% | Alpha abs | Alpha vs SPY | IC 95% inf | p-value |
|--------|------------|------|-----------|-------------|-----------|---------|
| **SMH** | +6.1% | 79% | +3.9% | +3.3% | +2.5% | 0.0002 |
| NVDA | +7.0% | 70% | +3.2% | +4.3% | +2.7% | 0.0006 |
| GOOGL | +4.4% | 73% | +2.6% | +1.6% | +1.5% | 0.0008 |
| SPY | +2.8% | 82% | +1.6% | — | +1.2% | 0.0002 |
| QQQ | +3.3% | 76% | +1.7% | +0.5% | +1.2% | 0.0016 |
| XLF | +3.1% | 79% | +2.1% | +0.3% | +1.5% | 0.0000 |

La señal funciona en los 6 activos principales. No es cherry-picking de SMH: el
fenómeno es transversal. SMH resultó el mejor vehículo por retorno absoluto, pero
la señal subyacente es macro (posicionamiento institucional en S&P 500), no
específica de semiconductores.

---

## 4. La metodología que sí funciona

Estas son las herramientas de validación que sobrevivieron y que deberían ser el
estándar para cualquier intento futuro:

### 4.1 Barrido sistemático (grid search sin cherry-picking)

```
Para cada activo (9):
  Para cada tipo de señal (13):
    Para cada período (5):
      Para cada horizonte (4):
        Calcular retorno forward → win rate → significancia
```

Total: 9 × 13 × 5 × 4 = 2,340 combinaciones. **Todas visibles.** Sin elegir a dedo
la que "funciona" — se mira el panorama completo y se busca la que sobrevive todos
los chequeos.

### 4.2 Walk-forward (el verdadero test)

Optimizar en datos viejos, probar **sin tocar nada** en datos que el modelo nunca vio.

Cortes: 2014, 2019, 2021, 2023. Si la señal sobrevive 3+ de 4 cortes out-of-sample
con retorno positivo y win rate ≥50%, es robusta.

### 4.3 Señales no solapadas

≥28 días calendario entre entradas. Si dos señales caen en semanas consecutivas,
se toma solo la primera. Esto evita el sesgo de clustering: 5 señales en un bull
market no son 5 evidencias independientes — son una sola.

### 4.4 Bootstrap + IC 95% + p-value

Remuestreo de 5,000 iteraciones para construir intervalos de confianza. Si el
límite inferior del IC 95% es positivo, el edge es real con alta probabilidad.

### 4.5 Calibración por umbrales (score_bad_good)

En vez de correlacionar variables crudas, se calibra cada una contra umbrales con
sentido económico:

```python
def score_bad_good(val, bad, good):
    """0 en 'bad', 1 en 'good'. Maneja rangos ascendentes y descendentes."""
    if pd.isna(val): return 0.5
    if good > bad:
        return max(0, min(1, (val - bad) / (good - bad)))
    else:
        return max(0, min(1, (bad - val) / (bad - good)))
```

Esto convierte cualquier variable (tasa, ratio, spread, nivel) en una señal de 0 a 1
interpretable y ponderable.

---

## 5. Lecciones para el segundo prototipo

1. **Frecuencia semanal es el sweet spot.** Diario es demasiado ruidoso y da pocas
   señales. Mensual da pocas muestras para validar. Semanal balancea todo.

2. **Una regla simple > un combo complejo.** Las reglas con 3+ condiciones sufren
   overfitting. Es preferible una sola condición con umbral claro.

3. **No optimizar salidas.** Si el edge está en la entrada, tocar la salida solo
   introduce ruido y overfitting. Salida fija (20 días) funcionó mejor que stops,
   trailing y exits condicionales.

4. **El PHI es contexto, no filtro.** Intentamos usar el PHI para filtrar entradas
   ("solo comprar si PHI > 0.55") y no mejoró los resultados. El PHI informa pero
   no restringe.

5. **Datos de posicionamiento > datos de precio.** El COT (posicionamiento real
   reportado por instituciones) fue más predictivo que cualquier derivado de precio
   o volumen que probamos.

6. **Arrancar con barrido completo, no con hipótesis.** La metodología correcta es:
   tirar la red amplia, ver qué flota, y después validar con walk-forward. No al revés.

7. **El no-solapamiento es obligatorio.** Sin esta restricción, las señales se
   agrupan en clusters por régimen de mercado y la estadística miente.

8. **Los pesos fijos > pesos optimizados.** Optimizar pesos es overfitting. Es mejor
   asignar pesos por importancia conceptual (ej: Capa 1 pesa más que Capa 2 porque
   sin transmisión Fed→Bancos el resto no existe) y no tocarlos.

---

## Anexo A: Mapa de archivos del proyecto v1

El código del primer prototipo está en `/mnt/d/Desktop/pipeline_cazador/`.

| Archivo | Qué hace |
|---------|---------|
| `LEEME.txt` | Instrucciones de instalación y uso diario |
| `cazador_final.md` | Documento de cierre operativo con toda la evidencia |
| `Pipeline.bat` | Orquestador: descarga datos → calcula PHI → genera dashboard |
| `phi/config/fred_series.json` | Catálogo de ~45 series FRED con metadatos |
| `phi/scripts/download.py` | Descarga inicial de datos históricos de FRED |
| `phi/scripts/build.py` | Construye `weekly_state.csv` desde datos crudos |
| `phi/build_phi.py` | Calcula el PHI semanal (13 componentes, 4 capas) |
| `phi/test_phi.py` | 12 tests automatizados de integridad del PHI |
| `phi/common.py` | Configuración de rutas para el módulo PHI |
| `cazador/common.py` | Configuración de rutas para el módulo Cazador |
| `cazador/download_latest.py` | Actualización semanal de datos COT y SMH |
| `cazador/dashboard_unified.py` | Genera dashboard HTML interactivo |
| `cazador/audit_walkforward.py` | Validación walk-forward 4 cortes |
| `cazador/audit_systematic.py` | Barrido masivo 1,872 combinaciones |

---

## Anexo B: Tabla de evidencia completa

**COT_up_30K, 33 entradas no solapadas (≥28 días). 2010-2026.**

| Activo | 20d ret | Win% | Peor drawdown | Alpha abs | Alpha vs SPY | IC 95% inf | p-value |
|--------|---------|------|---------------|-----------|-------------|-----------|---------|
| SMH | +6.1% | 79% | −19.7% | +3.9% | +3.3% | +2.5% | 0.0002 |
| NVDA | +7.0% | 70% | −16.3% | +3.2% | +4.3% | +2.7% | 0.0006 |
| GOOGL | +4.4% | 73% | −16.2% | +2.6% | +1.6% | +1.5% | 0.0008 |
| SPY | +2.8% | 82% | −12.0% | +1.6% | — | +1.2% | 0.0002 |
| QQQ | +3.3% | 76% | −13.9% | +1.7% | +0.5% | +1.2% | 0.0016 |
| XLF | +3.1% | 79% | −9.7% | +2.1% | +0.3% | +1.5% | 0.0000 |
| XLK | +2.4% | 73% | −13.0% | +1.0% | +0.4% | +1.1% | 0.0074 |
| AAPL | +2.3% | 70% | −13.8% | +0.7% | +0.8% | +0.9% | 0.0092 |
| XLE | +1.2% | 67% | −11.7% | +1.0% | +0.2% | +0.5% | 0.0186 |

**Curva de retorno intra-período (SMH):**
| 5d | 10d | 15d | 20d |
|-----|------|------|------|
| +1.2% (62% win) | +3.8% (64% win) | +4.5% (66% win) | +6.1% (79% win) |

**Robustez:**
| Prueba | Resultado |
|--------|-----------|
| Walk-forward 4/4 cortes OOS | ✅ |
| Bootstrap p < 0.001 (SMH) | ✅ |
| IC 95% positivo (los 6 activos principales) | ✅ |
| Estable pre/post 2018 (11/12 activos) | ✅ |
| 9/9 activos con alpha positivo (señal macro) | ✅ |
| 6/6 umbrales funcionan (10K a 50K) | ✅ |
| Funciona pre y post AI boom (2023) | ✅ |

---

## Anexo C: Fuentes de datos

| Fuente | Qué provee | Frecuencia | URL |
|--------|-----------|------------|-----|
| **FRED** (St. Louis Fed) | ~45 series macro: tasas, reservas, préstamos, inflación, empleo, NFCI, VIX | Diaria a mensual | [fred.stlouisfed.org](https://fred.stlouisfed.org) |
| **CFTC COT** | Posicionamiento semanal de Leveraged Funds, Asset Managers, Dealers en futuros S&P 500 (código 13874+) | Semanal (viernes) | [cftc.gov](https://www.cftc.gov/dea/futures/deacmesf.htm) |
| **Yahoo Finance** | Precios históricos diarios de ETFs y acciones (SPY, QQQ, SMH, NVDA, etc.) | Diaria | [finance.yahoo.com](https://finance.yahoo.com) |

---

*Cazador v2 — Documento fundacional. Junio 2026.*
*Código del prototipo v1 en `/mnt/d/Desktop/pipeline_cazador/`.*
*12 tests del PHI: 12/12. Walk-forward: 4/4. Bootstrap p < 0.001.*
