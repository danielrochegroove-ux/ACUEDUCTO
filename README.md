# ACUEDUCTO

Sistema semanal de diagnóstico de las tuberías de liquidez financiera global.
Core: Estados Unidos. Satélite: China. Hecho para un inversor de largo plazo.

## Principios

- Sin número mágico: el diagnóstico es por eslabones, y el eslabón más débil es el titular.
- Sin pesos inventados: la historia condicional (qué pasó después de cada estado) es la evidencia.
- No es una señal de compra/venta: es contexto con historia, para esperar mejor o salirse a tiempo.
- El semáforo de 3 colores (verde/amarilla/roja) muestra la verdad del sistema, con la regla
  anti-escondite: si un eslabón está en atención o peor, la luz no puede ser verde.
- Point-in-time estricto: solo información que existía en cada fecha.
- Lectura semanal de viernes, pedagógica, con alarmas.

## Estructura

- `src/acueducto/` — una sola calculadora por paso: `diagnostico.py` (estados, percentiles,
  tendencias y explicaciones verificadas), `semaforo.py` (la luz y su regla), `historia.py`,
  `prueba.py`, `informe.py` (solo presenta hechos, no calcula), `activar.py` (orquestador único).
- `src/acueducto/ingest/` — descargas limpias: `fred.py`, `cot.py` (CFTC), `prices.py`.
- `data/raw/` — COT de la CFTC (S&P 500 Consolidated), precios de los activos configurados
  (`config/assets.yml`) y descargas limpias (FRED por serie).
- `data/processed/` — panel semanal point-in-time, diagnóstico, historia, prueba y ficha del semáforo.
- `testigos/` — panel viejo (`weekly_panel.parquet`) usado solo para verificación cruzada; el resto
  del material PHI/Cazador quedó en `archivo/testigos_phi/`.
- `archivo/` — documentación histórica del proyecto anterior (auditorías, contratos, READMEs).
- `outputs/` — informes y reportes de cobertura/verificación.

## Panel semanal (`data/processed/weekly_panel.parquet`)

Cada fila = un viernes (known_date, índice). Calendario COT: observado martes,
publicado viernes 3:30 PM ET, operable el siguiente día bursátil. Unidades:
niveles de la Fed y bancos en **millones de USD** (RRP y TOTLL convertidos);
tasas en porcentaje; NFCI índice; China con sus unidades documentadas en
`config/series.yml`. Cada serie entra con su lag de publicación real: el panel
nunca puede usar un dato que el mercado no conocía en esa fecha.

## Cómo se leen los números (reglas únicas)

- Cada indicador tiene su **percentil propio** (su posición dentro de su propia historia). El peor
  indicador del eslabón manda. El eslabón se resume en el **percentil histórico del eslabón**: ese
  peor indicador ranqueado contra los últimos 5 años (mínimo 2.5 años; desde 40 se considera zona
  sana). No confundir las dos escalas: por ejemplo, VIX puede tener percentil propio bajo y el
  eslabón MERCADOS percentil histórico alto.
- La tendencia compara el percentil del eslabón contra hace 12 semanas (umbral ±0.10).
  La explicación nombra la pieza más débil de **hoy** y la de **hace 12 semanas** (si cambió,
  se dicen las dos) y solo afirma mejoría/empeoramiento si el indicador se movió en ese sentido.
- Las cifras del **sistema completo** (alarma global) salen de la prueba de fuego. Las cifras
  de un **eslabón** (por ejemplo MERCADOS en estrés) salen de la historia condicional.
- Semáforo (regla única): roja si el mínimo del sistema está en su peor 20% o el estado global
  está en estrés/crisis; amarilla si algún eslabón entra en atención o peor, o el mínimo del
  sistema está en su zona baja; verde en el resto. Un eslabón deteriorándose que sigue SANO se
  avisa como pieza a vigilar, pero no por sí solo apaga la luz.

## Estado

- [x] Fase 1 — Fundación y cosecha
- [x] Fase 2 — Ingesta limpia (FRED + BTC/GLD + China)
- [x] Fase 3 — Panel semanal + verificación cruzada
- [x] Fase 4 — Diagnóstico por eslabones
- [x] Fase 5 — Historia condicional
- [x] Fase 6 — El informe del viernes
- [x] Fase 7 — Activación y prueba de fuego
- [x] Fase 8 — Estreno y pulido (semáforo v4 + fixes)
- [x] Fase 9 — Verdad verificable y activador único (COT automático, explicaciones auditables)

## Activación semanal

Un solo orquestador: `python -m acueducto.activar` (con `PYTHONPATH=src`) corre
en orden FRED, COT de la CFTC, precios, panel, verificación, diagnóstico,
semáforo, historia, prueba de fuego e informe. Si un paso falla, se detiene y
avisa; nunca sigue con datos viejos. Tanto el `.bat` del escritorio como la web
de Render llaman a ese mismo orquestador.

- Computador: doble clic en `D:\Desktop\Accesos ACUEDUCTO\ACTIVAR_ACUEDUCTO.bat`.
- Celular/web: abrir el link privado de Render; regenera con la misma cadena.
- Tests: `python3 -m pytest tests/ -q`.

El COT se publica los viernes 3:30 PM ET: si se activa antes de esa hora, el
último viernes disponible sigue siendo el anterior. Probado de punta a punta
en Windows (Python 3.12) y en WSL2.
