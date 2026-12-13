@echo off
setlocal

set "ROOT=%~dp0PHI_CAZADOR"
set "CAZADOR=%ROOT%\cazador_v2"
set "PHI=%ROOT%\phi_v2"
set "FINAL_EXIT=0"

echo ================================================
echo PHI + Cazador
echo Activacion operativa
echo ================================================
echo.

if not exist "%CAZADOR%" (
    echo ERROR: no existe "%CAZADOR%".
    pause
    exit /b 1
)

if not exist "%PHI%" (
    echo ERROR: no existe "%PHI%".
    pause
    exit /b 1
)

echo [1/3] Cazador: refrescando COT/precios y dashboard...
pushd "%CAZADOR%"
if not exist outputs mkdir outputs
python src\decision_dashboard.py --refresh > outputs\decision_dashboard_run.log 2>&1
set "CAZADOR_EXIT=%ERRORLEVEL%"
type outputs\decision_dashboard_run.log
echo.

if exist outputs\decision_dashboard.html (
    start "" "%CD%\outputs\decision_dashboard.html"
) else (
    echo ERROR: no se creo outputs\decision_dashboard.html.
    set "FINAL_EXIT=1"
)

if not "%CAZADOR_EXIT%"=="0" (
    echo ADVERTENCIA: Cazador fallo o quedo incompleto. Revisa el log antes de operar.
    set "FINAL_EXIT=1"
)

echo.
echo [2/3] Cazador: reconstruyendo FRED diario y panel semanal...
python src\ingestion_fred.py > outputs\fred_ingestion_run.log 2>&1
set "FRED_EXIT=%ERRORLEVEL%"
type outputs\fred_ingestion_run.log
echo.

if not "%FRED_EXIT%"=="0" (
    echo ERROR: FRED no se pudo reconstruir desde fuente oficial viva.
    echo No se corre PHI para evitar lectura con datos viejos.
    set "FINAL_EXIT=1"
    popd
    goto FIN
)

python src\calendar.py > outputs\weekly_panel_run.log 2>&1
set "PANEL_EXIT=%ERRORLEVEL%"
type outputs\weekly_panel_run.log
echo.

if not exist data\processed\weekly_panel.parquet (
    echo ERROR: no existe data\processed\weekly_panel.parquet.
    set "FINAL_EXIT=1"
    popd
    goto FIN
)

if not "%PANEL_EXIT%"=="0" (
    echo ERROR: el panel semanal fallo o quedo incompleto.
    echo No se corre PHI para evitar lectura con datos viejos.
    set "FINAL_EXIT=1"
    popd
    goto FIN
)
popd

echo.
echo [3/3] PHI: reconstruyendo lectura de regimen...
pushd "%PHI%"
python scripts\build_current.py
set "PHI_EXIT=%ERRORLEVEL%"
echo.

if exist outputs\dashboard.html (
    start "" "%CD%\outputs\dashboard.html"
) else (
    echo ERROR: no se creo outputs\dashboard.html.
    set "FINAL_EXIT=1"
)

if not "%PHI_EXIT%"=="0" (
    echo ADVERTENCIA: PHI fallo o quedo incompleto. No uses la lectura hasta corregirlo.
    set "FINAL_EXIT=1"
)
popd

:FIN
echo.
if "%FINAL_EXIT%"=="0" (
    echo Listo: Cazador y PHI quedaron activados.
) else (
    echo Termino con advertencias. Revisa los mensajes anteriores.
)
echo.
pause
exit /b %FINAL_EXIT%
