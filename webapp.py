"""Web privada de ACUEDUCTO — el informe del viernes + botón de actualizar.

Todo queda protegido por el token de la URL (variable ACUEDUCTO_TOKEN en
Render). La cadena completa corre en segundo plano: FRED -> precios ->
panel -> diagnóstico -> historia -> prueba de fuego -> informe.
Sin disco persistente: si el informe no existe o está viejo, se regenera.
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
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

PASOS = [
    "acueducto.ingest.fred",
    "acueducto.ingest.prices",
    "acueducto.panel",
    "acueducto.diagnostico",
    "acueducto.historia",
    "acueducto.prueba",
    "acueducto.informe",
]

CSS = (
    ":root{color-scheme:dark}body{background:#070b10;color:#e8eef5;"
    "font-family:Georgia,serif;margin:0;padding:40px 20px;line-height:1.6}"
    ".caja{max-width:640px;margin:0 auto;background:#101820;border:1px solid #253241;"
    "border-radius:12px;padding:28px}h1{font-size:22px;margin:0 0 8px}"
    ".muted{color:#94a3b8}a{color:#38bdf8}button{background:#38bdf8;color:#06101a;"
    "border:0;border-radius:8px;padding:12px 22px;font-size:16px;font-weight:700;"
    "cursor:pointer}pre{background:#081018;border:1px solid #253241;border-radius:8px;"
    "padding:12px;font-size:12px;white-space:pre-wrap;overflow-x:auto}"
)


def _token_valido(token: str | None) -> bool:
    esperado = os.environ.get("ACUEDUCTO_TOKEN", "")
    return bool(esperado) and token == esperado


def _verificar_token(token: str | None = Query(default=None)) -> None:
    if not _token_valido(token):
        raise HTTPException(status_code=403, detail="token inválido")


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


@app.get("/")
def raiz(token: str | None = Query(default=None)) -> HTMLResponse:
    if not _token_valido(token):
        return HTMLResponse(
            "<!doctype html><meta charset='utf-8'><title>ACUEDUCTO</title>"
            f"<style>{CSS}</style><div class='caja'><h1>ACUEDUCTO</h1>"
            "<p class='muted'>Enlace privado. Usá tu link con token.</p></div>"
        )
    if INFORME.exists():
        contenido = INFORME.read_text(encoding="utf-8")
        contenido = contenido.replace(
            "<main>",
            "<main><div style='text-align:right;font-family:Inter,sans-serif;"
            "font-size:12px;color:#94a3b8;margin-bottom:8px'>"
            f"<a style='color:#38bdf8' href='/actualizar?token={token}'>Actualizar ahora</a>"
            "</div>",
        )
        return HTMLResponse(contenido)
    return HTMLResponse(
        "<!doctype html><meta charset='utf-8'><title>ACUEDUCTO</title>"
        f"<style>{CSS}</style><div class='caja'><h1>ACUEDUCTO</h1>"
        "<p>El informe todavía no existe en este servidor.</p>"
        f"<p><a href='/actualizar?token={token}'>Generar el primer informe</a> "
        "(tarda unos minutos)</p></div>"
    )


@app.get("/informe")
def informe(token: str | None = Query(default=None)) -> FileResponse:
    _verificar_token(token)
    if not INFORME.exists():
        raise HTTPException(status_code=404, detail="todavía no hay informe")
    return FileResponse(INFORME, media_type="text/html")


@app.get("/actualizar")
def actualizar(token: str | None = Query(default=None)) -> HTMLResponse:
    _verificar_token(token)
    if _estado["corriendo"]:
        mensaje = "La cadena ya está corriendo. Esta página se refresca sola."
    else:
        hilo = threading.Thread(target=_correr_cadena, daemon=True)
        hilo.start()
        mensaje = "Generando el informe... tarda unos minutos. No cierres esta pestaña."
    return HTMLResponse(
        "<!doctype html><meta charset='utf-8'><title>ACUEDUCTO — actualizando</title>"
        f"<style>{CSS}</style><div class='caja'><h1>ACUEDUCTO</h1>"
        f"<p>{mensaje}</p>"
        f"<p class='muted'>Estado: <span id='estado'>corriendo</span></p>"
        f"<pre id='log'>…</pre></div>"
        "<script>"
        f"const token='{token}';"
        "async function poll(){try{const r=await fetch('/estado?token='+token);"
        "const e=await r.json();document.getElementById('estado').textContent="
        "e.corriendo?'corriendo':(e.exito===true?'listo':e.exito===false?'falló':'esperando');"
        "if(e.log)document.getElementById('log').textContent=e.log.slice(-2500);"
        "if(!e.corriendo&&e.exito===true){location.href='/informe?token='+token;return;}"
        "}catch(err){}setTimeout(poll,12000);}poll();"
        "</script>"
    )


@app.get("/estado")
def estado(token: str | None = Query(default=None)) -> JSONResponse:
    _verificar_token(token)
    return JSONResponse(_estado)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
