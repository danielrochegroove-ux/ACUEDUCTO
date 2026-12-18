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

- `data/raw/` — COT de la CFTC (S&P 500 Consolidated), precios y descargas limpias (FRED por serie).
- `data/processed/` — el panel semanal point-in-time (`weekly_panel.parquet`).
- `testigos/` — datos viejos contaminados del sistema anterior (PHI/Cazador), solo para verificación cruzada.
- `archivo/` — documentación histórica del proyecto anterior (auditorías, contratos, READMEs).
- `outputs/` — reportes de cobertura y verificación.

## Panel semanal (`data/processed/weekly_panel.parquet`)

Cada fila = un viernes (known_date, índice). Calendario COT: observado martes,
publicado viernes 3:30 PM ET, operable el siguiente día bursátil. Unidades:
niveles de la Fed y bancos en **millones de USD** (RRP y TOTLL convertidos);
tasas en porcentaje; NFCI índice; China con sus unidades documentadas en
`config/series.yml`. Cada serie entra con su lag de publicación real: el panel
nunca puede usar un dato que el mercado no conocía en esa fecha.

## Estado

- [x] Fase 1 — Fundación y cosecha
- [x] Fase 2 — Ingesta limpia (FRED + BTC/GLD + China)
- [x] Fase 3 — Panel semanal + verificación cruzada
- [x] Fase 4 — Diagnóstico por eslabones
- [x] Fase 5 — Historia condicional
- [x] Fase 6 — El informe del viernes
- [x] Fase 7 — Activación y prueba de fuego
- [x] Fase 8 — Estreno y pulido (semáforo v4 + fixes)

## Activación semanal

Doble clic en `D:\Desktop\Accesos ACUEDUCTO\ACTIVAR_ACUEDUCTO.bat`: descarga
COT de la CFTC, FRED y precios, construye panel, diagnostico, historia, prueba
de fuego, semáforo y abre el informe. Si una fuente falla, el proceso avisa y
no usa datos viejos. El COT se publica los viernes 3:30 PM ET: si se activa
antes de esa hora, el último viernes disponible sigue siendo el anterior.
Probado de punta a punta en Windows (Python 3.12).
