"""wayra/api.py — la API del kit de transmisiones (Wayra): sirve el kit de OBS para que OBS lo
cargue como Fuente de navegador por su URL (con los textos en la consulta: `?nombre=…&rol=…`).

- `GET /api/obs/video/obs-studio/{ruta}`: una pieza del kit (`index.html` es el panel que arma y copia la URL de cada una);
- `GET /api/obs/tokens/{archivo}`: los colores y la letra del kit común (Unancha, `tokens/tokens.css`).

Las rutas imitan las del repo de origen para que las rutas relativas del kit (`../_base/obs.css`,
`../../tokens/tokens.css`, `../../../tokens/tokens.css`) resuelvan sin tocar ni un archivo. Públicas: OBS no inicia
sesión, y el kit no lleva datos (los textos llegan por la URL).
"""
from __future__ import annotations

import mimetypes
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from wayra import config as cfg

router = APIRouter(prefix="/api/obs", tags=["obs"])

TIPOS = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".md": "text/markdown; charset=utf-8"}


def _dentro(raiz: Path, ruta: str) -> Path:
    """La ruta pedida, solo si queda DENTRO de `raiz` y existe (nada de «..» hacia fuera)."""
    base = raiz.resolve()
    destino = (base / ruta).resolve()
    if base not in destino.parents or not destino.is_file():
        raise HTTPException(404, "No existe en el kit.")
    return destino


def _enviar(ruta: Path) -> FileResponse:
    # En línea (OBS y el panel las muestran) y revalidadas: un cambio del kit se ve al refrescar la fuente.
    tipo = TIPOS.get(ruta.suffix.lower()) or mimetypes.guess_type(ruta.name)[0] or "application/octet-stream"
    return FileResponse(ruta, media_type=tipo, headers={"Cache-Control": "no-cache"})


@router.get("/video/obs-studio/{ruta:path}")
async def pieza(ruta: str) -> FileResponse:
    return _enviar(_dentro(cfg.kit(), ruta or "index.html"))


@router.get("/tokens/{archivo}")
async def tokens(archivo: str) -> FileResponse:
    raiz = cfg.tokens()
    if raiz is None:
        raise HTTPException(404, "Sin el kit común (UNANCHA_DIR): el kit de OBS no tiene sus colores.")
    return _enviar(_dentro(raiz, archivo))
