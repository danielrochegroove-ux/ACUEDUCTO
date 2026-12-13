import numpy as np
import pandas as pd
import pytest

from acueducto import historia, panel


@pytest.fixture(scope="module")
def datos():
    return historia.load_datos()


@pytest.fixture(scope="module")
def historia_completa():
    return historia.construir_historia()


def frame_sintetico():
    fechas = pd.date_range("2020-01-03", periods=10, freq="7D")
    estados = ["SANO", "ESTRES", "ESTRES", "ESTRES", "SANO", "ESTRES", "ESTRES", "CRISIS", "CRISIS", "SANO"]
    return pd.DataFrame({"estado_global": estados}, index=fechas)


def test_episodios_no_solapados():
    frame = frame_sintetico()
    episodios = historia.episodios_de(frame, "estado_global", {"ESTRES"})
    assert len(episodios) == 5
    assert episodios["episodio"].nunique() == 2
    inicios = historia.inicio_de_episodios(episodios)
    assert list(inicios.index) == [pd.Timestamp("2020-01-10"), pd.Timestamp("2020-02-07")]


def test_gap_largo_rompe_episodio():
    fechas = pd.to_datetime(["2020-01-03", "2020-01-10", "2020-01-31", "2020-02-07"])
    frame = pd.DataFrame(
        {"estado_global": ["ESTRES", "ESTRES", "ESTRES", "ESTRES"]}, index=fechas
    )
    episodios = historia.episodios_de(frame, "estado_global", {"ESTRES"})
    assert episodios["episodio"].nunique() == 2


def test_retornos_se_miden_desde_la_primera_semana():
    fechas = pd.date_range("2020-01-03", periods=6, freq="7D")
    diag = pd.DataFrame(
        {"estado_global": ["SANO", "ESTRES", "ESTRES", "ESTRES", "ESTRES", "SANO"]},
        index=fechas,
    )
    fwd = pd.DataFrame(
        {
            "fwd_20d_SPY": [0.10, 0.20, 0.30, 0.40, 0.50, 0.60],
            "fwd_60d_SPY": [0.10, -0.05, -0.10, -0.15, -0.20, 0.30],
        },
        index=fechas,
    )
    resultado = historia.retornos_por_estado(
        diag, fwd, "GLOBAL", "estado_global", ["ESTRES"]
    )
    fila = resultado[
        (resultado["activo"] == "SPY") & (resultado["horizonte"] == "20d")
    ].iloc[0]
    assert fila["n_episodios"] == 1
    assert fila["n_semanas"] == 4
    assert fila["mediana"] == pytest.approx(0.20)


def test_ancla_covid_crisis_seguida_de_caida(datos):
    diagnostico, panel = datos
    episodios = historia.episodios_de(diagnostico, "estado_global", {"CRISIS"})
    inicios = historia.inicio_de_episodios(episodios)
    covid = pd.Timestamp("2020-02-28")
    assert covid in inicios.index
    assert panel.loc[covid, "fwd_20d_SPY"] < 0
    fondo = pd.Timestamp("2020-03-20")
    assert panel.loc[fondo, "fwd_20d_SPY"] > 0


def test_ancla_2022_estres_seguido_de_caida(datos):
    diagnostico, panel = datos
    inicio = pd.Timestamp("2022-03-25")
    assert diagnostico.loc[inicio, "estado_global"] == "ESTRES"
    assert panel.loc[inicio, "fwd_60d_SPY"] < 0


def test_historia_tiene_linea_de_base(historia_completa):
    base = historia_completa[
        (historia_completa["sujeto"] == "GLOBAL")
        & (historia_completa["estado"] == "SANO")
        & (historia_completa["activo"] == "SPY")
        & (historia_completa["horizonte"] == "60d")
    ]
    assert len(base) == 1
    estres = historia_completa[
        (historia_completa["sujeto"] == "GLOBAL")
        & (historia_completa["estado"] == "ESTRES")
        & (historia_completa["activo"] == "SPY")
        & (historia_completa["horizonte"] == "60d")
    ].iloc[0]
    assert not np.isnan(estres["spread_mediana"])


def test_semanas_mayor_o_igual_que_episodios(historia_completa):
    assert (historia_completa["n_semanas"] >= historia_completa["n_episodios"]).all()


def test_recuperacion_valores_validos(datos):
    diagnostico, panel = datos
    recuperacion = historia.fichas_de_recuperacion(diagnostico, panel)
    assert len(recuperacion) > 0
    for fila in recuperacion.itertuples(index=False):
        assert fila.n_episodios >= 0
        if not np.isnan(fila.dd_mediana_26s):
            assert fila.dd_mediana_26s <= 0
        if not np.isnan(fila.recup_mediana_semanas):
            assert fila.recup_mediana_semanas > 0


def test_mejora_existe_y_tiene_casos(historia_completa):
    mejora = historia_completa[historia_completa["sujeto"] == "MEJORA"]
    assert len(mejora) > 0
    assert (mejora["n_episodios"] > 0).all()
