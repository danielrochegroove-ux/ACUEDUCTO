import numpy as np
import pandas as pd
import pytest

from acueducto import diagnostico, panel


@pytest.fixture(scope="module")
def diag():
    return diagnostico.calcular_diagnostico(panel.build_weekly_panel())


def estado_en(diag, fecha, columna):
    try:
        return diag.loc[pd.Timestamp(fecha), columna]
    except KeyError:
        return None


def test_umbrales_de_estado():
    assert diagnostico.pct_a_estado(0.05) == "CRISIS"
    assert diagnostico.pct_a_estado(0.15) == "ESTRES"
    assert diagnostico.pct_a_estado(0.30) == "ATENCION"
    assert diagnostico.pct_a_estado(0.50) == "SANO"
    assert pd.isna(diagnostico.pct_a_estado(np.nan))


def test_estados_validos(diag):
    for eslabon in diagnostico.LINK_ORDEN:
        estados = diag[f"{eslabon}_estado"].dropna()
        assert estados.isin(["SANO", "ATENCION", "ESTRES", "CRISIS"]).all()
        tendencias = diag[f"{eslabon}_tendencia"].dropna()
        assert tendencias.isin(["deteriorando", "mejorando", "estable"]).all()
    china = diag["CHINA_estado"].dropna()
    assert china.isin(["VIENTO_FAVOR", "NEUTRO", "CONTRA"]).all()
    globales = diag["estado_global"].dropna()
    assert globales.isin(["SANO", "ATENCION", "ESTRES", "CRISIS"]).all()


def test_ancla_covid_2020(diag):
    assert estado_en(diag, "2020-03-27", "estado_global") == "CRISIS"
    assert estado_en(diag, "2020-03-27", "MERCADOS_estado") == "CRISIS"


def test_ancla_2018_q4(diag):
    assert estado_en(diag, "2018-12-21", "estado_global") == "CRISIS"


def test_ancla_2022_oso(diag):
    assert estado_en(diag, "2022-11-04", "CONDUCTOS_estado") == "CRISIS"
    assert estado_en(diag, "2022-11-04", "estado_global") in {"ESTRES", "CRISIS"}


def test_ancla_svb_2023_solo_bancos(diag):
    assert estado_en(diag, "2023-03-17", "BANCOS_estado") in {"ESTRES", "CRISIS"}
    assert estado_en(diag, "2023-03-17", "estado_global") == "SANO"


def test_ancla_episodio_2026(diag):
    assert estado_en(diag, "2026-10-02", "BANCOS_estado") in {"ATENCION", "ESTRES", "CRISIS"}
    assert estado_en(diag, "2026-10-16", "MERCADOS_estado") in {"ATENCION", "ESTRES", "CRISIS"}


def test_china_2022_contra(diag):
    assert estado_en(diag, "2022-10-07", "CHINA_estado") == "CONTRA"


def test_el_peor_manda_y_la_calibracion_marca_el_shock():
    rng = np.random.default_rng(42)
    fechas = pd.date_range("2015-01-02", periods=450, freq="7D")
    buenos = pd.DataFrame(
        {
            "BANCOS_corr_pct": rng.uniform(0.3, 0.8, len(fechas)),
            "BANCOS_dessincronia_pct": rng.uniform(0.3, 0.8, len(fechas)),
            "BANCOS_prestamos_pct": rng.uniform(0.3, 0.8, len(fechas)),
            "BANCOS_sloos_pct": rng.uniform(0.3, 0.8, len(fechas)),
        },
        index=fechas,
    )
    buenos.loc[buenos.index[-1], "BANCOS_corr_pct"] = 0.001
    eslabon_pct = diagnostico.pct_eslabon(buenos, "BANCOS")
    estado = eslabon_pct.apply(diagnostico.pct_a_estado)
    assert estado.iloc[-1] == "CRISIS"
    assert estado.iloc[-2] != "CRISIS"
    peor = diagnostico.indicador_peor_de(buenos, "BANCOS")
    assert peor.iloc[-1] == diagnostico.INDICADORES["BANCOS_corr"][2]


def test_distribucion_razonable(diag):
    calibrado = diag.dropna(subset=["estado_global"])
    conteo = calibrado["estado_global"].value_counts(normalize=True)
    assert conteo.get("CRISIS", 0) <= 0.25
    assert conteo.get("SANO", 0) >= 0.20
