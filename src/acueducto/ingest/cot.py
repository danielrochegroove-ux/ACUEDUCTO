"""Descarga limpia del COT de la CFTC: TFF Futures Only, S&P 500 Consolidated.

Fuente oficial: reporte semanal Traders in Financial Futures (solo futuros),
contrato "S&P 500 Consolidated" (codigo CFTC 13874+), publicado los viernes
3:30 PM ET. Solo se agregan observaciones reales; nunca se rellenan semanas.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[3]
COT_PATH = ROOT / "data" / "raw" / "cot_sp500.csv"

API_URL = "https://publicreporting.cftc.gov/resource/gpe5-46if.json"
MARKET_FILTER = "upper(market_and_exchange_names) like 'S&P 500 CONSOLIDATED%'"
API_FIELDS = [
    "report_date_as_yyyy_mm_dd",
    "open_interest_all",
    "asset_mgr_positions_long",
    "asset_mgr_positions_short",
    "lev_money_positions_long",
    "lev_money_positions_short",
]
COLUMNS = [
    "CO_OpenInterest",
    "CO_AssetMgr_Long",
    "CO_AssetMgr_Short",
    "CO_AssetMgr_Net",
    "CO_LevFunds_Long",
    "CO_LevFunds_Short",
    "CO_LevFunds_Net",
]
HTTP_HEADERS = {"User-Agent": "Mozilla/5.0"}
API_TIMEOUT = 90


def parse_payload(payload: list[dict]) -> pd.DataFrame:
    if not payload:
        raise RuntimeError("COT: respuesta vacia de la CFTC")
    raw = pd.DataFrame(payload)
    faltan = [field for field in API_FIELDS if field not in raw.columns]
    if faltan:
        raise RuntimeError(f"COT: faltan campos en la respuesta: {', '.join(faltan)}")

    dates = pd.to_datetime(raw["report_date_as_yyyy_mm_dd"], errors="coerce").dt.normalize()
    numeric = raw[API_FIELDS[1:]].apply(pd.to_numeric, errors="coerce")
    if dates.isna().any() or numeric.isna().any().any():
        raise RuntimeError("COT: respuesta con fechas o valores no numericos")

    frame = pd.DataFrame(
        {
            "CO_OpenInterest": numeric["open_interest_all"],
            "CO_AssetMgr_Long": numeric["asset_mgr_positions_long"],
            "CO_AssetMgr_Short": numeric["asset_mgr_positions_short"],
            "CO_LevFunds_Long": numeric["lev_money_positions_long"],
            "CO_LevFunds_Short": numeric["lev_money_positions_short"],
        }
    )
    frame["CO_AssetMgr_Net"] = frame["CO_AssetMgr_Long"] - frame["CO_AssetMgr_Short"]
    frame["CO_LevFunds_Net"] = frame["CO_LevFunds_Long"] - frame["CO_LevFunds_Short"]
    frame = frame[COLUMNS]
    frame.index = dates
    frame.index.name = "date"
    frame = frame[~frame.index.duplicated(keep="last")].sort_index()
    if frame.empty:
        raise RuntimeError("COT: serie vacia")
    return frame


def download_cot() -> pd.DataFrame:
    response = requests.get(
        API_URL,
        params={
            "$select": ",".join(API_FIELDS),
            "$where": MARKET_FILTER,
            "$order": "report_date_as_yyyy_mm_dd ASC",
            "$limit": "10000",
        },
        headers=HTTP_HEADERS,
        timeout=API_TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, list):
        raise RuntimeError("COT: respuesta inesperada de la CFTC")
    return parse_payload(payload)


def load_cot_csv(path: Path | None = None) -> pd.DataFrame:
    path = path or COT_PATH
    if not path.exists():
        return pd.DataFrame(columns=COLUMNS)
    frame = pd.read_csv(path, parse_dates=["date"], index_col="date").sort_index()
    return frame[COLUMNS]


def merge_cot(old: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    if new.empty:
        raise RuntimeError("COT: descarga vacia, no se toca el archivo")
    common = old.index.intersection(new.index)
    if len(common):
        for column in COLUMNS:
            diff = (old.loc[common, column] - new.loc[common, column]).abs()
            if diff.max() > 1e-6:
                raise RuntimeError(
                    f"COT: la fuente cambio valores historicos en {column} "
                    f"(max diferencia {diff.max():.2f}); se detiene para revisar"
                )
    added = new.loc[new.index.difference(old.index)]
    merged = pd.concat([old, added]).sort_index()
    if not merged.index.is_monotonic_increasing or merged.index.has_duplicates:
        raise RuntimeError("COT: indice invalido tras la fusion")
    merged.index.name = "date"
    return merged


def save_cot(frame: pd.DataFrame, path: Path | None = None) -> Path:
    path = path or COT_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(".tmp")
    frame.to_csv(temp_path, index_label="date")
    temp_path.replace(path)
    return path


def refresh_cot() -> pd.DataFrame:
    new = download_cot()
    old = load_cot_csv()
    before = len(old)
    merged = merge_cot(old, new)
    path = save_cot(merged)
    print(
        f"  OK COT: {len(new)} obs hasta {new.index.max().date()} "
        f"(S&P 500 Consolidated, CFTC TFF)"
    )
    print(f"COT -> {path} ({before} -> {len(merged)} filas)")
    return merged


def main() -> None:
    try:
        refresh_cot()
    except Exception as exc:
        print(f"  FALLO COT: {exc}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
