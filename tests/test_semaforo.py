import pandas as pd
import pytest

from acueducto import historia as hs
from acueducto import semaforo

ESLABONES = semaforo.ESLABONES


def marco_sintetico() -> pd.DataFrame:
    fechas = pd.date_range("2025-01-03", periods=10, freq="7D")
    d = pd.DataFrame(index=fechas)
    d["estado_global"] = "SANO"
    d["pct_global"] = 0.8
    for eslabon in ESLABONES:
        d[f"{eslabon}_estado"] = "SANO"
        d[f"{eslabon}_tendencia"] = "estable"
        d[f"{eslabon}_pct"] = 0.8
        d[f"{eslabon}_peor"] = "pieza de prueba"
    return d


def test_verde_cuando_todo_sano():
    d = marco_sintetico()
    assert semaforo.luz_de(d).iloc[-1] == "VERDE"


def test_amarilla_con_atencion_en_un_eslabon():
    d = marco_sintetico()
    d.loc[d.index[-1], "BANCOS_estado"] = "ATENCION"
    assert semaforo.luz_de(d).iloc[-1] == "AMARILLA"


def test_amarilla_con_estres_en_un_eslabon():
    d = marco_sintetico()
    d.loc[d.index[-1], "MERCADOS_estado"] = "ESTRES"
    d.loc[d.index[-1], "MERCADOS_tendencia"] = "deteriorando"
    assert semaforo.luz_de(d).iloc[-1] == "AMARILLA"


def test_anti_escondite_estres_nunca_verde():
    d = marco_sintetico()
    d.loc[d.index[-1], "BANCOS_estado"] = "ESTRES"
    assert semaforo.luz_de(d).iloc[-1] != "VERDE"


def test_roja_con_estres_global():
    d = marco_sintetico()
    d.loc[d.index[-1], "estado_global"] = "ESTRES"
    assert semaforo.luz_de(d).iloc[-1] == "ROJA"


@pytest.fixture(scope="module")
def datos_reales():
    return hs.load_datos()


def test_anclas_de_la_masacre(datos_reales):
    d, _panel = datos_reales
    luz = semaforo.luz_de(d)
    assert luz.loc[pd.Timestamp("2026-10-02")] == "AMARILLA"
    assert luz.loc[pd.Timestamp("2026-10-16")] == "AMARILLA"
    assert luz.loc[pd.Timestamp("2026-11-20")] == "AMARILLA"
    assert luz.loc[pd.Timestamp("2026-12-11")] == "VERDE"


def test_anclas_historicas(datos_reales):
    d, _panel = datos_reales
    luz = semaforo.luz_de(d)
    assert luz.loc[pd.Timestamp("2020-03-27")] == "ROJA"
    assert luz.loc[pd.Timestamp("2022-11-04")] == "ROJA"
    assert luz.loc[pd.Timestamp("2018-12-21")] == "ROJA"


def test_motivo_nombra_al_culpable(datos_reales):
    d, _panel = datos_reales
    motivo = semaforo.motivo_de(d)
    texto = " ".join(motivo["rojos"] + motivo["amarillos"])
    assert any(
        palabra in texto.lower()
        for palabra in ["mercad", "conduct", "fuente", "banco", "global"]
    )


def test_distribucion_razonable(datos_reales):
    d, _panel = datos_reales
    luz = semaforo.luz_de(d).dropna()
    conteo = luz.value_counts(normalize=True)
    assert 0.10 <= conteo.get("VERDE", 0) <= 0.40
    assert 0.05 <= conteo.get("ROJA", 0) <= 0.30
    assert 0.40 <= conteo.get("AMARILLA", 0) <= 0.75


def test_ficha_de_luz_tiene_las_tres(datos_reales):
    d, panel = datos_reales
    ficha = semaforo.ficha_de_luz(d, panel)
    assert set(ficha["luz"]) == {"VERDE", "AMARILLA", "ROJA"}
    assert (ficha["n_episodios"] > 0).all()


def test_deterioro_sin_atencion_sigue_verde_y_se_avisa():
    d = marco_sintetico()
    d.loc[d.index[-1], "CONDUCTOS_tendencia"] = "deteriorando"
    assert semaforo.luz_de(d).iloc[-1] == "VERDE"
    motivo = semaforo.motivo_de(d)
    assert any(
        "CONDUCTOS" in item and "deteriorándose" in item
        for item in motivo["amarillos"]
    )
    texto = semaforo.texto_de_cambio("VERDE")
    assert "atención" in texto
    assert "pieza a vigilar" in texto
    assert "tendencia se deteriora" not in texto
