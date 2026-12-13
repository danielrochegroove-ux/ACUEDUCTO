"""Descarga limpia de FRED: solo observaciones reales, sin rellenos sinteticos.

Principio point-in-time: se guarda exclusivamente lo que FRED publico
(fecha de observacion + valor). Jamas se interpolan dias intermedios.
"""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import requests
import yaml

ROOT = Path(__file__).resolve().parents[3]
CATALOG_PATH = ROOT / "config" / "series.yml"
RAW_DIR = ROOT / "data" / "raw" / "fred"
OUTPUTS_DIR = ROOT / "outputs"
ENV_PATH = ROOT / ".env"

API_URL = "https://api.stlouisfed.org/fred/series/observations"
HTTP_HEADERS = {"User-Agent": "Mozilla/5.0"}
API_TIMEOUT = 90


def load_env() -> dict[str, str]:
    if not ENV_PATH.exists():
        return {}
    values: dict[str, str] = {}
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def load_catalog() -> dict:
    with CATALOG_PATH.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def api_key() -> str:
    key = os.environ.get("FRED_API_KEY", "").strip() or load_env().get("FRED_API_KEY", "").strip()
    if not key:
        raise RuntimeError(
            "Falta FRED_API_KEY. Crea la llave gratuita en "
            "https://fredaccount.stlouisfed.org/apikeys y guardala en "
            "ACUEDUCTO/.env como FRED_API_KEY=tu_llave"
        )
    return key


def download_series(code: str, key: str) -> pd.Series:
    response = requests.get(
        API_URL,
        params={"series_id": code, "api_key": key, "file_type": "json"},
        headers=HTTP_HEADERS,
        timeout=API_TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    if "observations" not in payload:
        message = payload.get("error_message", "respuesta sin observations")
        raise RuntimeError(f"FRED {code}: {message}")
    rows = payload["observations"]
    if not rows:
        raise RuntimeError(f"FRED {code}: serie vacia")

    series = pd.to_numeric(
        pd.Series([row["value"] for row in rows]), errors="coerce"
    )
    series.index = pd.to_datetime([row["date"] for row in rows], errors="coerce")
    series = series[series.index.notna()].sort_index().rename(code)
    if series.notna().sum() == 0:
        raise RuntimeError(f"FRED {code}: sin valores numericos")
    return series


def save_raw(series: pd.Series, code: str) -> Path:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RAW_DIR / f"{code}.csv"
    frame = pd.DataFrame({"date": series.index, "value": series.values})
    temp_path = out_path.with_suffix(".tmp")
    frame.to_csv(temp_path, index=False)
    temp_path.replace(out_path)
    return out_path


def coverage_row(code: str, cfg: dict, series: pd.Series, today: pd.Timestamp) -> dict:
    observed = series.dropna()
    last = observed.index.max()
    gap_days = (today - last).days if len(observed) else -1
    return {
        "codigo": code,
        "nombre": cfg["nombre"],
        "frecuencia": cfg["frecuencia"],
        "grupo": cfg["grupo"],
        "primera_fecha": observed.index.min(),
        "ultima_fecha": last,
        "observaciones": int(observed.notna().sum()),
        "dias_desde_ultimo_dato": int(gap_days),
    }


GRUPOS_VISIBLES = {
    "nucleo_eeuu": "Núcleo EEUU",
    "satelite_china": "Satélite China",
}


def write_coverage_report(rows: list[dict]) -> Path:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(rows).sort_values("grupo", kind="stable")
    frame["grupo_visible"] = frame["grupo"].map(
        lambda g: GRUPOS_VISIBLES.get(g, g)
    )
    lines = ["# ACUEDUCTO — cobertura FRED", ""]
    lines.append("Solo observaciones reales publicadas por FRED. Sin rellenos sintéticos.")
    lines.append("")
    lines.append(
        "| Código | Nombre | Grupo | Primera | Última | Obs | Días atrás |"
    )
    lines.append("|---|---|---|---|---|---:|---:|---:|")
    for row in frame.itertuples(index=False):
        lines.append(
            f"| {row.codigo} | {row.nombre} | {row.grupo_visible} | "
            f"{pd.Timestamp(row.primera_fecha).date()} | {pd.Timestamp(row.ultima_fecha).date()} | "
            f"{row.observaciones} | {row.dias_desde_ultimo_dato} |"
        )
    out_path = OUTPUTS_DIR / "cobertura_fred.md"
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def refresh_fred(catalog: dict | None = None, key: str | None = None) -> tuple[list[dict], list[str]]:
    catalog = catalog or load_catalog()
    key = key or api_key()
    today = pd.Timestamp.now().normalize()
    coverage: list[dict] = []
    failures: list[str] = []

    for code, cfg in catalog["series"].items():
        try:
            series = download_series(code, key)
            save_raw(series, code)
            coverage.append(coverage_row(code, cfg, series, today))
            print(f"  OK {code}: {series.notna().sum()} obs hasta {series.dropna().index.max().date()}")
        except Exception as exc:
            failures.append(f"{code}: {exc}")
            print(f"  FALLO {code}: {exc}")

    report_path = write_coverage_report(coverage)
    print(f"Cobertura -> {report_path}")
    if failures:
        print("Series fallidas:")
        for failure in failures:
            print(f"  - {failure}")
    return coverage, failures


def main() -> None:
    coverage, failures = refresh_fred()
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
