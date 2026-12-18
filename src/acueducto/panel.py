"""Panel semanal point-in-time de ACUEDUCTO.

Cada fila es el estado del mundo tal como se conocia un viernes (known_date),
anclado al calendario de publicacion del COT:
  - observation_date: martes en que la CFTC midio posiciones
  - release_date:     viernes en que la CFTC publico (3:30 PM ET)
  - known_date:       indice del panel (= release_date)
  - tradable_date:    siguiente sesion bursatil despues del release

Regla de oro: cada serie FRED entra con su lag de publicacion (catalogo),
buscando SIEMPRE la ultima observacion real <= known_date - lag_dias.
No existen dias sinteticos ni interpolaciones.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .paths import ROOT

RAW_FRED_DIR = ROOT / "data" / "raw" / "fred"
COT_PATH = ROOT / "data" / "raw" / "cot_sp500.csv"
PRICES_PATH = ROOT / "data" / "raw" / "daily_prices.csv"
PROCESSED_DIR = ROOT / "data" / "processed"

DESTINOS = ["SPY", "QQQ", "SMH", "BTC", "GLD"]
HORIZONTES = [20, 60, 130]

CATALOG_CODES = [
    "WALCL", "WRESBAL", "WTREGEN", "RRPONTSYD", "DFF", "DGS10", "DGS2",
    "TOTLL", "DRTSCILM", "NFCI", "VIXCLS", "BAA10Y",
    "TRESEGCNM052N", "DEXCHUS", "QCNCAM770A", "QCNR628BIS",
]

PANEL_COLUMN = {
    "WALCL": "WALCL",
    "WRESBAL": "WRESBAL",
    "WTREGEN": "TGA",
    "RRPONTSYD": "RRP",
    "DFF": "DFF",
    "DGS10": "DGS10",
    "DGS2": "DGS2",
    "TOTLL": "TOTLL",
    "DRTSCILM": "DRTSCILM",
    "NFCI": "NFCI",
    "VIXCLS": "VIX",
    "BAA10Y": "BAA10Y",
    "TRESEGCNM052N": "CN_Reservas",
    "DEXCHUS": "CN_Yuan",
    "QCNCAM770A": "CN_CreditoPIB",
    "QCNR628BIS": "CN_Inmob",
}


def load_cot() -> pd.DataFrame:
    cot = pd.read_csv(COT_PATH, parse_dates=["date"]).set_index("date").sort_index()
    return cot


def load_fred_series(catalog: dict) -> dict[str, pd.Series]:
    series_map: dict[str, pd.Series] = {}
    for code in CATALOG_CODES:
        path = RAW_FRED_DIR / f"{code}.csv"
        series = pd.read_csv(path, parse_dates=["date"], index_col="date")["value"].sort_index()
        series = series[series.index.notna()]
        series_map[code] = series
    return series_map


def load_prices() -> pd.DataFrame:
    return pd.read_csv(PRICES_PATH, parse_dates=["date"], index_col="date").sort_index()


def next_friday(obs_date: pd.Timestamp) -> pd.Timestamp:
    obs_date = pd.Timestamp(obs_date)
    days_to_fri = (4 - obs_date.dayofweek) % 7
    if days_to_fri == 0:
        days_to_fri = 7
    return obs_date + pd.Timedelta(days=days_to_fri)


def next_trading_session(after_date: pd.Timestamp, price_index: pd.DatetimeIndex) -> pd.Timestamp:
    candidates = price_index[price_index > pd.Timestamp(after_date)]
    if len(candidates) == 0:
        return pd.Timestamp(after_date) + pd.offsets.BDay(1)
    return pd.Timestamp(candidates[0])


def as_of(series: pd.Series, target_date: pd.Timestamp) -> float:
    if series.empty:
        return float("nan")
    target = pd.Timestamp(target_date)
    index = series.index
    loc = index.searchsorted(target, side="right") - 1
    if loc < 0:
        return float("nan")
    return float(series.iloc[loc])


def trading_days(prices: pd.DataFrame) -> pd.DatetimeIndex:
    if "SPY" in prices.columns:
        return prices.index[prices["SPY"].notna()]
    return prices.index


def panel_calendar(cot: pd.DataFrame, prices: pd.DataFrame) -> pd.DataFrame:
    sessions = trading_days(prices)
    records = []
    for obs_date, row in cot.iterrows():
        obs_date = pd.Timestamp(obs_date)
        release_date = next_friday(obs_date)
        tradable_date = next_trading_session(release_date, sessions)
        if pd.isna(tradable_date):
            continue
        records.append(
            {
                "observation_date": obs_date,
                "release_date": release_date,
                "known_date": release_date,
                "tradable_date": tradable_date,
                "CO_OpenInterest": row.get("CO_OpenInterest"),
                "CO_AssetMgr_Net": row.get("CO_AssetMgr_Net"),
                "CO_LevFunds_Net": row.get("CO_LevFunds_Net"),
            }
        )
    if not records:
        raise RuntimeError("Panel: no hay filas COT para construir el calendario")
    panel = pd.DataFrame(records)
    panel = panel.sort_values(["known_date", "observation_date"])
    panel = panel.drop_duplicates(subset="known_date", keep="last")
    panel = panel.set_index("known_date").sort_index()
    panel["CO_LevFunds_Net_chg_1w"] = panel["CO_LevFunds_Net"].diff()
    panel["CO_AssetMgr_Net_chg_1w"] = panel["CO_AssetMgr_Net"].diff()
    return panel


def add_fred_features(
    panel: pd.DataFrame, series_map: dict[str, pd.Series], catalog: dict
) -> pd.DataFrame:
    out = panel.copy()
    for code, column in PANEL_COLUMN.items():
        cfg = catalog["series"][code]
        lag = int(cfg["lag_dias"])
        factor = float(cfg.get("factor_a_millones", 1.0))
        series = series_map[code]
        values = []
        for known_date in out.index:
            target = pd.Timestamp(known_date) - pd.Timedelta(days=lag)
            values.append(as_of(series, target) * factor)
        out[column] = values
    return out


def add_derived_features(panel: pd.DataFrame) -> pd.DataFrame:
    out = panel.copy()
    out["Curve_10Y2Y"] = out["DGS10"] - out["DGS2"]
    out["WALCL_chg_4w"] = out["WALCL"].diff(4)
    out["Reservas_chg_4w"] = out["WRESBAL"].diff(4)
    out["TGA_chg_4w"] = out["TGA"].diff(4)
    out["RRP_chg_4w"] = out["RRP"].diff(4)
    out["TOTLL_chg_4w"] = out["TOTLL"].diff(4)
    out["NFCI_chg_4w"] = out["NFCI"].diff(4)
    return out


def add_forward_returns(panel: pd.DataFrame, prices: pd.DataFrame) -> pd.DataFrame:
    out = panel.copy()
    for asset in DESTINOS:
        if asset not in prices.columns:
            continue
        series = prices[asset].dropna()
        for horizon in HORIZONTES:
            values = []
            for known_date in out.index:
                base = as_of(series, known_date)
                future = series.loc[series.index > pd.Timestamp(known_date)].iloc[:horizon]
                if pd.isna(base) or len(future) < horizon:
                    values.append(float("nan"))
                else:
                    values.append(float(future.iloc[-1] / base - 1))
            out[f"fwd_{horizon}d_{asset}"] = values
    return out


def build_weekly_panel() -> pd.DataFrame:
    from acueducto.ingest.fred import load_catalog

    catalog = load_catalog()
    cot = load_cot()
    prices = load_prices()
    series_map = load_fred_series(catalog)

    panel = panel_calendar(cot, prices)
    panel = add_fred_features(panel, series_map, catalog)
    panel = add_derived_features(panel)
    panel = add_forward_returns(panel, prices)

    panel.index.name = "known_date"
    return panel


def write_panel(panel: pd.DataFrame) -> tuple[Path, Path]:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    parquet_path = PROCESSED_DIR / "weekly_panel.parquet"
    csv_path = PROCESSED_DIR / "weekly_panel.csv"
    panel.to_parquet(parquet_path)
    panel.to_csv(csv_path)
    return parquet_path, csv_path


def main() -> None:
    panel = build_weekly_panel()
    parquet_path, csv_path = write_panel(panel)
    print(f"Panel semanal: {len(panel)} filas -> {parquet_path}")
    print(f"Rango: {panel.index[0].date()} -> {panel.index[-1].date()}")
    print(f"COT con dato: {panel['CO_LevFunds_Net'].notna().sum()}/{len(panel)}")
    print(f"Ultima fila:")
    print(panel.iloc[-1][["observation_date", "release_date", "tradable_date"]].to_string())


if __name__ == "__main__":
    main()
