import pandas as pd
import pytest

from acueducto import panel, verificar
from acueducto.ingest.fred import load_catalog


@pytest.fixture(scope="module")
def panel_nuevo():
    return panel.build_weekly_panel()


def test_calendario_consistente(panel_nuevo):
    p = panel_nuevo
    assert p.index.is_monotonic_increasing
    assert not p.index.has_duplicates
    obs = pd.to_datetime(p["observation_date"])
    rel = pd.to_datetime(p["release_date"])
    trad = pd.to_datetime(p["tradable_date"])
    assert (obs <= rel).all()
    assert (rel == p.index).all()
    assert (p.index < trad).all()


def test_tradable_es_dia_bursatil_real(panel_nuevo):
    prices = panel.load_prices()
    sessions = panel.trading_days(prices)
    for fecha, row in panel_nuevo.iterrows():
        release = pd.Timestamp(fecha)
        tradable = pd.Timestamp(row["tradable_date"])
        candidatos = sessions[sessions > release]
        if len(candidatos):
            esperado = pd.Timestamp(candidatos[0])
        else:
            esperado = release + pd.offsets.BDay(1)
        assert tradable == esperado


def test_sin_lookahead_fred(panel_nuevo):
    catalog = load_catalog()
    series_map = panel.load_fred_series(catalog)
    for code, column in panel.PANEL_COLUMN.items():
        cfg = catalog["series"][code]
        lag = int(cfg["lag_dias"])
        factor = float(cfg.get("factor_a_millones", 1.0))
        raw = series_map[code]
        for known_date in panel_nuevo.index:
            target = pd.Timestamp(known_date) - pd.Timedelta(days=lag)
            esperado = panel.as_of(raw, target) * factor
            obtenido = panel_nuevo.loc[known_date, column]
            if pd.isna(esperado) and pd.isna(obtenido):
                continue
            assert esperado == pytest.approx(obtenido), (
                f"{code} en {known_date.date()}: panel {obtenido} != "
                f"ultima observacion <= {target.date()} ({esperado})"
            )


def test_rrp_unidades_correctas(panel_nuevo):
    raw = pd.read_csv(
        panel.RAW_FRED_DIR / "RRPONTSYD.csv", parse_dates=["date"], index_col="date"
    )["value"].sort_index()
    ultimo = panel_nuevo.index[-1]
    esperado = panel.as_of(raw, pd.Timestamp(ultimo) - pd.Timedelta(days=1)) * 1000
    assert panel_nuevo.loc[ultimo, "RRP"] == pytest.approx(esperado)


def test_forward_returns_etiquetados_sin_enganio():
    prices = panel.load_prices()
    cot = panel.load_cot()
    obs = pd.Timestamp("2024-01-09")
    release = panel.next_friday(obs)
    spy = prices["SPY"].dropna()
    base = panel.as_of(spy, release)
    futuro = spy.loc[spy.index > release].iloc[:20]
    esperado = float(futuro.iloc[-1] / base - 1)

    p = panel.build_weekly_panel()
    assert p.loc[release, "fwd_20d_SPY"] == pytest.approx(esperado, rel=1e-9)


def test_filas_recientes_con_futuro_incompleto_son_nan(panel_nuevo):
    ultimas = panel_nuevo.tail(3)
    assert ultimas["fwd_20d_SPY"].isna().all()


def test_verificacion_viejo_nuevo_solo_diferencias_documentadas():
    frame = verificar.verify()
    verificar.assert_verification(frame)
