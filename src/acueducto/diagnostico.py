"""Diagnóstico por eslabones de ACUEDUCTO.

Reglas de diseño:
1. Sin número mágico: no hay promedio global ponderado.
2. El peor indicador manda: el estado de un eslabón es el estado de su
   indicador más estresado. Un caño roto no se puede esconder detrás de
   caños sanos.
3. Auto-calibración: cada indicador se lee por su percentil dentro de su
   propia historia (ventana expandente, mínimo 3 años). Sin umbrales
   inventados a mano.
4. Estados: SANO / ATENCION / ESTRES / CRISIS, según el percentil de salud:
   >= 0.40 sano, >= 0.25 atención, >= 0.10 estrés, < 0.10 crisis.
5. China es satélite: viento a favor / neutro / en contra, aparte.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .paths import ROOT

PROCESSED_DIR = ROOT / "data" / "processed"
MIN_SEMANAS_CALIBRACION = 156
VENTANA_PERCENTIL = 260
MIN_PERCENTIL = 130

LINK_ORDEN = ["FUENTE", "CONDUCTOS", "BANCOS", "MERCADOS"]

INDICADORES = {
    "FUENTE_liquidez": ("FUENTE", "bajo_malo", "Salida de liquidez neta (4 semanas)"),
    "FUENTE_transmision": ("FUENTE", "bajo_malo", "Llegada a reservas bancarias"),
    "FUENTE_tga": ("FUENTE", "alto_malo", "Drenaje del Tesoro (TGA)"),
    "CONDUCTOS_dff": ("CONDUCTOS", "alto_malo", "Dirección de la Fed (26 semanas)"),
    "CONDUCTOS_curva": ("CONDUCTOS", "bajo_malo", "Curva de tasas 10y-2y"),
    "CONDUCTOS_spread": ("CONDUCTOS", "alto_malo", "Spread de crédito BAA"),
    "BANCOS_corr": ("BANCOS", "bajo_malo", "Sincronía reservas-préstamos (52 semanas)"),
    "BANCOS_dessincronia": ("BANCOS", "alto_malo", "Desincronización reservas-préstamos (8 semanas)"),
    "BANCOS_prestamos": ("BANCOS", "bajo_malo", "Crecimiento de préstamos (4 semanas)"),
    "BANCOS_sloos": ("BANCOS", "alto_malo", "Bancos endureciendo crédito (SLOOS)"),
    "MERCADOS_nfci": ("MERCADOS", "alto_malo", "Condiciones financieras (NFCI)"),
    "MERCADOS_nfci_vel": ("MERCADOS", "alto_malo", "Tensión financiera subiendo (8 semanas)"),
    "MERCADOS_vix": ("MERCADOS", "alto_malo", "Volatilidad (VIX)"),
    "MERCADOS_cot": ("MERCADOS", "bajo_malo", "Posicionamiento institucional (4 semanas)"),
    "CHINA_credito": ("CHINA", "bajo_malo", "Crédito chino (cambio anual)"),
    "CHINA_reservas": ("CHINA", "bajo_malo", "Reservas de China (cambio anual)"),
    "CHINA_yuan": ("CHINA", "alto_malo", "Yuan (26 semanas)"),
    "CHINA_inmob": ("CHINA", "bajo_malo", "Inmobiliario chino (cambio anual)"),
}


def pct_a_estado(pct: float) -> str | float:
    if pd.isna(pct):
        return np.nan
    if pct < 0.10:
        return "CRISIS"
    if pct < 0.25:
        return "ESTRES"
    if pct < 0.40:
        return "ATENCION"
    return "SANO"


def build_indicadores(panel: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=panel.index)
    liquidez = panel["WALCL"] - panel["RRP"] - panel["TGA"]
    out["FUENTE_liquidez"] = liquidez.diff(4)
    out["FUENTE_transmision"] = panel["WRESBAL"] / liquidez.replace(0, np.nan)
    out["FUENTE_tga"] = panel["TGA_chg_4w"]
    out["CONDUCTOS_dff"] = panel["DFF"].diff(26)
    out["CONDUCTOS_curva"] = panel["Curve_10Y2Y"]
    out["CONDUCTOS_spread"] = panel["BAA10Y"]
    out["BANCOS_corr"] = panel["Reservas_chg_4w"].rolling(52, min_periods=52).corr(
        panel["TOTLL_chg_4w"]
    )
    out["BANCOS_dessincronia"] = out["BANCOS_corr"].shift(8) - out["BANCOS_corr"]
    out["BANCOS_prestamos"] = panel["TOTLL_chg_4w"]
    out["BANCOS_sloos"] = panel["DRTSCILM"]
    out["MERCADOS_nfci"] = panel["NFCI"]
    out["MERCADOS_nfci_vel"] = panel["NFCI"].diff(8)
    out["MERCADOS_vix"] = panel["VIX"]
    out["MERCADOS_cot"] = panel["CO_LevFunds_Net"].diff(4)
    out["CHINA_credito"] = panel["CN_CreditoPIB"].diff(52)
    out["CHINA_reservas"] = panel["CN_Reservas"].diff(52)
    out["CHINA_yuan"] = panel["CN_Yuan"].diff(26)
    out["CHINA_inmob"] = panel["CN_Inmob"].diff(52)
    return out


def pct_salud(indicadores: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=indicadores.index)
    for columna in INDICADORES:
        pct = indicadores[columna].expanding(min_periods=MIN_SEMANAS_CALIBRACION).rank(pct=True)
        out[columna] = pct
    return out


def pct_bueno(indicador: str, pct_col: pd.Series) -> pd.Series:
    _link, polaridad, _nombre = INDICADORES[indicador]
    if polaridad == "alto_malo":
        return 1.0 - pct_col
    return pct_col


def pct_eslabon(pcts_buenos: pd.DataFrame, eslabon: str) -> pd.Series:
    columnas = [f"{c}_pct" for c in INDICADORES if INDICADORES[c][0] == eslabon]
    minimo = pcts_buenos[columnas].min(axis=1)
    return minimo.rolling(VENTANA_PERCENTIL, min_periods=MIN_PERCENTIL).rank(pct=True)


def tendencia_de_eslabon(pct_peor: pd.Series) -> pd.Series:
    cambio = pct_peor - pct_peor.shift(12)
    return np.select(
        [cambio <= -0.10, cambio >= 0.10],
        ["deteriorando", "mejorando"],
        default="estable",
    )


def china_estado_desde_pct(pct: float) -> str | float:
    if pd.isna(pct):
        return np.nan
    if pct < 0.25:
        return "CONTRA"
    if pct < 0.50:
        return "NEUTRO"
    return "VIENTO_FAVOR"


def indicador_peor_de(pcts_buenos: pd.DataFrame, eslabon: str) -> pd.Series:
    columnas = [f"{c}_pct" for c in INDICADORES if INDICADORES[c][0] == eslabon]
    sub = pcts_buenos[columnas]
    ids = sub.apply(lambda row: row.idxmin() if row.notna().any() else np.nan, axis=1)
    return ids.map(lambda c: INDICADORES[str(c).removesuffix("_pct")][2] if pd.notna(c) else np.nan)


def calcular_diagnostico(panel: pd.DataFrame) -> pd.DataFrame:
    indicadores = build_indicadores(panel)
    pct_cols = pct_salud(indicadores)

    out = pd.DataFrame(index=panel.index)

    for indicador in INDICADORES:
        out[f"{indicador}_pct"] = pct_bueno(indicador, pct_cols[indicador])

    for eslabon in LINK_ORDEN:
        out[f"{eslabon}_pct"] = pct_eslabon(out, eslabon)
        out[f"{eslabon}_estado"] = out[f"{eslabon}_pct"].apply(pct_a_estado)
        out[f"{eslabon}_peor"] = indicador_peor_de(out, eslabon)
        out[f"{eslabon}_tendencia"] = tendencia_de_eslabon(out[f"{eslabon}_pct"])

    pct_columnas = [f"{eslabon}_pct" for eslabon in LINK_ORDEN]
    out["pct_global_stat"] = out[pct_columnas].min(axis=1)
    out["pct_global"] = (
        out["pct_global_stat"]
        .rolling(VENTANA_PERCENTIL, min_periods=MIN_PERCENTIL)
        .rank(pct=True)
    )
    out["estado_global"] = out["pct_global"].apply(pct_a_estado)
    ids_debiles = out[pct_columnas].apply(
        lambda row: row.idxmin() if row.notna().any() else np.nan, axis=1
    )
    out["eslabon_debil"] = ids_debiles.map(
        lambda c: str(c).removesuffix("_pct") if pd.notna(c) else np.nan
    )

    out["CHINA_pct"] = pct_eslabon(out, "CHINA")
    out["CHINA_estado"] = out["CHINA_pct"].apply(china_estado_desde_pct)
    out["CHINA_peor"] = indicador_peor_de(out, "CHINA")

    semanas = []
    contador = 0
    anterior = None
    for fecha in out.index:
        estado = out.loc[fecha, "estado_global"]
        if estado is not None and pd.notna(estado) and str(estado) == str(anterior):
            contador += 1
        else:
            contador = 1
            anterior = estado
        semanas.append(contador)
    out["semanas_en_estado"] = semanas

    return out


def write_diagnostico(diagnostico: pd.DataFrame) -> tuple[Path, Path]:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    parquet_path = PROCESSED_DIR / "diagnostico.parquet"
    csv_path = PROCESSED_DIR / "diagnostico.csv"
    diagnostico.to_parquet(parquet_path)
    diagnostico.to_csv(csv_path)
    return parquet_path, csv_path


def resumen_actual(diagnostico: pd.DataFrame) -> str:
    ultimo = diagnostico.iloc[-1]
    fecha = diagnostico.index[-1].date()
    lineas = [f"DIAGNOSTICO ACUEDUCTO — {fecha}"]
    for eslabon in LINK_ORDEN:
        estado = ultimo[f"{eslabon}_estado"]
        peor = ultimo[f"{eslabon}_peor"]
        pct = ultimo[f"{eslabon}_pct"]
        tendencia = ultimo[f"{eslabon}_tendencia"]
        lineas.append(
            f"  {eslabon:<10} {str(estado):<10} ({tendencia}) — por: {peor} [salud {pct:.0%}]"
        )
    lineas.append(
        f"  CHINA       {str(ultimo['CHINA_estado']):<10} — por: {ultimo['CHINA_peor']}"
    )
    lineas.append(
        f"TITULAR: {ultimo['estado_global']} — eslabón más débil: {ultimo['eslabon_debil']} "
        f"(semana {int(ultimo['semanas_en_estado'])} en este estado)"
    )
    return "\n".join(lineas)


def main() -> None:
    from .panel import build_weekly_panel

    panel = build_weekly_panel()
    diagnostico = calcular_diagnostico(panel)
    parquet_path, csv_path = write_diagnostico(diagnostico)
    print(f"Diagnostico: {len(diagnostico)} semanas -> {parquet_path}")
    print()
    print(resumen_actual(diagnostico))


if __name__ == "__main__":
    main()
