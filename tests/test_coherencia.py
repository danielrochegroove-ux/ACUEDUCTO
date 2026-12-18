import pandas as pd

from acueducto import diagnostico as dx
from acueducto import informe, prueba, semaforo


def fechas_13():
    return pd.date_range("2026-09-25", periods=13, freq="7D")


def diagnostico_mercados() -> tuple[pd.DataFrame, pd.DataFrame]:
    fechas = fechas_13()
    d = pd.DataFrame(index=fechas)
    d["MERCADOS_peor"] = "Posicionamiento institucional (4 semanas)"
    d.loc[fechas[-1], "MERCADOS_peor"] = "Volatilidad (VIX)"
    d["MERCADOS_tendencia"] = "mejorando"
    d["MERCADOS_pct"] = 0.442
    d.loc[fechas[-1], "MERCADOS_pct"] = 0.823
    for ind in ["MERCADOS_cot", "MERCADOS_vix", "MERCADOS_nfci", "MERCADOS_nfci_vel"]:
        d[f"{ind}_pct"] = 0.5
    d.loc[fechas[0], "MERCADOS_cot_pct"] = 0.078
    d.loc[fechas[0], "MERCADOS_vix_pct"] = 0.635
    d.loc[fechas[-1], "MERCADOS_cot_pct"] = 0.957
    d.loc[fechas[-1], "MERCADOS_vix_pct"] = 0.274

    ind = pd.DataFrame(index=fechas)
    ind["MERCADOS_cot"] = 0.0
    ind["MERCADOS_vix"] = 15.0
    ind["MERCADOS_nfci"] = -0.4
    ind["MERCADOS_nfci_vel"] = 0.0
    ind.loc[fechas[0], "MERCADOS_cot"] = -47084.0
    ind.loc[fechas[0], "MERCADOS_vix"] = 14.87
    ind.loc[fechas[-1], "MERCADOS_cot"] = 67713.0
    ind.loc[fechas[-1], "MERCADOS_vix"] = 20.38
    return d, ind


def test_causa_tendencia_cuando_cambia_la_pieza_mas_debil_no_inventa_mejoria():
    d, ind = diagnostico_mercados()
    texto = informe.causa_tendencia(d, ind, "MERCADOS")
    assert "Hace 12 semanas la pieza más débil era" in texto
    assert "Posicionamiento institucional" in texto
    assert "Volatilidad (VIX)" in texto
    assert "20.4" in texto
    assert "percentil propio 27%" in texto
    assert "de 8% a 96%" in texto
    assert "de 44% a 82%" in texto
    assert "su mejoría" not in texto


def test_causa_tendencia_solo_dice_mejoro_si_el_indicador_mejoro():
    d, ind = diagnostico_mercados()
    fechas = d.index
    d["MERCADOS_peor"] = "Volatilidad (VIX)"
    d.loc[fechas[0], "MERCADOS_vix_pct"] = 0.10
    d.loc[fechas[-1], "MERCADOS_vix_pct"] = 0.40
    ind.loc[fechas[0], "MERCADOS_vix"] = 14.87
    ind.loc[fechas[-1], "MERCADOS_vix"] = 20.38
    texto = informe.causa_tendencia(d, ind, "MERCADOS")
    assert "mejoró" in texto
    assert "subió de 44% a 82%" in texto

    d2, ind2 = diagnostico_mercados()
    d2["MERCADOS_peor"] = "Volatilidad (VIX)"
    d2.loc[d2.index[0], "MERCADOS_vix_pct"] = 0.60
    d2.loc[d2.index[-1], "MERCADOS_vix_pct"] = 0.10
    texto2 = informe.causa_tendencia(d2, ind2, "MERCADOS")
    assert "mejoró" not in texto2
    assert "pasó de 44% a 82%" in texto2


def test_causa_tendencia_deterioro_verifica_empeoramiento():
    fechas = fechas_13()
    d = pd.DataFrame(index=fechas)
    d["CONDUCTOS_peor"] = "Dirección de la Fed (26 semanas)"
    d["CONDUCTOS_tendencia"] = "deteriorando"
    d["CONDUCTOS_pct"] = 0.615
    d.loc[fechas[-1], "CONDUCTOS_pct"] = 0.450
    d["CONDUCTOS_dff_pct"] = 0.282
    d.loc[fechas[-1], "CONDUCTOS_dff_pct"] = 0.110
    d["CONDUCTOS_curva_pct"] = 0.5
    d["CONDUCTOS_spread_pct"] = 0.5
    ind = pd.DataFrame(index=fechas)
    ind["CONDUCTOS_dff"] = 0.24
    ind.loc[fechas[-1], "CONDUCTOS_dff"] = 0.51
    ind["CONDUCTOS_curva"] = 0.2
    ind["CONDUCTOS_spread"] = 1.5
    texto = informe.causa_tendencia(d, ind, "CONDUCTOS")
    assert "empeoró" in texto
    assert "bajó de 62% a 45%" in texto


def test_expediente_btc_mercados_usa_historia_condicional():
    fechas = fechas_13()
    d = pd.DataFrame(index=fechas)
    d["estado_global"] = "SANO"
    d["pct_global"] = 0.5
    d.loc[fechas[-1], "pct_global"] = 0.7
    prueba_df = pd.DataFrame(
        [
            {
                "alarma": "ALARMA_ATENCION",
                "activo": "SPY",
                "horizonte": "60d",
                "pct_negativos": 0.217,
                "n_episodios": 46,
                "pct_neg_sana": 0.277,
            }
        ]
    )
    historia_df = pd.DataFrame(
        [
            {
                "sujeto": "MERCADOS",
                "estado": "ESTRES",
                "activo": "BTC",
                "horizonte": "60d",
                "pct_negativos": 0.558,
                "n_episodios": 52,
                "mediana": -0.04345,
            }
        ]
    )
    situaciones_df = pd.DataFrame(
        [
            {
                "estado_global": "SANO",
                "tendencia_global": "mejorando",
                "activo": "SPY",
                "horizonte": "60d",
                "mediana": 0.0433,
                "pct_negativos": 0.2308,
                "n_episodios": 52,
            }
        ]
    )
    texto = informe.expediente(d, historia_df, prueba_df, situaciones_df)
    assert "22% de 46 episodios" in texto
    assert "Bitcoin</strong> cayó en 56% de 52 episodios (mediana -4.3%)" in texto
    assert "68%" not in texto
    assert "-3.8%" not in texto


def test_tendencia_global_una_sola_fuente():
    fechas = fechas_13()
    d = pd.DataFrame({"pct_global": [0.5] * 12 + [0.7]}, index=fechas)
    from_dx = list(dx.tendencia_global(d))
    assert from_dx == list(semaforo.tendencia_global(d))
    assert from_dx == list(prueba.tendencia_global(d))
    assert from_dx[-1] == "mejorando"
