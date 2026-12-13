"""Historia condicional de ACUEDUCTO.

Responde, con datos y sin adivinacion: "cuando este eslabon estuvo en este
estado, que paso despues con los activos destino?"

Reglas de honestidad:
1. Episodios, no semanas sueltas: semanas consecutivas en el mismo estado
   cuentan como UN episodio, y el resultado se mide desde la PRIMERA semana
   del episodio (el momento de la alarma).
2. Solo se usan datos conocidos en ese viernes (el diagnostico ya es
   point-in-time, y los retornos futuros estan etiquetados en el panel).
3. Siempre se compara contra la linea de base (semanas SANAS del mismo
   sujeto) para medir si el estado de veras cambia algo.
4. Es descripcion historica, no prediccion. El numero de episodios es chico
   y se reporta tal cual.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .paths import ROOT

PROCESSED_DIR = ROOT / "data" / "processed"
OUTPUTS_DIR = ROOT / "outputs"

DESTINOS = ["SPY", "QQQ", "SMH", "BTC", "GLD"]
HORIZONTES = {"20d": "4 semanas", "60d": "12 semanas", "130d": "26 semanas"}

ESTADOS_NORMALES = ["SANO", "ATENCION", "ESTRES", "CRISIS"]
ESTADOS_CHINA = ["VIENTO_FAVOR", "NEUTRO", "CONTRA"]

SUJETOS = [
    ("GLOBAL", "estado_global", ESTADOS_NORMALES, "SANO"),
    ("FUENTE", "FUENTE_estado", ESTADOS_NORMALES, "SANO"),
    ("CONDUCTOS", "CONDUCTOS_estado", ESTADOS_NORMALES, "SANO"),
    ("BANCOS", "BANCOS_estado", ESTADOS_NORMALES, "SANO"),
    ("MERCADOS", "MERCADOS_estado", ESTADOS_NORMALES, "SANO"),
    ("CHINA", "CHINA_estado", ESTADOS_CHINA, "VIENTO_FAVOR"),
]

ESTADOS_DE_ALARMA = {"ATENCION", "ESTRES", "CRISIS", "CONTRA"}


def load_datos() -> tuple[pd.DataFrame, pd.DataFrame]:
    diagnostico = pd.read_parquet(PROCESSED_DIR / "diagnostico.parquet").sort_index()
    panel = pd.read_parquet(PROCESSED_DIR / "weekly_panel.parquet").sort_index()
    return diagnostico, panel


def episodios_de(diagnostico: pd.DataFrame, columna: str, estados: set[str]) -> pd.DataFrame:
    filas = diagnostico.loc[diagnostico[columna].isin(estados), [columna]].copy()
    if filas.empty:
        return filas.assign(episodio=pd.Series(dtype=int))
    grupos: list[int] = []
    grupo = 0
    anterior_idx = None
    anterior_estado = None
    for idx, estado in zip(filas.index, filas[columna]):
        if (
            anterior_idx is not None
            and (idx - anterior_idx).days <= 7
            and estado == anterior_estado
        ):
            grupos.append(grupo)
        else:
            grupo += 1
            grupos.append(grupo)
        anterior_idx = idx
        anterior_estado = estado
    filas["episodio"] = grupos
    return filas


def inicio_de_episodios(episodios: pd.DataFrame) -> pd.DataFrame:
    return episodios.groupby("episodio").head(1)


def resumir(valores: pd.Series) -> dict:
    v = valores.dropna()
    if v.empty:
        return {
            "n_episodios": 0,
            "media": np.nan,
            "mediana": np.nan,
            "pct_negativos": np.nan,
            "p10": np.nan,
            "peor": np.nan,
            "mejor": np.nan,
        }
    return {
        "n_episodios": int(len(v)),
        "media": float(v.mean()),
        "mediana": float(v.median()),
        "pct_negativos": float((v < 0).mean()),
        "p10": float(v.quantile(0.10)),
        "peor": float(v.min()),
        "mejor": float(v.max()),
    }


def retornos_por_estado(
    diagnostico: pd.DataFrame, panel: pd.DataFrame, sujeto: str, columna: str, estados: list[str]
) -> pd.DataFrame:
    filas = []
    for estado in estados:
        episodios = episodios_de(diagnostico, columna, {estado})
        n_semanas = len(episodios)
        inicios = inicio_de_episodios(episodios)
        for activo in DESTINOS:
            for horizonte in HORIZONTES:
                columna_fwd = f"fwd_{horizonte}_{activo}"
                if columna_fwd not in panel.columns:
                    continue
                valores = panel.loc[inicios.index, columna_fwd]
                stats = resumir(valores)
                stats.update(
                    {
                        "sujeto": sujeto,
                        "estado": estado,
                        "activo": activo,
                        "horizonte": horizonte,
                        "n_semanas": n_semanas,
                    }
                )
                filas.append(stats)
    return pd.DataFrame(filas)


def agregar_linea_de_base(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    for sujeto, _col, _estados, base in SUJETOS:
        base_rows = out[
            (out["sujeto"] == sujeto) & (out["estado"] == base)
        ].set_index(["activo", "horizonte"])
        for activo in DESTINOS:
            for horizonte in HORIZONTES:
                clave = (activo, horizonte)
                if clave not in base_rows.index:
                    continue
                mediana_base = base_rows.loc[clave, "mediana"]
                mascara = (out["sujeto"] == sujeto) & (
                    out["activo"] == activo
                ) & (out["horizonte"] == horizonte)
                out.loc[mascara, "mediana_base"] = float(mediana_base)
                out.loc[mascara, "spread_mediana"] = (
                    out.loc[mascara, "mediana"] - float(mediana_base)
                )
    return out


def recuperacion_por_episodio(
    precios: pd.Series, inicio: pd.Timestamp
) -> tuple[float, float | None]:
    serie = precios.dropna()
    previos = serie[serie.index <= pd.Timestamp(inicio)]
    if previos.empty:
        return (np.nan, np.nan)
    base = float(previos.iloc[-1])
    futuro = serie[serie.index > pd.Timestamp(inicio)].iloc[:130]
    if futuro.empty:
        return (np.nan, np.nan)
    drawdown = float(futuro.min() / base - 1)
    recuperado = futuro[futuro >= base]
    if recuperado.empty:
        semanas = np.nan
    else:
        semanas = round((recuperado.index[0] - pd.Timestamp(inicio)).days / 7, 1)
    return drawdown, semanas


def fichas_de_recuperacion(
    diagnostico: pd.DataFrame, panel: pd.DataFrame
) -> pd.DataFrame:
    from .panel import load_prices

    precios = load_prices()
    filas = []
    for sujeto, columna, _estados, _base in SUJETOS:
        if sujeto == "CHINA":
            continue
        episodios = episodios_de(diagnostico, columna, ESTADOS_DE_ALARMA)
        inicios = inicio_de_episodios(episodios)
        for activo in DESTINOS:
            if activo not in precios.columns:
                continue
            serie = precios[activo]
            dds = []
            semanas = []
            for inicio in inicios.index:
                dd, rec = recuperacion_por_episodio(serie, inicio)
                dds.append(dd)
                semanas.append(rec)
            dds = pd.Series(dds, dtype=float).dropna()
            semanas = pd.Series(semanas, dtype=float).dropna()
            filas.append(
                {
                    "sujeto": sujeto,
                    "activo": activo,
                    "n_episodios": len(dds),
                    "dd_mediana_26s": float(dds.median()) if len(dds) else np.nan,
                    "dd_peor_26s": float(dds.min()) if len(dds) else np.nan,
                    "pct_episodios_dd_gt_5pct": float((dds < -0.05).mean()) if len(dds) else np.nan,
                    "recup_mediana_semanas": float(semanas.median()) if len(semanas) else np.nan,
                    "pct_recuperados_en_26s": float((semanas <= 26).mean()) if len(semanas) else np.nan,
                }
            )
    return pd.DataFrame(filas)


def retornos_de_mejora(
    diagnostico: pd.DataFrame, panel: pd.DataFrame
) -> pd.DataFrame:
    salida = diagnostico["estado_global"].copy()
    siguiente = salida.shift(-1)
    transicion = (
        salida.isin({"ESTRES", "CRISIS"})
        & siguiente.isin({"SANO", "ATENCION"})
    )
    fechas = diagnostico.index[transicion]
    filas = []
    for activo in DESTINOS:
        for horizonte in HORIZONTES:
            columna_fwd = f"fwd_{horizonte}_{activo}"
            if columna_fwd not in panel.columns:
                continue
            valores = panel.loc[fechas, columna_fwd]
            stats = resumir(valores)
            stats.update(
                {
                    "sujeto": "MEJORA",
                    "estado": "MEJORA",
                    "activo": activo,
                    "horizonte": horizonte,
                    "n_semanas": len(fechas),
                }
            )
            filas.append(stats)
    return pd.DataFrame(filas)


def construir_historia() -> pd.DataFrame:
    diagnostico, panel = load_datos()
    partes = []
    for sujeto, columna, estados, _base in SUJETOS:
        partes.append(
            retornos_por_estado(diagnostico, panel, sujeto, columna, estados)
        )
    partes.append(retornos_de_mejora(diagnostico, panel))
    frame = pd.concat(partes, ignore_index=True)
    frame = agregar_linea_de_base(frame)
    return frame


def write_historia(historia: pd.DataFrame) -> tuple[Path, Path]:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    parquet_path = PROCESSED_DIR / "historia_condicional.parquet"
    csv_path = PROCESSED_DIR / "historia_condicional.csv"
    historia.to_parquet(parquet_path)
    historia.to_csv(csv_path, index=False)
    return parquet_path, csv_path


def write_reporte(historia: pd.DataFrame, recuperacion: pd.DataFrame) -> Path:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    lineas = ["# ACUEDUCTO — historia condicional", ""]
    lineas.append(
        "Qué pasó históricamente después de cada estado. Episodios (semanas "
        "consecutivas en el mismo estado cuentan como uno). Retornos desde la "
        "primera semana del episodio. NO es predicción: es contexto medido."
    )
    lineas.append("")
    for activo in DESTINOS:
        lineas.append(f"## {activo} — retorno mediano 12 semanas por estado")
        lineas.append("")
        lineas.append(
            "| Sujeto | SANO base | ATENCION | ESTRES | CRISIS | CONTRA | MEJORA |"
        )
        lineas.append("|---|---:|---:|---:|---:|---:|---:|")
        por_sujeto = historia[
            (historia["activo"] == activo) & (historia["horizonte"] == "60d")
        ].pivot_table(
            index="sujeto", columns="estado", values="mediana", aggfunc="first"
        )
        for sujeto, _col, _estados, _base in SUJETOS:
            fila = [sujeto]
            for estado in ["SANO", "ATENCION", "ESTRES", "CRISIS", "CONTRA", "MEJORA"]:
                valor = por_sujeto.loc[sujeto, estado] if estado in por_sujeto.columns else np.nan
                if pd.isna(valor):
                    fila.append("—")
                else:
                    fila.append(f"{valor:+.1%}")
            lineas.append("| " + " | ".join(fila) + " |")
        lineas.append("")
    lineas.append("## Recuperación tras episodios de alarma")
    lineas.append("")
    lineas.append(
        "| Sujeto | Activo | Episodios | DD mediana 26s | DD peor 26s | "
        "% con DD > 5% | Recup. mediana (sem) | % recuperados en 26s |"
    )
    lineas.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for fila in recuperacion.itertuples(index=False):
        lineas.append(
            f"| {fila.sujeto} | {fila.activo} | {fila.n_episodios} | "
            f"{fila.dd_mediana_26s:+.1%} | {fila.dd_peor_26s:+.1%} | "
            f"{fila.pct_episodios_dd_gt_5pct:.0%} | "
            f"{fila.recup_mediana_semanas:.0f} | {fila.pct_recuperados_en_26s:.0%} |"
        )
    lineas.append("")
    lineas.append(
        "Nota: episodios definidos con datos conocidos ese viernes. Los "
        "retornos usan cierres diarios posteriores (etiqueta forward, sin "
        "reusar información futura para definir el episodio)."
    )
    out_path = OUTPUTS_DIR / "historia_condicional.md"
    out_path.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return out_path


def main() -> None:
    diagnostico, panel = load_datos()
    historia = construir_historia()
    parquet_path, csv_path = write_historia(historia)
    recuperacion = fichas_de_recuperacion(diagnostico, panel)
    reporte = write_reporte(historia, recuperacion)
    print(f"Historia condicional: {len(historia)} filas -> {parquet_path}")
    print(f"Recuperacion: {len(recuperacion)} filas")
    print(f"Reporte -> {reporte}")


if __name__ == "__main__":
    main()
