import pandas as pd
import pytest

from acueducto.ingest import fred


def fake_response(payload, status=200):
    class FakeResponse:
        def __init__(self, payload, status):
            self._payload = payload
            self.status_code = status

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError(f"HTTP {self.status_code}")

        def json(self):
            return self._payload

    return FakeResponse(payload, status)


def test_download_parses_real_observations(monkeypatch):
    payload = {
        "observations": [
            {"date": "2026-01-07", "value": "6.7"},
            {"date": "2026-01-14", "value": "6.8"},
            {"date": "2026-01-21", "value": "6.9"},
        ]
    }
    monkeypatch.setattr(fred.requests, "get", lambda *a, **k: fake_response(payload))
    series = fred.download_series("WALCL", "llave")
    assert len(series) == 3
    assert series.index.is_monotonic_increasing
    assert series.iloc[-1] == 6.9


def test_download_rejects_empty_series(monkeypatch):
    monkeypatch.setattr(fred.requests, "get", lambda *a, **k: fake_response({"observations": []}))
    with pytest.raises(RuntimeError, match="vac[ií]a"):
        fred.download_series("WALCL", "llave")


def test_download_rejects_non_numeric_series(monkeypatch):
    payload = {"observations": [{"date": "2026-01-07", "value": "."}]}
    monkeypatch.setattr(fred.requests, "get", lambda *a, **k: fake_response(payload))
    with pytest.raises(RuntimeError, match="numer"):
        fred.download_series("WALCL", "llave")


def test_missing_api_key_raises(monkeypatch, tmp_path):
    monkeypatch.setattr(fred, "ENV_PATH", tmp_path / "no_existe.env")
    monkeypatch.delenv("FRED_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="FRED_API_KEY"):
        fred.api_key()


def test_save_raw_guarda_solo_observaciones_reales(monkeypatch, tmp_path):
    payload = {
        "observations": [
            {"date": "2026-01-07", "value": "1"},
            {"date": "2026-01-14", "value": "2"},
        ]
    }
    monkeypatch.setattr(fred.requests, "get", lambda *a, **k: fake_response(payload))
    monkeypatch.setattr(fred, "RAW_DIR", tmp_path)
    series = fred.download_series("WALCL", "llave")
    path = fred.save_raw(series, "WALCL")
    saved = pd.read_csv(path, parse_dates=["date"])
    assert list(saved["date"].dt.date) == [pd.Timestamp("2026-01-07").date(), pd.Timestamp("2026-01-14").date()]
    assert len(saved) == 2


def test_catalogo_completo(catalog):
    for code, cfg in catalog["series"].items():
        for field in ["nombre", "frecuencia", "unidades", "grupo", "eslabon"]:
            assert field in cfg, f"{code} sin campo {field}"
    grupos = {cfg["grupo"] for cfg in catalog["series"].values()}
    assert "nucleo_eeuu" in grupos
    assert "satelite_china" in grupos


def test_rrp_declara_conversion_a_millones(catalog):
    assert catalog["series"]["RRPONTSYD"]["factor_a_millones"] == 1000
    assert catalog["series"]["TOTLL"]["factor_a_millones"] == 1000
