"""wayra/videos.py — los videos que se pasan en la transmisión, por enlace (2026-12-05, tras el EP10 de la radio).

Faltando quince minutos para empezar, el diputado pidió pasar tres videos publicados en Facebook. OBS no reproduce
un enlace de Facebook: hay que descargarlo y cargarlo como archivo. La cabina lo hace en un paso: se pega el enlace en
una RANURA (1, 2 o 3) y Wayra lo descarga con yt-dlp (hasta 720p, mp4) a `<WAYRA_VIDEOS>/ranura-N.mp4`. En OBS, las
escenas «Video 1», «Video 2» y «Video 3» ya apuntan a esos archivos y los vuelven a abrir cada vez que salen al aire:
cambiar el video de una ranura no toca OBS.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

from wayra import cabina
from wayra.config import config

RANURAS = (1, 2, 3)
FORMATO = "b[height<=720][ext=mp4]/b[height<=720]/bv*[height<=720]+ba/b"
LIMITE_SEGUNDOS = 15 * 60
_PROGRESO = re.compile(r"\[download\]\s+(\d+(?:\.\d+)?)%")
_en_curso: dict[int, threading.Thread] = {}
_candado = threading.Lock()


class Pedido(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: Annotated[str, StringConstraints(min_length=8, max_length=800, strip_whitespace=True)]

    @field_validator("url")
    @classmethod
    def _http(cls, v: str) -> str:
        partes = urlsplit(v)
        if partes.scheme not in ("http", "https") or not partes.netloc:
            raise ValueError("Pega el enlace completo del video (https://…).")
        return v


def carpeta() -> Path:
    """Donde viven las ranuras: WAYRA_VIDEOS o `~/Videos/wayra`."""
    return Path(config.wayra_videos).expanduser() if config.wayra_videos else Path.home() / "Videos" / "wayra"


def archivo(ranura: int) -> Path:
    return carpeta() / f"ranura-{ranura}.mp4"


def _ruta_estado(ranura: int) -> Path:
    return cabina.directorio() / "videos" / f"ranura-{ranura}.json"


def leer(ranura: int) -> dict:
    try:
        estado = json.loads(_ruta_estado(ranura).read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        estado = {"estado": "vacia"}
    video = archivo(ranura)
    if estado.get("estado") in (None, "vacia") and video.is_file():
        estado = {"estado": "lista", "titulo": "(archivo de la ranura)"}
    if estado.get("estado") == "descargando" and ranura not in _en_curso:
        estado = {**estado, "estado": "error", "error": "La descarga se interrumpió (se reinició el servidor)."}
    estado["ranura"] = ranura
    estado["existe"] = video.is_file()
    return estado


def todas() -> list[dict]:
    return [leer(r) for r in RANURAS]


def _guardar(ranura: int, **datos) -> None:
    cabina.escribir_json(_ruta_estado(ranura), datos)


def _trabajo(ranura: int, url: str, ytdlp: str) -> None:
    temporal = carpeta() / f".descarga-{ranura}"
    shutil.rmtree(temporal, ignore_errors=True)
    temporal.mkdir(parents=True, exist_ok=True)
    inicio = time.time()
    orden = [ytdlp, "--no-playlist", "--newline", "--no-warnings", "-f", FORMATO, "--merge-output-format", "mp4",
             "-o", str(temporal / "video.%(ext)s"), "--print", "before_dl:%(title)s\t%(duration)s", "--no-simulate", url]
    titulo, duracion, ultimo = "", None, 0.0
    try:
        proceso = subprocess.Popen(orden, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for linea in proceso.stdout:  # type: ignore[union-attr]
            if "\t" in linea and not titulo:
                titulo, _, segs = linea.strip().partition("\t")
                duracion = float(segs) if segs.replace(".", "", 1).isdigit() else None
            elif (m := _PROGRESO.search(linea)) and time.time() - ultimo > 1:
                ultimo = time.time()
                _guardar(ranura, estado="descargando", url=url, titulo=titulo, progreso=float(m.group(1)), inicio=inicio)
            if time.time() - inicio > LIMITE_SEGUNDOS:
                proceso.kill()
                raise RuntimeError("La descarga tardó más de 15 minutos.")
        if proceso.wait() != 0:
            raise RuntimeError("yt-dlp no pudo descargar ese enlace (¿es público?).")
        hecho = sorted(temporal.glob("video.*"), key=lambda p: p.stat().st_size, reverse=True)
        if not hecho:
            raise RuntimeError("yt-dlp terminó sin dejar el video.")
        hecho[0].replace(archivo(ranura))
        _guardar(ranura, estado="lista", url=url, titulo=titulo or url, duracion=duracion,
                 bytes=archivo(ranura).stat().st_size, segundos=round(time.time() - inicio, 1))
    except Exception as e:  # noqa: BLE001 — cualquier fallo se muestra en la cabina, no tumba el servidor
        _guardar(ranura, estado="error", url=url, titulo=titulo, error=str(e))
    finally:
        shutil.rmtree(temporal, ignore_errors=True)
        with _candado:
            _en_curso.pop(ranura, None)


def descargar(ranura: int, pedido: Pedido) -> dict:
    """Empieza la descarga en segundo plano y devuelve el estado de la ranura."""
    if ranura not in RANURAS:
        raise ValueError("Las ranuras son 1, 2 y 3.")
    ytdlp = shutil.which("yt-dlp")
    if not ytdlp:
        raise RuntimeError("Falta yt-dlp en este equipo.")
    with _candado:
        if ranura in _en_curso:
            raise RuntimeError("Esa ranura ya está descargando.")
        carpeta().mkdir(parents=True, exist_ok=True)
        _guardar(ranura, estado="descargando", url=pedido.url, titulo="", progreso=0.0, inicio=time.time())
        hilo = threading.Thread(target=_trabajo, args=(ranura, pedido.url, ytdlp), daemon=True,
                                name=f"wayra-video-{ranura}")
        _en_curso[ranura] = hilo
        hilo.start()
    return leer(ranura)
