# Contrato de datos Cazador -> PHI

## Proposito

`cazador_v2` y `phi_v2` son proyectos hermanos.

`cazador_v2` puede actuar como proveedor de datos y calendarios para PHI, pero PHI no debe heredar senales, decisiones ni sesgos de inversion de Cazador.

## Frontera

- Cazador entrega datos limpios y point-in-time.
- PHI calcula regimen de tuberias financieras.
- PHI no predice SPY ni genera senales de compra/venta.
- PHI no usa scores de Cazador.

## Fuente esperada

`D:\Desktop\PHI_CAZADOR\cazador_v2\data\processed\weekly_panel.parquet`

## Columnas requeridas

- `observation_date`
- `release_date`
- `tradable_date`
- `WALCL`
- `WRESBAL`
- `RRP`
- `TGA`
- `TOTLL`
- `DRTSCILM`
- `NFCI`
- `DFF`
- `DGS10`
- `DGS2`
- `Curve_10Y2Y`
- `Reservas_chg_4w`
- `TOTLL_chg_4w`
- `CO_LevFunds_Net`
- `CO_AssetMgr_Net`
- `CO_OpenInterest`

## Uso en PHI

PHI transforma ese panel en componentes de regimen:

- liquidez Fed/reservas;
- transmision reservas/prestamos;
- credito;
- condiciones financieras;
- tasas/curva;
- posicionamiento COT no circular.

Los componentes neutralizados del Core actual siguen neutralizados aunque existan datos fuente:

- `c2_drt`
- `c3_cot_spy_same`

## Operacion semanal

El viernes, despues de actualizar Cazador, correr:

```powershell
python D:\Desktop\PHI_CAZADOR\phi_v2\scripts\build_current.py
```

Ese comando valida el panel, calcula `phi_weekly_current` y regenera el dashboard.
