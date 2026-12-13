"""Web privada de ACUEDUCTO — abrir el link = informe nuevo.

Todo queda protegido por el token de la URL (variable ACUEDUCTO_TOKEN en
Render). Al abrir el link principal, la web verifica la edad del informe:
si es viejo, regenera la cadena completa en segundo plano y la página salta
sola al informe nuevo. Sin caché: cada apertura descarga del servidor.
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
INFORME = ROOT / "outputs" / "informe_viernes.html"

app = FastAPI(title="ACUEDUCTO")

_lock = threading.Lock()
_estado = {"corriendo": False, "ultima": None, "exito": None, "log": ""}

GRACIA_SEGUNDOS = 15 * 60

PASOS = [
    "acueducto.ingest.fred",
    "acueducto.ingest.prices",
    "acueducto.panel",
    "acueducto.diagnostico",
    "acueducto.historia",
    "acueducto.prueba",
    "acueducto.informe",
]

NO_STORE = {"Cache-Control": "no-store, no-cache, must-revalidate"}

CSS = (
    ":root{color-scheme:dark}body{background:#070b10;color:#e8eef5;"
    "font-family:Georgia,serif;margin:0;padding:40px 20px;line-height:1.6}"
    ".caja{max-width:640px;margin:0 auto;background:#101820;border:1px solid #253241;"
    "border-radius:12px;padding:28px}h1{font-size:22px;margin:0 0 8px}"
    ".muted{color:#94a3b8}a{color:#38bdf8}pre{background:#081018;border:1px solid #253241;"
    "border-radius:8px;padding:12px;font-size:12px;white-space:pre-wrap;overflow-x:auto}"
    ".franja{background:#1a2a3a;border:1px solid #38bdf8;border-radius:8px;"
    "padding:10px 14px;margin-bottom:14px;font-family:Inter,sans-serif;font-size:14px}"
)


def _token_valido(token: str | None) -> bool:
    esperado = os.environ.get("ACUEDUCTO_TOKEN", "")
    return bool(esperado) and token == esperado


def _verificar_token(token: str | None = Query(default=None)) -> None:
    if not _token_valido(token):
        raise HTTPException(status_code=403, detail="token inválido")


def _edad_informe_segundos() -> float | None:
    if not INFORME.exists():
        return None
    return time.time() - INFORME.stat().st_mtime


def _correr_cadena() -> None:
    with _lock:
        if _estado["corriendo"]:
            return
        _estado["corriendo"] = True
        _estado["exito"] = None
        _estado["log"] = ""
    try:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(SRC)
        for paso in PASOS:
            resultado = subprocess.run(
                [sys.executable, "-m", paso],
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=1800,
                env=env,
            )
            cola = ((resultado.stdout or "") + (resultado.stderr or ""))[-2500:]
            _estado["log"] += f"[{paso}] salida={resultado.returncode}\n{cola}\n"
            if resultado.returncode != 0:
                _estado["exito"] = False
                break
        else:
            _estado["exito"] = True
    except Exception as exc:
        _estado["log"] += f"ERROR INESPERADO: {exc}\n"
        _estado["exito"] = False
    finally:
        _estado["ultima"] = datetime.now(timezone.utc).isoformat()
        _estado["corriendo"] = False


def _script_polling(token: str) -> str:
    return (
        "<script>"
        f"const token='{token}';"
        "async function poll(){try{const r=await fetch('/estado?token='+token,"
        "{cache:'no-store'});const e=await r.json();"
        "if(!e.corriendo&&e.exito===true){location.href='/informe?token='+token;return;}"
        "}catch(err){}setTimeout(poll,10000);}poll();"
        "</script>"
    )


def _pagina_espera(token: str, mensaje: str) -> HTMLResponse:
    return HTMLResponse(
        "<!doctype html><meta charset='utf-8'><title>ACUEDUCTO — generando</title>"
        f"<style>{CSS}</style><div class='caja'><h1>ACUEDUCTO</h1>"
        f"<p>{mensaje}</p>"
        "<p class='muted'>No cierres esta pestaña: se actualiza sola.</p>"
        f"<pre id='log'>…</pre></div>{_script_polling(token)}"
        "<script>async function poll2(){try{const r=await fetch('/estado?token='+token,"
        "{cache:'no-store'});const e=await r.json();"
        "if(e.log)document.getElementById('log').textContent=e.log.slice(-2500);"
        "}catch(err){}setTimeout(poll2,10000);}poll2();</script>",
        headers=NO_STORE,
    )


@app.get("/")
def raiz(token: str | None = Query(default=None)) -> HTMLResponse:
    if not _token_valido(token):
        return HTMLResponse(
            "<!doctype html><meta charset='utf-8'><title>ACUEDUCTO</title>"
            f"<style>{CSS}</style><div class='caja'><h1>ACUEDUCTO</h1>"
            "<p class='muted'>Enlace privado. Usá tu link con token.</p></div>",
            headers=NO_STORE,
        )
    edad = _edad_informe_segundos()
    if not INFORME.exists():
        if not _estado["corriendo"]:
            threading.Thread(target=_correr_cadena, daemon=True).start()
        return _pagina_espera(
            token, "El informe todavía no existe. Generando el primero... tarda unos minutos."
        )
    if not _estado["corriendo"] and (edad is None or edad >= GRACIA_SEGUNDOS):
        threading.Thread(target=_correr_cadena, daemon=True).start()

    contenido = INFORME.read_text(encoding="utf-8")
    franja = ""
    if _estado["corriendo"]:
        franja = (
            '<div class="franja">Generando el informe nuevo en este momento... '
            "esta página saltará sola al informe fresco cuando termine.</div>"
        )
    script = _script_polling(token) if _estado["corriendo"] else ""
    contenido = contenido.replace("<main>", f"<main>{franja}") + script
    return HTMLResponse(contenido, headers=NO_STORE)


@app.get("/informe")
def informe(token: str | None = Query(default=None)) -> FileResponse:
    _verificar_token(token)
    if not INFORME.exists():
        raise HTTPException(status_code=404, detail="todavía no hay informe")
    return FileResponse(INFORME, media_type="text/html", headers=NO_STORE)


@app.get("/actualizar")
def actualizar(token: str | None = Query(default=None)) -> HTMLResponse:
    _verificar_token(token)
    if _estado["corriendo"]:
        return _pagina_espera(token, "La cadena ya está corriendo. Esta página se refresca sola.")
    threading.Thread(target=_correr_cadena, daemon=True).start()
    return _pagina_espera(token, "Generando el informe... tarda unos minutos.")


@app.get("/estado")
def estado(token: str | None = Query(default=None)) -> JSONResponse:
    _verificar_token(token)
    return JSONResponse(_estado, headers=NO_STORE)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
