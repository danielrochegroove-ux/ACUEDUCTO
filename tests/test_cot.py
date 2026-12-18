import pandas as pd
import pytest

from acueducto import panel
from acueducto.ingest import cot


def payload_rows(fechas, oi=1000, am_long=600, am_short=100, lev_long=300, lev_short=200):
    return [
        {
            "report_date_as_yyyy_mm_dd": f"{fecha}T00:00:00.000",
            "open_interest_all": str(oi),
            "asset_mgr_positions_long": str(am_long),
            "asset_mgr_positions_short": str(am_short),
            "lev_money_positions_long": str(lev_long),
            "lev_money_positions_short": str(lev_short),
        }
        for fecha in fechas
    ]


def frame_from(fechas, **kwargs):
    return cot.parse_payload(payload_rows(fechas, **kwargs))


def test_parse_mapea_columnas_y_calcula_netos():
    frame = frame_from(["2026-12-01", "2026-12-08"])
    assert list(frame.columns) == cot.COLUMNS
    assert frame.index.is_monotonic_increasing
    row = frame.loc[pd.Timestamp("2026-12-08")]
    assert row["CO_OpenInterest"] == 1000
    assert row["CO_AssetMgr_Long"] == 600
    assert row["CO_AssetMgr_Short"] == 100
    assert row["CO_AssetMgr_Net"] == 500
    assert row["CO_LevFunds_Long"] == 300
    assert row["CO_LevFunds_Short"] == 200
    assert row["CO_LevFunds_Net"] == 100


def test_parse_rechaza_respuesta_vacia():
    with pytest.raises(RuntimeError, match="vac"):
        cot.parse_payload([])


def test_parse_rechaza_campos_faltantes():
    with pytest.raises(RuntimeError, match="faltan campos"):
        cot.parse_payload([{"report_date_as_yyyy_mm_dd": "2026-12-08T00:00:00.000"}])


def test_parse_rechaza_valores_no_numericos():
    rows = payload_rows(["2026-12-08"])
    rows[0]["open_interest_all"] = "."
    with pytest.raises(RuntimeError, match="no numericos"):
        cot.parse_payload(rows)


def test_download_consulta_la_cftc_y_parsea(monkeypatch):
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return payload_rows(["2026-12-08", "2026-12-16"])

    def fake_get(url, params=None, headers=None, timeout=None):
        captured["url"] = url
        captured["params"] = params
        return FakeResponse()

    monkeypatch.setattr(cot.requests, "get", fake_get)
    frame = cot.download_cot()
    assert captured["url"] == cot.API_URL
    assert "S&P 500 CONSOLIDATED" in captured["params"]["$where"]
    assert len(frame) == 2
    assert frame.index.max() == pd.Timestamp("2026-12-16")


def test_merge_agrega_solo_fechas_nuevas_y_ordena():
    old = frame_from(["2026-12-01", "2026-12-08"])
    new = frame_from(["2026-12-01", "2026-12-08", "2026-12-16"])
    merged = cot.merge_cot(old, new)
    assert len(merged) == 3
    assert merged.index.is_monotonic_increasing
    assert not merged.index.has_duplicates
    assert merged.index.max() == pd.Timestamp("2026-12-16")


def test_merge_falla_si_la_fuente_cambia_valores_historicos():
    old = frame_from(["2026-12-08"], oi=1000)
    new = frame_from(["2026-12-08", "2026-12-16"], oi=999)
    with pytest.raises(RuntimeError, match="cambio valores historicos"):
        cot.merge_cot(old, new)


def test_merge_falla_si_la_descarga_viene_vacia():
    old = frame_from(["2026-12-08"])
    with pytest.raises(RuntimeError, match="vacia"):
        cot.merge_cot(old, pd.DataFrame(columns=cot.COLUMNS))


def test_refresh_cot_escribe_archivo_atomico(monkeypatch, tmp_path):
    destino = tmp_path / "cot_sp500.csv"
    old = frame_from(["2026-12-01", "2026-12-08"])
    old.to_csv(destino, index_label="date")
    new = frame_from(["2026-12-01", "2026-12-08", "2026-12-16"], oi=1000)
    monkeypatch.setattr(cot, "COT_PATH", destino)
    monkeypatch.setattr(cot, "download_cot", lambda: new)

    merged = cot.refresh_cot()
    assert len(merged) == 3
    guardado = pd.read_csv(destino, parse_dates=["date"])
    assert guardado["date"].max() == pd.Timestamp("2026-12-16")
    assert not destino.with_suffix(".tmp").exists()


def test_panel_deduplica_dos_cortes_en_la_misma_semana():
    cot_frame = frame_from(["2026-12-14", "2026-12-16"], oi=1000)
    cot_frame.loc[pd.Timestamp("2026-12-16"), "CO_OpenInterest"] = 2000
    fechas = pd.date_range("2026-11-02", "2026-12-31", freq="B")
    prices = pd.DataFrame({"SPY": 100.0}, index=fechas)
    panel_semanal = panel.panel_calendar(cot_frame, prices)
    assert panel_semanal.index.is_monotonic_increasing
    assert not panel_semanal.index.has_duplicates
    viernes = pd.Timestamp("2026-12-18")
    assert panel_semanal.loc[viernes, "observation_date"] == pd.Timestamp("2026-12-16")
    assert panel_semanal.loc[viernes, "CO_OpenInterest"] == 2000
