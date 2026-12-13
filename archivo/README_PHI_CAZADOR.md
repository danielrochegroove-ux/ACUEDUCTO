# PHI + Cazador

Carpeta operativa de los dos proyectos hermanos.

- `cazador_v2`: herramienta de inversion. Actualiza COT/precios y genera su dashboard de decision.
- `phi_v2`: lectura de regimen de tuberias financieras. Usa el panel limpio de Cazador como proveedor de datos, pero no usa sus scores ni senales.

## Activacion normal

Usar el archivo del Desktop:

```bat
D:\Desktop\ACTIVAR_PHI_CAZADOR.bat
```

Ese activador:

1. refresca COT/precios de Cazador;
2. abre `cazador_v2\outputs\decision_dashboard.html`;
3. descarga FRED en vivo desde la fuente oficial;
4. reconstruye `cazador_v2\data\processed\weekly_panel.parquet`;
5. reconstruye PHI con ese panel actualizado;
6. abre `phi_v2\outputs\dashboard.html`.

Si COT, FRED o el panel semanal fallan, el activador muestra advertencia. Para operacion real no hay respaldo silencioso con datos viejos.

FRED se toma de fuente oficial viva. Si `fred.stlouisfed.org` no responde desde la maquina, configurar la variable de entorno `FRED_API_KEY` para usar la API oficial de FRED. Sin fuente oficial disponible, el proceso debe fallar.

El panel semanal acepta la publicacion COT del viernes aunque el precio del lunes siguiente todavia no exista. En ese caso marca como `tradable_date` el siguiente dia habil, para que PHI pueda actualizarse el viernes por la tarde.
