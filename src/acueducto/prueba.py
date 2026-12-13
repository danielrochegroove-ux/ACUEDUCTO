"""Prueba de fuego de ACUEDUCTO.

Mide, sobre los 16 anios de historia, si las alarmas del sistema precedieron
de verdad las caidas de los activos destino. Nada de opiniones: solo conteos.

Alarmas probadas (definidas con datos conocidos ese viernes):
- ALARMA_ESTRES:    estado global ESTRES o CRISIS.
- ALARMA_ATENCION:  estado global ATENCION, ESTRES o CRISIS.
- ALARMA_DETERIORO: alarma de atencion + tendencia global deteriorando.

Para cada alarma: retornos futuros de SPY/QQQ/SMH/BTC/GLD a 20/60/130 dias,
comparados contra la linea de base (semanas SANAS). Tambien la consistencia
por sub-periodos (2018-2020, 2021-2023, 2024-2026) y el tiempo que tarda la
caida en llegar despues de la alarma.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from . import historia as hs
from .paths import ROOT

PROCESSED_DIR = ROOT / "data" / "processed"
OUTPUTS_DIR = ROOT / "outputs"

DESTINOS = ["SPY", "QQQ", "SMH", "BTC", "GLD"]
HORIZONTES = ["20d", "60d", "130d"]
PERIODOS = [
    ("2018-2020", "2018-01-01", "2020-12-31"),
    ("2021-2023", "2021-01-01", "2023-12-31"),
    ("2024-2026", "2024-01-01", "2026-12-31"),
]

ESTADOS_ALARMA = {"ATENCION", "ESTRES", "CRISIS"}


def tendencia_global(diagnostico: pd.DataFrame) -> pd.Series:
    cambio = diagnostico["pct_global"] - diagnostico["pct_global"].shift(12)
    return np.select(
        [cambio <= -0.10, cambio >= 0.10],
        ["deteriorando", "mejorando"],
        default="estable",
    )


def marco_de_alarmas(diagnostico: pd.DataFrame) -> pd.DataFrame:
    out = diagnostico[["estado_global"]].copy()
    out["tendencia_global"] = tendencia_global(diagnostico)
    estado = out["estado_global"]
    out["ALARMA_ESTRES"] = estado.isin({"ESTRES", "CRISIS"})
    out["ALARMA_ATENCION"] = estado.isin(ESTADOS_ALARMA)
    out["ALARMA_DETERIORO"] = out["ALARMA_ATENCION"] & (
        out["tendencia_global"] == "deteriorando"
    )
    return out


def episodios_de_alarma(marco: pd.DataFrame, alarma: str) -> pd.DataFrame:
    filtrado = marco.loc[marco[alarma], [alarma]].copy()
    filtrado["estado_para_episodio"] = "ALERTA"
    return hs.episodios_de(
        pd.DataFrame({"estado_global": ["ALERTA"] * len(filtrado)}, index=filtrado.index),
        "estado_global",
        {"ALERTA"},
    )


def estadisticas_alarma(
    marco: pd.DataFrame, panel: pd.DataFrame, alarma: str
) -> pd.DataFrame:
    episodios = episodios_de_alarma(marco, alarma)
    inicios = hs.inicio_de_episodios(episodios)
    filas = []
    for activo in DESTINOS:
        for horizonte in HORIZONTES:
            columna = f"fwd_{horizonte}_{activo}"
            if columna not in panel.columns:
                continue
            stats = hs.resumir(panel.loc[inicios.index, columna])
            stats.update(
                {"alarma": alarma, "activo": activo, "horizonte": horizonte}
            )
            filas.append(stats)
    return pd.DataFrame(filas)


def estadisticas_base(marco: pd.DataFrame, panel: pd.DataFrame) -> pd.DataFrame:
    sanas = marco.loc[marco["estado_global"] == "SANO"].copy()
    sanas["estado_para_episodio"] = "SANO"
    episodios = hs.episodios_de(
        pd.DataFrame({"estado_global": ["SANO"] * len(sanas)}, index=sanas.index),
        "estado_global",
        {"SANO"},
    )
    inicios = hs.inicio_de_episodios(episodios)
    filas = []
    for activo in DESTINOS:
        for horizonte in HORIZONTES:
            columna = f"fwd_{horizonte}_{activo}"
            if columna not in panel.columns:
                continue
            stats = hs.resumir(panel.loc[inicios.index, columna])
            stats.update({"activo": activo, "horizonte": horizonte})
            filas.append(stats)
    return pd.DataFrame(filas).rename(columns={"mediana": "mediana_sana", "pct_negativos": "pct_neg_sana"})


def consistencia_por_periodo(
    marco: pd.DataFrame, panel: pd.DataFrame, alarma: str, activo: str = "SPY", horizonte: str = "60d"
) -> pd.DataFrame:
    columna = f"fwd_{horizonte}_{activo}"
    filas = []
    for nombre, desde, hasta in PERIODOS:
        rango = marco.loc[desde:hasta].copy()
        rango = rango[rango.index >= pd.Timestamp(desde)]
        rango = rango[rango.index <= pd.Timestamp(hasta)]
        episodios = episodios_de_alarma(rango, alarma)
        inicios = hs.inicio_de_episodios(episodios)
        valores = panel.loc[inicios.index, columna]
        stats = hs.resumir(valores)
        filas.append(
            {
                "alarma": alarma,
                "activo": activo,
                "horizonte": horizonte,
                "periodo": nombre,
                "n_episodios": stats["n_episodios"],
                "mediana": stats["mediana"],
                "pct_negativos": stats["pct_negativos"],
            }
        )
    return pd.DataFrame(filas)


def tiempo_hasta_la_caida(
    marco: pd.DataFrame, panel: pd.DataFrame, alarma: str, activo: str = "SPY"
) -> pd.DataFrame:
    from .panel import load_prices

    precios = load_prices()[activo].dropna()
    episodios = episodios_de_alarma(marco, alarma)
    inicios = hs.inicio_de_episodios(episodios)
    filas = []
    for inicio in inicios.index:
        dd, _rec = hs.recuperacion_por_episodio(precios, inicio)
        if np.isnan(dd):
            continue
        futuro = precios[precios.index > pd.Timestamp(inicio)].iloc[:130]
        if futuro.empty:
            continue
        dias_al_minimo = int((futuro.idxmin() - pd.Timestamp(inicio)).days)
        filas.append(
            {"inicio": inicio, "dias_al_minimo": dias_al_minimo, "dd_26s": dd}
        )
    if not filas:
        return pd.DataFrame()
    frame = pd.DataFrame(filas)
    return pd.DataFrame(
        [
            {
                "alarma": alarma,
                "activo": activo,
                "n_episodios": len(frame),
                "semanas_medianas_hasta_el_minimo": float(frame["dias_al_minimo"].median() / 7),
                "pct_minimo_despues_de_2_semanas": float((frame["dias_al_minimo"] > 14).mean()),
                "dd_mediana_26s": float(frame["dd_26s"].median()),
            }
        ]
    )


def situaciones_como_hoy(marco: pd.DataFrame, panel: pd.DataFrame) -> pd.DataFrame:
    marco = marco.dropna(subset=["estado_global", "tendencia_global"])
    marco = marco[marco["estado_global"].isin(["SANO", "ATENCION", "ESTRES", "CRISIS"])]
    filas = []
    for (estado, tendencia), grupo in marco.groupby(["estado_global", "tendencia_global"]):
        episodios = hs.episodios_de(
            pd.DataFrame({"estado_global": grupo["estado_global"]}, index=grupo.index),
            "estado_global",
            {estado},
        )
        inicios = hs.inicio_de_episodios(episodios)
        for activo in DESTINOS:
            for horizonte in HORIZONTES:
                columna = f"fwd_{horizonte}_{activo}"
                if columna not in panel.columns:
                    continue
                stats = hs.resumir(panel.loc[inicios.index, columna])
                filas.append(
                    {
                        "estado_global": estado,
                        "tendencia_global": tendencia,
                        "activo": activo,
                        "horizonte": horizonte,
                        **stats,
                    }
                )
    return pd.DataFrame(filas)


def construir_prueba() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    diagnostico, panel = hs.load_datos()
    marco = marco_de_alarmas(diagnostico)

    partes = [estadisticas_alarma(marco, panel, alarma) for alarma in
              ["ALARMA_ESTRES", "ALARMA_ATENCION", "ALARMA_DETERIORO"]]
    prueba = pd.concat(partes, ignore_index=True)
    base = estadisticas_base(marco, panel)
    prueba = prueba.merge(
        base[["activo", "horizonte", "mediana_sana", "pct_neg_sana"]],
        on=["activo", "horizonte"],
        how="left",
    )
    prueba["spread_vs_sano"] = prueba["mediana"] - prueba["mediana_sana"]
    prueba["valor_pct_neg"] = prueba["pct_negativos"] - prueba["pct_neg_sana"]

    periodos = pd.concat(
        [consistencia_por_periodo(marco, panel, alarma) for alarma in
         ["ALARMA_ESTRES", "ALARMA_ATENCION", "ALARMA_DETERIORO"]],
        ignore_index=True,
    )
    tiempos = pd.concat(
        [tiempo_hasta_la_caida(marco, panel, alarma) for alarma in
         ["ALARMA_ESTRES", "ALARMA_ATENCION", "ALARMA_DETERIORO"]],
        ignore_index=True,
    )
    return prueba, periodos, tiempos


def write_prueba(
    prueba: pd.DataFrame, periodos: pd.DataFrame, tiempos: pd.DataFrame
) -> tuple[Path, Path, Path]:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    p1 = PROCESSED_DIR / "prueba_fuego.parquet"
    p2 = PROCESSED_DIR / "prueba_periodos.parquet"
    p3 = PROCESSED_DIR / "prueba_tiempos.parquet"
    prueba.to_parquet(p1)
    periodos.to_parquet(p2)
    tiempos.to_parquet(p3)
    return p1, p2, p3


def write_reporte(prueba: pd.DataFrame, periodos: pd.DataFrame, tiempos: pd.DataFrame) -> Path:
    lineas = ["# ACUEDUCTO — prueba de fuego", ""]
    lineas.append(
        "Retornos futuros de SPY/QQQ/SMH/BTC/GLD según la alarma activa ese "
        "viernes (episodios, desde la primera semana de la alarma). Línea de "
        "base: semanas SANAS. Esto es historia medida, no predicción."
    )
    lineas.append("")
    lineas.append("## SPY a 12 semanas (60d)")
    lineas.append("")
    lineas.append(
        "| Alarma | Episodios | Mediana | % negativos | Base sana mediana | "
        "Base sana % neg | Diferencia vs sano |"
    )
    lineas.append("|---|---:|---:|---:|---:|---:|---:|")
    for fila in prueba[(prueba["activo"] == "SPY") & (prueba["horizonte"] == "60d")].itertuples(index=False):
        lineas.append(
            f"| {fila.alarma} | {fila.n_episodios} | {fila.mediana:+.1%} | "
            f"{fila.pct_negativos:.0%} | {fila.mediana_sana:+.1%} | "
            f"{fila.pct_neg_sana:.0%} | {fila.spread_vs_sano:+.1%} |"
        )
    lineas.append("")
    lineas.append("## Todos los activos a 12 semanas (alarma de atención)")
    lineas.append("")
    lineas.append(
        "| Activo | Episodios | Mediana | % negativos | Base sana mediana | Diferencia |"
    )
    lineas.append("|---|---:|---:|---:|---:|---:|")
    for fila in prueba[(prueba["alarma"] == "ALARMA_ATENCION") & (prueba["horizonte"] == "60d")].itertuples(index=False):
        lineas.append(
            f"| {fila.activo} | {fila.n_episodios} | {fila.mediana:+.1%} | "
            f"{fila.pct_negativos:.0%} | {fila.mediana_sana:+.1%} | {fila.spread_vs_sano:+.1%} |"
        )
    lineas.append("")
    lineas.append("## Consistencia por periodos (SPY 12 semanas, % negativos)")
    lineas.append("")
    alarmas = ["ALARMA_ESTRES", "ALARMA_ATENCION", "ALARMA_DETERIORO"]
    lineas.append("| Periodo | " + " | ".join(alarmas) + " |")
    lineas.append("|---|" + "---:|" * len(alarmas))
    for nombre, _desde, _hasta in PERIODOS:
        fila = [nombre]
        for alarma in alarmas:
            valores = periodos[
                (periodos["periodo"] == nombre) & (periodos["alarma"] == alarma)
            ]["pct_negativos"]
            fila.append(f"{valores.iloc[0]:.0%}" if len(valores) else "—")
        lineas.append("| " + " | ".join(fila) + " |")
    lineas.append("")
    lineas.append("## Tiempo desde la alarma hasta el mínimo (SPY, 26 semanas)")
    lineas.append("")
    lineas.append(
        "| Alarma | Episodios | Semanas hasta el mínimo | % mínimo después de 2 semanas | DD mediana |"
    )
    lineas.append("|---|---:|---:|---:|---:|")
    for fila in tiempos.itertuples(index=False):
        lineas.append(
            f"| {fila.alarma} | {fila.n_episodios} | {fila.semanas_medianas_hasta_el_minimo:.1f} | "
            f"{fila.pct_minimo_despues_de_2_semanas:.0%} | {fila.dd_mediana_26s:+.1%} |"
        )
    out_path = OUTPUTS_DIR / "prueba_de_fuego.md"
    out_path.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return out_path


def main() -> None:
    diagnostico, panel = hs.load_datos()
    marco = marco_de_alarmas(diagnostico)
    prueba, periodos, tiempos = construir_prueba()
    write_prueba(prueba, periodos, tiempos)
    reporte = write_reporte(prueba, periodos, tiempos)
    print(f"Prueba de fuego: {len(prueba)} filas")
    print(f"Reporte -> {reporte}")
    situaciones = situaciones_como_hoy(marco, panel)
    situaciones.to_parquet(PROCESSED_DIR / "situaciones.parquet")
    print(f"Situaciones como hoy: {len(situaciones)} filas")


if __name__ == "__main__":
    main()
