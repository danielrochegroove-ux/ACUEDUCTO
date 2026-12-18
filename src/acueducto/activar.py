"""Activador unico de ACUEDUCTO.

Corre la cadena completa en orden, tanto desde el .bat de Windows como desde
la web de Render. Si un paso falla, se detiene y devuelve error; nunca sigue
con datos viejos como si nada.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

PASOS = [
    "acueducto.ingest.fred",
    "acueducto.ingest.cot",
    "acueducto.ingest.prices",
    "acueducto.panel",
    "acueducto.verificar",
    "acueducto.diagnostico",
    "acueducto.semaforo",
    "acueducto.historia",
    "acueducto.prueba",
    "acueducto.informe",
]


def entorno() -> dict[str, str]:
    env = dict(os.environ)
    src = str(ROOT / "src")
    actual = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = src if not actual else src + os.pathsep + actual
    return env


def correr_paso(paso: str, env: dict[str, str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", paso],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=1800,
        env=env,
    )


def ejecutar(stream=None) -> tuple[bool, str]:
    env = entorno()
    salida_total: list[str] = []
    for paso in PASOS:
        resultado = correr_paso(paso, env)
        bloque = (resultado.stdout or "") + (resultado.stderr or "")
        encabezado = f"[{paso}] salida={resultado.returncode}"
        salida_total.append(encabezado)
        if bloque.strip():
            salida_total.append(bloque.rstrip())
        if stream is not None:
            print(encabezado, file=stream)
            if bloque.strip():
                print(bloque.rstrip(), file=stream)
            stream.flush()
        if resultado.returncode != 0:
            return False, "\n".join(salida_total)
    return True, "\n".join(salida_total)


def main() -> None:
    exito, _log = ejecutar(stream=sys.stdout)
    if not exito:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
