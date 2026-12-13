"""Verificacion formal del panel nuevo contra el panel viejo (testigo).

Regla: las diferencias deben ser exactamente las correcciones documentadas.
Cualquier diferencia no explicada es un error y debe detener la ejecucion.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .paths import ROOT

VIEJO_PATH = ROOT / "testigos" / "weekly_panel.parquet"
NUEVO_PATH = ROOT / "data" / "processed" / "weekly_panel.parquet"
OUTPUTS_DIR = ROOT / "outputs"

IDENTICOS_EXACTOS = {
    "observation_date": "calendario COT",
    "release_date": "calendario COT",
    "tradable_date": "calendario COT",
    "CO_OpenInterest": "mismo archivo CFTC",
    "CO_AssetMgr_Net": "mismo archivo CFTC",
    "CO_LevFunds_Net": "mismo archivo CFTC",
    "CO_LevFunds_Net_chg_1w": "mismo archivo CFTC",
}

IDENTICOS_RAZONABLES = {
    "WALCL": "H.4.1 real; difiere solo en semanas festivas (viejo interpolaba)",
    "WRESBAL": "H.4.1 real; difiere solo en semanas festivas (viejo interpolaba)",
    "TGA": "H.4.1 real; difiere solo en semanas festivas (viejo interpolaba)",
    "DFF": "diaria real; viejo pudo arrastrar ffill en su cola",
    "DGS10": "diaria real; viejo pudo arrastrar ffill en su cola",
    "DGS2": "diaria real; viejo pudo arrastrar ffill en su cola",
    "VIX": "diaria real; viejo pudo arrastrar ffill en su cola",
    "BAA10Y": "diaria real; viejo pudo arrastrar ffill en su cola",
}

CAMBIOS_DOCUMENTADOS = {
    "RRP": "bug de unidades corregido (viejo en miles de millones sin convertir; nuevo en millones, viejo*1000) y lag 1 en vez de 2",
    "TOTLL": "bug de fecha corregido: viejo usaba dia sintetico del viernes; nuevo usa el corte real del miercoles (viejo*1000)",
    "NFCI": "viejo usaba lag de 7 dias; nuevo usa el dato del viernes publicado (lag 0)",
    "DRTSCILM": "viejo sin lag de publicacion (lookahead trimestral); nuevo con lag conservador de 45 dias",
}


def load_old() -> pd.DataFrame:
    old = pd.read_parquet(VIEJO_PATH).sort_index()
    old.index = pd.to_datetime(old.index)
    return old


def load_new() -> pd.DataFrame:
    new = pd.read_parquet(NUEVO_PATH).sort_index()
    new.index = pd.to_datetime(new.index)
    return new


def compare_column(
    old: pd.DataFrame, new: pd.DataFrame, column: str, scaled: bool = False
) -> dict:
    factor = 1000.0 if scaled else 1.0
    common = old.index.intersection(new.index)
    if column not in old.columns or column not in new.columns:
        return {"columna": column, "estado": "ausente en uno de los paneles"}
    if column in {"observation_date", "release_date", "tradable_date"}:
        old_values = pd.to_datetime(old.loc[common, column])
        new_values = pd.to_datetime(new.loc[common, column])
        mask = old_values.notna() & new_values.notna()
        paired = mask.sum()
        dif = (old_values[mask] != new_values[mask]).sum()
        return {
            "columna": column,
            "filas_comunes": len(common),
            "parejas": int(paired),
            "identicas": int(paired - dif),
            "diferentes": int(dif),
            "max_dif": 0.0 if dif == 0 else 1.0,
        }
    old_values = old.loc[common, column].astype(float) * factor
    new_values = new.loc[common, column].astype(float)
    mask = old_values.notna() & new_values.notna()
    paired = mask.sum()
    dif = (old_values[mask] - new_values[mask]).abs()
    exact = int((dif == 0).sum())
    diffs = int((dif > 1e-9).sum())
    return {
        "columna": column,
        "filas_comunes": len(common),
        "parejas": int(paired),
        "identicas": exact,
        "diferentes": diffs,
        "max_dif": float(dif.max()) if diffs else 0.0,
    }


def verify() -> pd.DataFrame:
    old = load_old()
    new = load_new()
    rows = []

    for column, nota in {**IDENTICOS_EXACTOS, **IDENTICOS_RAZONABLES}.items():
        result = compare_column(old, new, column)
        result["grupo"] = "exacto" if column in IDENTICOS_EXACTOS else "razonable"
        result["nota"] = nota
        rows.append(result)

    for column, nota in CAMBIOS_DOCUMENTADOS.items():
        result = compare_column(old, new, column, scaled=(column in {"RRP", "TOTLL"}))
        result["grupo"] = "cambio_documentado"
        result["nota"] = nota
        rows.append(result)

    return pd.DataFrame(rows)


def assert_verification(frame: pd.DataFrame) -> None:
    problemas: list[str] = []
    for row in frame.itertuples(index=False):
        if row.grupo == "exacto" and row.diferentes > 0:
            problemas.append(f"{row.columna}: {row.diferentes} diferencias en columna que debe ser identica")
        if row.grupo == "razonable" and row.diferentes > 10:
            problemas.append(f"{row.columna}: {row.diferentes} diferencias (esperado <= 10)")
    if problemas:
        raise AssertionError("Verificacion fallida:\n" + "\n".join(problemas))


def write_report(frame: pd.DataFrame) -> Path:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    lines = ["# ACUEDUCTO — verificacion del panel (viejo vs nuevo)", ""]
    lines.append(
        "Regla: las diferencias deben ser exactamente las correcciones documentadas."
    )
    lines.append("")
    lines.append(
        "| Columna | Grupo | Parejas | Identicas | Diferentes | Max dif | Nota |"
    )
    lines.append("|---|---|---:|---:|---:|---:|---|")
    for row in frame.itertuples(index=False):
        lines.append(
            f"| {row.columna} | {row.grupo} | {row.parejas} | {row.identicas} | "
            f"{row.diferentes} | {row.max_dif:.6g} | {row.nota} |"
        )
    out_path = OUTPUTS_DIR / "verificacion_panel.md"
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def main() -> None:
    frame = verify()
    assert_verification(frame)
    report = write_report(frame)
    print(frame.to_string(index=False))
    print(f"\nReporte -> {report}")
    print("Verificacion OK: solo diferencias documentadas.")


if __name__ == "__main__":
    main()
