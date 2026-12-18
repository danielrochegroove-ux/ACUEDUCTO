import pandas as pd
import pytest

from acueducto.ingest import prices


def test_refresca_aunque_ya_exista_historia(monkeypatch, tmp_path):
    monkeypatch.setattr(prices, "PRICES_PATH", tmp_path / "daily_prices.csv")
    fechas = pd.date_range("2024-01-01", periods=300, freq="D")
    viejo = pd.Series([100.0] * 300, index=fechas, name="SPY")
    viejo.to_frame().to_csv(tmp_path / "daily_prices.csv", index_label="date")

    fechas_nuevas = pd.date_range("2024-01-01", periods=305, freq="D")
    nuevo = pd.Series([101.0] * 305, index=fechas_nuevas, name="SPY")

    monkeypatch.setattr(
        prices, "load_assets", lambda: [{"ticker": "SPY", "columna": "SPY"}]
    )
    monkeypatch.setattr(prices, "download_yahoo", lambda symbol: nuevo)

    frame, failures = prices.refresh_prices()
    assert failures == []
    assert frame["SPY"].notna().sum() == 305
    assert frame["SPY"].iloc[-1] == 101.0
    assert frame["SPY"].iloc[-5:] .notna().all()


def test_fusiona_varios_activos_sin_duplicados(monkeypatch, tmp_path):
    monkeypatch.setattr(prices, "PRICES_PATH", tmp_path / "daily_prices.csv")
    fechas = pd.date_range("2024-01-01", periods=300, freq="D")
    spy = pd.Series([100.0] * 300, index=fechas, name="SPY")
    spy.to_frame().to_csv(tmp_path / "daily_prices.csv", index_label="date")

    btc_fechas = pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"])
    btc = pd.Series([10.0, 11.0, 12.0], index=btc_fechas, name="BTC")

    monkeypatch.setattr(
        prices,
        "load_assets",
        lambda: [
            {"ticker": "SPY", "columna": "SPY"},
            {"ticker": "BTC-USD", "columna": "BTC"},
        ],
    )

    def fake_download(symbol):
        return spy if symbol == "SPY" else btc

    monkeypatch.setattr(prices, "download_yahoo", fake_download)

    frame, failures = prices.refresh_prices()
    assert failures == []
    assert frame.index.is_monotonic_increasing
    assert not frame.index.has_duplicates
    assert list(frame.columns) == ["SPY", "BTC"]
    assert frame["BTC"].loc[pd.Timestamp("2024-01-03")] == 12.0


def test_un_fallo_no_detiene_a_los_demas(monkeypatch, tmp_path):
    monkeypatch.setattr(prices, "PRICES_PATH", tmp_path / "daily_prices.csv")
    fechas = pd.date_range("2024-01-01", periods=300, freq="D")
    spy = pd.Series([100.0] * 300, index=fechas, name="SPY")
    spy.to_frame().to_csv(tmp_path / "daily_prices.csv", index_label="date")

    monkeypatch.setattr(
        prices,
        "load_assets",
        lambda: [
            {"ticker": "SPY", "columna": "SPY"},
            {"ticker": "BTC-USD", "columna": "BTC"},
        ],
    )

    def fake_download(symbol):
        if symbol == "BTC-USD":
            raise RuntimeError("sin conexion")
        return spy

    monkeypatch.setattr(prices, "download_yahoo", fake_download)

    frame, failures = prices.refresh_prices()
    assert len(failures) == 1
    assert "BTC-USD" in failures[0]
    assert frame["SPY"].notna().sum() == 300


def test_descarga_yahoo_parsing(monkeypatch):
    payload = {
        "chart": {
            "result": [
                {
                    "timestamp": [1704067200, 1704153600],
                    "indicators": {
                        "adjclose": [{"adjclose": [100.0, 101.0]}],
                        "quote": [{"close": [99.0, 100.0]}],
                    },
                }
            ]
        }
    }

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return payload

    monkeypatch.setattr(prices.requests, "get", lambda *a, **k: FakeResponse())
    series = prices.download_yahoo("BTC-USD")
    assert len(series) == 2
    assert series.iloc[-1] == 101.0


def test_descarga_vacia_lanza_error(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"chart": {"result": [{"timestamp": [], "indicators": {"quote": [{"close": []}]}}]}}

    monkeypatch.setattr(prices.requests, "get", lambda *a, **k: FakeResponse())
    with pytest.raises(RuntimeError, match="sin precios"):
        prices.download_yahoo("BTC-USD")


def test_descarta_columnas_viejas_no_configuradas(monkeypatch, tmp_path):
    monkeypatch.setattr(prices, "PRICES_PATH", tmp_path / "daily_prices.csv")
    fecha = pd.Timestamp("2024-01-02")
    viejo = pd.DataFrame({"SPY": [100.0], "VIEJO": [1.0]}, index=[fecha])
    viejo.to_csv(tmp_path / "daily_prices.csv", index_label="date")
    serie = pd.Series([101.0], index=[fecha], name="SPY")
    monkeypatch.setattr(prices, "load_assets", lambda: [{"ticker": "SPY", "columna": "SPY"}])
    monkeypatch.setattr(prices, "download_yahoo", lambda symbol: serie)
    frame, failures = prices.refresh_prices()
    assert failures == []
    assert list(frame.columns) == ["SPY"]
    assert "VIEJO" not in frame.columns
