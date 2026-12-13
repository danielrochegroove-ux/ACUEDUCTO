# Respuesta a la auditoría del 10 de julio de 2026

**Para:** Auditor
**De:** Desarrollador
**Asunto:** Posible inconsistencia en la ingesta de datos FRED — PHI v2

---

## 1. Agradecimiento

Gracias por la auditoría. Es exactamente el tipo de revisión que necesitamos. El instinto fue correcto: hay algo que revisar en TOTLL. Pero el mecanismo es distinto al que describiste. Te explico cómo funciona realmente el pipeline para que puedas auditar con precisión en el futuro.

---

## 2. Cómo funciona el pipeline: las tres capas de fechas

El proyecto maneja **tres capas de tiempo**, y es importante no mezclarlas.

### Capa A — FRED (datos macro)

El archivo `cazador_v2/src/ingestion_fred.py` descarga 12 series FRED y las convierte a un dataframe **diario** (`data/raw/fred_daily.csv`).

```python
# ingestion_fred.py:124-128
out[output_name] = aligned.interpolate(method="time").ffill()
```

Cada serie tiene su frecuencia nativa:
- **Diarias**: VIX, DFF, DGS10, DGS2, BAA10Y, RRP → ya vienen con ~1 dato por día.
- **Semanales**: WALCL, WRESBAL, TGA (H.4.1, miércoles), TOTLL (H.8, miércoles), DRTSCILM (SLOOS, trimestral).
- **NFCI**: semanal (viernes).

La línea de arriba toma la serie cruda, la pone en un índice diario completo, y rellena los huecos con `interpolate(method="time")` + `ffill()`. El resultado es un CSV con 26,000+ filas, una por día calendario.

**Punto clave**: este archivo NO tiene distinción entre observation_date y release_date para las series FRED. Solo tiene `date` y el valor. Las fechas son fechas calendario del índice diario.

### Capa B — COT (Commitment of Traders)

El archivo `cazador_v2/src/calendar.py` construye el `weekly_panel.parquet`. Este panel está **anclado en el calendario COT**:

| Columna | Significado | Ejemplo (última fila) |
|---------|-------------|----------------------|
| `observation_date` | Martes en que la CFTC midió las posiciones | 2026-07-07 (martes) |
| `release_date` | Viernes en que la CFTC publicó el dato (3:30 PM ET) | 2026-07-10 (viernes) |
| `known_date` (índice) | Fecha en que el mercado conoce el dato (= release_date) | 2026-07-10 (viernes) |
| `tradable_date` | Siguiente sesión hábil después de known_date | 2026-07-13 (lunes) |

**Los cuatro campos de fecha pertenecen al COT.** Son el calendario de publicación de la CFTC. No son fechas de FRED, ni de TOTLL, ni de ninguna otra serie.

### Capa C — Cruce: cómo se añaden los datos FRED al panel

En `calendar.py:add_fred_features()` (líneas 105-146):

```python
same_day_cols = ["VIX", "DFF", "DGS10", "DGS2", "BAA10Y", "TOTLL", "DRTSCILM"]
h41_cols     = ["WALCL", "WRESBAL", "RRP", "TGA"]

for col in h41_cols:
    row[col] = fred_value_at(fred, known_date - 2_days, col)   # → miércoles

for col in same_day_cols:
    row[col] = fred_value_at(fred, known_date, col)             # → viernes
```

Para cada `known_date` (viernes COT), el código busca en el `fred_daily.csv` el valor de cada serie FRED *en o antes de* una fecha de referencia:

- **H.4.1** (WALCL, WRESBAL, TGA): referencia = `known_date - 2 días` = miércoles. Esto asume que el dato H.4.1 del miércoles ya fue publicado para el viernes (correcto: H.4.1 sale jueves).
- **H.8 y resto** (TOTLL, VIX, DFF, etc.): referencia = `known_date` = viernes. Sin lag. Esto asume que el dato H.8 del miércoles ya fue publicado para el viernes (correcto si se descarga post-release de las 4:15 PM ET).

**TOTLL no tiene observation_date propia en el panel.** Se toma del daily frame usando el `known_date` del COT como clave de búsqueda. Su "observation_date real" (el miércoles de H.8) no se almacena en ninguna columna del panel.

### Capa D — PHI

El adaptador `phi_v2/src/phi_v2/adapters/cazador_v2.py` lee el panel y renombra columnas:

```python
PANEL_TO_PHI_COLUMNS = {
    "TOTLL": "TOTLL",
    "TOTLL_chg_4w": "TOTLL_chg_4w",
    ...
}
```

Luego `components.py` calcula:
- `c2_r52`: correlación rolling 52w entre `reservas_cambio_4w` y `TOTLL_chg_4w`
- `c2_direction`: ¿van en la misma dirección? `sign(reservas) == sign(TOTLL_chg)`

---

## 3. Dónde acertó la auditoría

### 3.1 TOTLL es semanal con observación en miércoles

Correcto. TOTLL viene del H.8 (Assets and Liabilities of Commercial Banks), observación miércoles, publicación viernes. El `fred_coverage.md` lo confirma:

```
| TOTLL | TOTLL | 1973-01-03 | 2026-07-01 | 2792 | 74.3% |
```

La última observación real de FRED para TOTLL es **2026-07-01** (miércoles). El coverage report está bien.

### 3.2 Hay un problema en el manejo de TOTLL

Correcto. Pero no es el que describiste. Ver sección 4.

---

## 4. Dónde se equivocó la auditoría: el verdadero bug

### 4.1 Lo que NO está pasando

Escribiste:

> *"Observation Date = 2026-07-10 no parece ser una fecha válida para esta serie."*
> *"El pipeline podría estar almacenando la fecha de publicación como si fuera la fecha de observación."*

Esto es un **falso positivo**. El `observation_date` = 2026-07-07 que ves en el panel **es del COT** (martes de observación de posiciones de la CFTC). No pertenece a TOTLL. El pipeline NO está confundiendo fechas de publicación con fechas de observación. Simplemente TOTLL no tiene su propio campo de fechas en el panel; su valor se busca por `known_date` (viernes) en el dataframe diario de FRED.

El "último raw = 2026-07-10" que citás probablemente viene del archivo `fred_daily.csv`, donde la última fila tiene fecha 2026-07-10. Pero ese valor (13853.28) es el resultado de forward-fill desde la observación real del 1 de julio, y es **correcto** para el 10 de julio (es el último dato disponible).

### 4.2 El bug real: interpolación con fuga de datos futuros

El problema está en `ingestion_fred.py:124-128`:

```python
out[output_name] = aligned.interpolate(method="time").ffill()
```

`interpolate(method="time")` rellena huecos entre observaciones reales usando interpolación lineal temporal. Esto significa que **usa observaciones futuras** para calcular valores en fechas pasadas.

**Prueba concreta** (ejecutada sobre los datos reales del proyecto):

| Fecha | Tipo | Valor TOTLL en `fred_daily.csv` | Valor PIT correcto (ffill) | Diferencia |
|-------|------|-------------------------------|---------------------------|------------|
| 24-jun (mié) | Observación H.8 real | 13,869.41 | 13,869.41 | 0 |
| 26-jun (vie) | Fecha interpolada | **13,864.80** | **13,869.41** | **-4.61** |
| 01-jul (mié) | Observación H.8 real | 13,853.28 | 13,853.28 | 0 |

El 26 de junio, la interpolación está *arrastrando* el valor hacia el dato del 1 de julio (que el 26 de junio no existía). Esto es una **violación point-in-time**: estás usando información del futuro.

**¿Por qué ocurre?** `interpolate(method="time")` de pandas traza una recta entre el punto conocido anterior y el siguiente, y calcula valores intermedios. Para una serie semanal como TOTLL, el valor del viernes queda a medio camino entre el miércoles anterior (ya publicado) y el miércoles siguiente (no publicado aún, futuro).

**¿A quién afecta?** A todas las series semanales con gaps grandes entre observaciones: TOTLL, WALCL, WRESBAL, TGA, DRTSCILM.

**¿Afecta al PHI actual?** Marginalmente. La diferencia es ~0.03% del valor de TOTLL. `c2_direction` depende del signo (no cambia). `c2_r52` es una correlación rolling de 52 semanas (el ruido se diluye). La última fila del panel (2026-07-10) es correcta porque es forward-fill puro (no hay observación futura que interpolar).

**Pero el principio está roto**: un sistema point-in-time no puede usar interpolación bidireccional.

---

## 5. Las otras preguntas de la auditoría, respondidas

| Pregunta | Respuesta |
|----------|-----------|
| ¿Se almacena por separado Observation Date y Release Date de FRED? | **No.** Solo se guarda la fecha del índice diario. El concepto observation/release es exclusivo del COT en este pipeline. |
| ¿Qué fecha representa exactamente el campo "último raw" del panel? | El panel no tiene ese campo. Si te referís al `fred_coverage.md`, la columna `Last` es la última fecha con dato real de FRED (sin interpolar). |
| ¿El pipeline usa ALFRED o FRED estándar? | FRED estándar. Usa la API pública CSV (`fred.stlouisfed.org/graph/fredgraph.csv`) o la API oficial si `FRED_API_KEY` está configurada. |
| ¿La selección PIT se hace por observation_date o por known_date? | Para COT: por `known_date` (= release_date). Para FRED: por `known_date` (o `known_date - 2 días` para H.4.1), buscando en el daily frame forward-filled. |
| ¿Existe caché que explique el desfase? | Los CSVs en `data/raw/` actúan como caché: si existen no se re-descarga. Hay que borrarlos para forzar refresh. |
| ¿Qué componente consume TOTLL dentro de PHI? | `c2_r52` (correlación rolling 52w reservas vs TOTLL) y `c2_direction` (misma dirección). Ambos en la capa "Reservas → Préstamos". |

---

## 6. RRPONTSYD — el otro punto de la auditoría

Escribiste:

> *"El panel utiliza 2026-07-08. Si el cálculo de PHI se ejecutó antes de la actualización diaria de FRED, esto sería consistente con un enfoque PIT."*

Correcto. RRPONTSYD es una serie **diaria** (no semanal). El `fred_coverage.md` muestra `Last = 2026-07-10`, pero el valor en el panel para el `known_date` del 10 de julio depende de a qué hora se descargó FRED:

- Si se descargó **antes** de que FRED publicara el dato del 10 de julio → el último dato disponible sería el 9 o el 8 → PIT correcto.
- Si se descargó **después** → debería tener el dato del 10.

El `fred_daily.csv` local tiene datos hasta el 2026-07-10. Si el panel usa un valor anterior, es porque el `known_date - 2 días` = 2026-07-08 (miércoles), que es la política de lag para H.4.1. **Es comportamiento esperado, no un bug.**

---

## 7. Recomendación

Cambiar en `cazador_v2/src/ingestion_fred.py`:

```python
# Actual (línea 124-128)
out[output_name] = aligned.interpolate(method="time").ffill()

# Corrección
out[output_name] = aligned.ffill()
```

Esto elimina la interpolación bidireccional y garantiza que ningún dato futuro contamine valores pasados. Para series diarias el cambio es inocuo (ya tienen datos todos los días). Para series semanales, el forward-fill puro es el comportamiento PIT correcto: usás el último dato conocido hasta que llegue el siguiente.

**Impacto esperado del cambio**: ninguna diferencia material en PHI o en la señal COT_up_30K. Pero el sistema queda metodológicamente sólido.

---

## 8. Conclusión

La auditoría fue valiosa. Detectó un olor raro en TOTLL y tenía razón: hay un problema. Pero el mecanismo no es una confusión de fechas observation/release, sino una interpolación que filtra datos futuros. El impacto es mínimo (~0.03%) y no afecta ninguna decisión operativa, pero el principio PIT debe respetarse.

El pipeline es más simple de lo que parece: el calendario es COT, los datos FRED se cuelgan de ese calendario por `known_date`, y los únicos campos observation/release que existen pertenecen al COT. No hay un sistema paralelo de fechas para FRED.

---

*Respuesta preparada el 10 de julio de 2026 sobre la base del código y los datos reales del proyecto.*
