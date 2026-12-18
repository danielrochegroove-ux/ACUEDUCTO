"""Precios diarios de Yahoo Finance: cierres ajustados, historia completa."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import requests
import yaml

ROOT = Path(__file__).resolve().parents[3]
ASSETS_PATH = ROOT / "config" / "assets.yml"
PRICES_PATH = ROOT / "data" / "raw" / "daily_prices.csv"

CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
HTTP_HEADERS = {"User-Agent": "Mozilla/5.0"}
API_TIMEOUT = 90


def load_assets() -> list[dict]:
    with ASSETS_PATH.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)["assets"]


def download_yahoo(symbol: str) -> pd.Series:
    period1 = int(pd.Timestamp("1970-01-01", tz="UTC").timestamp())
    period2 = int(pd.Timestamp.now(tz="UTC").timestamp())
    response = requests.get(
        CHART_URL.format(symbol=symbol),
        params={
            "period1": period1,
            "period2": period2,
            "interval": "1d",
            "events": "history",
            "includeAdjustedClose": "true",
        },
        headers=HTTP_HEADERS,
        timeout=API_TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    result = payload["chart"]["result"][0]
    timestamps = result["timestamp"]
    adjclose = result["indicators"].get("adjclose", [{}])[0].get("adjclose")
    close = adjclose or result["indicators"]["quote"][0]["close"]
    if not timestamps or not close:
        raise RuntimeError(f"{symbol}: respuesta sin precios")
    index = pd.to_datetime(timestamps, unit="s").tz_localize("UTC").tz_convert(None).normalize()
    series = pd.Series(close, index=index, dtype="float64").dropna()
    series = series[~series.index.duplicated(keep="last")].sort_index()
    if series.empty:
        raise RuntimeError(f"{symbol}: serie vacia")
    return series


def load_prices() -> pd.DataFrame:
    if PRICES_PATH.exists():
        return pd.read_csv(PRICES_PATH, parse_dates=["date"], index_col="date").sort_index()
    return pd.DataFrame()


def refresh_prices() -> tuple[pd.DataFrame, list[str]]:
    assets = load_assets()
    frame = load_prices()
    failures: list[str] = []
    nuevas: dict[str, pd.Series] = {}
    indices = [frame.index]

    for asset in assets:
        symbol = asset["ticker"]
        column = asset["columna"]
        try:
            series = download_yahoo(symbol)
            series = series.rename(column)
            nuevas[column] = series
            indices.append(series.index)
            print(
                f"  OK {column} ({symbol}): {len(series)} dias desde "
                f"{series.index.min().date()} hasta {series.index.max().date()}"
            )
        except Exception as exc:
            failures.append(f"{symbol}: {exc}")
            print(f"  FALLO {symbol}: {exc}")

    if nuevas:
        union = indices[0]
        for indice in indices[1:]:
            union = union.union(indice)
        frame = frame.reindex(union)
        for column, series in nuevas.items():
            frame[column] = series

    columnas = [asset["columna"] for asset in assets if asset["columna"] in frame.columns]
    frame = frame[columnas].sort_index()
    if not frame.index.is_monotonic_increasing or frame.index.has_duplicates:
        raise RuntimeError("indice de precios invalido tras la descarga")
    frame.index.name = "date"
    frame.to_csv(PRICES_PATH)
    print(f"Precios -> {PRICES_PATH} ({len(frame)} dias, {len(frame.columns)} columnas)")
    if failures:
        print("Fallidos:")
        for failure in failures:
            print(f"  - {failure}")
    return frame, failures


def main() -> None:
    _frame, failures = refresh_prices()
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
