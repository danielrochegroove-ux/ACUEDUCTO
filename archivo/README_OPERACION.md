# PHI v2 - Operacion semanal

## Objetivo

Mostrar cada viernes la lectura actual de las tuberias financieras usando la metodologia PHI v2 Core Final.

## Comando de viernes

Primero debe estar actualizado el panel proveedor:

`D:\Desktop\PHI_CAZADOR\cazador_v2\data\processed\weekly_panel.parquet`

La forma normal es usar el activador del Desktop:

```bat
D:\Desktop\ACTIVAR_PHI_CAZADOR.bat
```

Ese activador actualiza COT/precios, descarga FRED en vivo, reconstruye el panel semanal y despues corre PHI.

Para correr solo PHI contra el panel ya actualizado:

```powershell
python D:\Desktop\PHI_CAZADOR\phi_v2\scripts\build_current.py
```

El comando:

- construye `data/processed/phi_weekly_current.parquet`;
- construye `data/processed/phi_weekly_current.csv`;
- regenera `outputs/dashboard.html`;
- imprime fecha, PHI, estado, tendencia y capa debil.

## Fuentes de verdad

- Proveedor de datos: `D:\Desktop\PHI_CAZADOR\cazador_v2\data\processed\weekly_panel.parquet`
- Receta/metodologia congelada: `data/processed/phi_weekly_core_final.parquet`
- Snapshot vivo semanal: `data/processed/phi_weekly_current.parquet`
- Dashboard operativo: `outputs/dashboard.html`

## Lectura correcta

PHI no es predictor de SPY ni senal mecanica de compra/venta. PHI es contexto de regimen:

- estado de tuberias financieras;
- tendencia 4/12/26 semanas;
- capa mas debil;
- composicion de componentes activos, amortiguados y neutralizados.

## Archivo historico

El material de investigacion, laboratorios, reportes antiguos y variantes historicas fue eliminado de la carpeta operativa.

La frontera de datos con Cazador esta documentada en `CONTRATO_DATOS_CAZADOR_PHI.md`.
