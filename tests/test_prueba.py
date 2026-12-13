import pandas as pd
import pytest

from acueducto import historia as hs
from acueducto import prueba


@pytest.fixture(scope="module")
def marco():
    diagnostico, _panel = hs.load_datos()
    return prueba.marco_de_alarmas(diagnostico)


def test_tendencia_global_coherente(marco):
    valores = marco["tendencia_global"].dropna()
    assert valores.isin(["deteriorando", "mejorando", "estable"]).all()


def test_alarmas_jerarquia(marco):
    assert (marco["ALARMA_ESTRES"] <= marco["ALARMA_ATENCION"]).all()
    assert (marco["ALARMA_DETERIORO"] <= marco["ALARMA_ATENCION"]).all()


def test_alarma_deterioro_exige_tendencia(marco):
    mascara = marco["ALARMA_DETERIORO"]
    assert (marco.loc[mascara, "tendencia_global"] == "deteriorando").all()
    assert (marco.loc[mascara, "estado_global"].isin({"ATENCION", "ESTRES", "CRISIS"})).all()


def test_prueba_tiene_todas_las_alarmas():
    p, _periodos, _tiempos = prueba.construir_prueba()
    assert set(p["alarma"]) == {"ALARMA_ESTRES", "ALARMA_ATENCION", "ALARMA_DETERIORO"}
    assert not p.empty


def test_consistencia_por_periodo():
    _p, periodos, _t = prueba.construir_prueba()
    assert set(periodos["periodo"]) == {"2018-2020", "2021-2023", "2024-2026"}


def test_tiempos_hasta_el_minimo_validos():
    _p, _periodos, tiempos = prueba.construir_prueba()
    assert (tiempos["semanas_medianas_hasta_el_minimo"] >= 0).all()
    assert (tiempos["pct_minimo_despues_de_2_semanas"].between(0, 1)).all()


def test_situaciones_cubren_el_estado_actual():
    diagnostico, panel = hs.load_datos()
    marco = prueba.marco_de_alarmas(diagnostico)
    situaciones = prueba.situaciones_como_hoy(marco, panel)
    estado = str(diagnostico.iloc[-1]["estado_global"])
    assert estado in set(situaciones["estado_global"])
