"""Semáforo de ACUEDUCTO — la luz de la verdad del sistema.

Regla anti-escondite (v4): si CUALQUIER eslabón está en atención, estrés o
crisis, la luz no puede ser verde. El caño roto manda, nunca el promedio.
Un eslabón deteriorándose que todavía está SANO se avisa como "pieza a
vigilar", pero no por sí solo apaga la luz. El mínimo calibrado del sistema
también puede poner la luz amarilla o roja.

Tres colores, cero recomendaciones de compra/venta:
- VERDE:    las tuberías están sanas.
- AMARILLA: algo se está deteriorando o está en atención.
- ROJA:     estrés o crisis en algún eslabón.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import diagnostico as dx
from . import historia as hs
from .paths import ROOT

PROCESSED_DIR = ROOT / "data" / "processed"

ESLABONES = ["FUENTE", "CONDUCTOS", "BANCOS", "MERCADOS"]


def tendencia_global(d: pd.DataFrame) -> pd.Series:
    return dx.tendencia_global(d)


def _min_estad(d: pd.DataFrame) -> pd.Series:
    columnas = ["pct_global", "FUENTE_pct", "CONDUCTOS_pct", "BANCOS_pct", "MERCADOS_pct"]
    return d[columnas].min(axis=1)


def _luz_pct(d: pd.DataFrame) -> pd.Series:
    minimo = _min_estad(d)
    return minimo.rolling(dx.VENTANA_PERCENTIL, min_periods=dx.MIN_PERCENTIL).rank(pct=True)


def texto_de_cambio(luz: str) -> str:
    if luz == "VERDE":
        return (
            "La luz pasaría a amarilla si algún eslabón entra en atención, "
            "o si el mínimo del sistema se acerca a su zona baja "
            "(un eslabón deteriorándose que sigue SANO se avisa como pieza a vigilar)."
        )
    if luz == "AMARILLA":
        return (
            "La luz volvería a verde si ningún eslabón queda en atención y el "
            "mínimo del sistema sale de su zona baja."
        )
    return (
        "La luz volvería a amarilla si las piezas en estrés bajan a atención y "
        "el mínimo del sistema sale de su zona baja."
    )


def luz_de(d: pd.DataFrame) -> pd.Series:
    """Regla del semáforo (3 colores).

    ROJA:     estrés sistémico — el mínimo calibrado de todo el sistema en su
              peor 20% histórico, o el estado global en ESTRÉS/CRISIS.
    AMARILLA: algo se tuerce — cualquier eslabón en ATENCIÓN/ESTRÉS/CRISIS,
              o el mínimo calibrado en su peor 55%, o global en ATENCIÓN.
    VERDE:    el resto — tuberías sanas y estables.

    Regla anti-escondite: si un eslabón está en atención o peor, la luz no
    puede ser verde. El caño que se tuerce siempre tiñe la luz.
    """
    estados = d[["FUENTE_estado", "CONDUCTOS_estado", "BANCOS_estado", "MERCADOS_estado"]]
    any_alerta = estados.isin(["ATENCION", "ESTRES", "CRISIS"]).any(axis=1)
    global_estres = d["estado_global"].isin(["ESTRES", "CRISIS"])
    global_atencion = d["estado_global"].eq("ATENCION")
    pct = _luz_pct(d)

    roja = (pct < 0.20) | global_estres
    amarilla = (pct < 0.55) | global_atencion | any_alerta
    luz = np.select([roja, amarilla], ["ROJA", "AMARILLA"], default="VERDE")
    sin_datos = (
        d["estado_global"].isna()
        & estados.isna().all(axis=1)
    )
    return pd.Series(luz, index=d.index).where(~sin_datos)


def motivo_de(d: pd.DataFrame) -> dict[str, list[str]]:
    ultimo = d.iloc[-1]
    rojos = []
    amarillos = []
    global_estado = str(ultimo["estado_global"])
    if global_estado in {"ESTRES", "CRISIS"}:
        rojos.append(f"el sistema global ({global_estado.lower()})")
    elif global_estado == "ATENCION":
        amarillos.append("el sistema global (atención)")
    for eslabon in ESLABONES:
        estado = str(ultimo[f"{eslabon}_estado"])
        tendencia = str(ultimo[f"{eslabon}_tendencia"])
        peor = str(ultimo[f"{eslabon}_peor"]).lower()
        if estado in {"ATENCION", "ESTRES", "CRISIS"}:
            nombre_estado = {"ATENCION": "atención", "ESTRES": "estrés", "CRISIS": "crisis"}[estado]
            amarillos.append(f"{eslabon} ({nombre_estado}, {peor})")
        elif tendencia == "deteriorando":
            amarillos.append(f"{eslabon} (deteriorándose, {peor})")
    return {"rojos": rojos, "amarillos": amarillos}


def ficha_de_luz(d: pd.DataFrame, panel: pd.DataFrame) -> pd.DataFrame:
    luz = luz_de(d)
    marco = pd.DataFrame({"luz": luz}, index=d.index).dropna()
    filas = []
    for color in ["VERDE", "AMARILLA", "ROJA"]:
        mask = marco["luz"] == color
        eps = hs.episodios_de(
            pd.DataFrame({"estado_global": marco.loc[mask, "luz"]}, index=marco.loc[mask].index),
            "estado_global",
            {color},
        )
        inicios = hs.inicio_de_episodios(eps)
        valores = panel.loc[inicios.index, "fwd_60d_SPY"].dropna()
        filas.append(
            {
                "luz": color,
                "n_semanas": int(mask.sum()),
                "n_episodios": int(len(valores)),
                "mediana_60d": float(valores.median()) if len(valores) else np.nan,
                "pct_negativos_60d": float((valores < 0).mean()) if len(valores) else np.nan,
                "peor_60d": float(valores.min()) if len(valores) else np.nan,
            }
        )
    return pd.DataFrame(filas)


def write_semaforo(ficha: pd.DataFrame) -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    ficha.to_parquet(PROCESSED_DIR / "semaforo_ficha.parquet")


def main() -> None:
    d, panel = hs.load_datos()
    ficha = ficha_de_luz(d, panel)
    write_semaforo(ficha)
    print(ficha.to_string(index=False))
    print()
    ultima = luz_de(d).iloc[-1]
    motivo = motivo_de(d)
    print(f"Luz de hoy: {ultima}")
    if motivo["rojos"]:
        print("  en rojo:", "; ".join(motivo["rojos"]))
    if motivo["amarillos"]:
        print("  en amarillo:", "; ".join(motivo["amarillos"]))


if __name__ == "__main__":
    main()
