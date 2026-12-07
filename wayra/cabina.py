"""Publicación y lectura de las piezas al aire, con un archivo por fuente.

Cada fuente es una pieza del kit que OBS carga UNA vez con su URL fija (`?cabina=<fuente>`) y que, desde entonces,
consulta su estado cada segundo (`kit/_base/obs.js`, `seguirCabina`): publicar, cambiar u ocultar una pieza no toca
OBS. Los rótulos (quién habla, de qué tema), las tarjetas (frase, titular, dato, pregunta, comentario, proyecto), el
cintillo y el modo radio (la pantalla que cubre el video cuando solo hay audio) son todas fuentes de esta cabina.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated, NamedTuple
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, StringConstraints

from wayra.config import config


class Fuente(NamedTuple):
    titulo: str
    archivo: str
    campos: tuple[str, ...]
    principal: str          # el campo sin el cual no se publica
    grupo: str              # cómo la ordena la cabina: rotulos, tarjetas, pantalla


FUENTES: dict[str, Fuente] = {
    "invitado": Fuente("Diputado (nombre y cargo)", "rotulos/entrevistado.html", ("kicker", "nombre", "rol"), "nombre", "rotulos"),
    "tema": Fuente("Tema", "rotulos/tema.html", ("kicker", "tema", "bajada"), "tema", "rotulos"),
    "parlamento": Fuente("Parlamento", "rotulos/tema.html", ("kicker", "tema", "bajada"), "tema", "rotulos"),
    "participacion": Fuente("Participación popular", "rotulos/tema.html", ("kicker", "tema", "bajada"), "tema", "rotulos"),
    "frase": Fuente("Frase en grande", "tarjetas/frase.html", ("texto", "autor"), "texto", "tarjetas"),
    "titular": Fuente("Titular / última hora", "tarjetas/breaking.html", ("etq", "subetq", "titular", "sub"), "titular",
                      "tarjetas"),
    "dato": Fuente("El dato", "tarjetas/dato.html", ("kicker", "cifra", "label", "fuente"), "cifra", "tarjetas"),
    "pregunta": Fuente("Pregunta al público", "tarjetas/pregunta.html", ("etq", "texto"), "texto", "tarjetas"),
    "comentario": Fuente("Comentario destacado", "tarjetas/comentario.html", ("etq", "nombre", "texto"), "texto",
                         "tarjetas"),
    "proyecto": Fuente("Proyecto de ley", "tarjetas/proyecto-ley.html", ("estado", "kicker", "titulo", "meta"), "titulo",
                       "tarjetas"),
    "cintillo": Fuente("Cintillo", "overlays/ticker.html", ("etq", "t1", "t2", "t3"), "t1", "tarjetas"),
    "modo_radio": Fuente("Modo radio (sin video)", "pantallas/modo-radio.html", ("kicker", "titulo", "sub"), "titulo",
                         "pantalla"),
}
Texto = Annotated[str, StringConstraints(max_length=280, strip_whitespace=True)]


class Publicacion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    visible: bool
    campos: dict[str, Texto]


def directorio() -> Path:
    """La carpeta de estado de Wayra: WAYRA_DIR o `$XDG_STATE_HOME/wayra` (por omisión `~/.local/state/wayra`)."""
    if config.wayra_dir:
        return Path(config.wayra_dir)
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "wayra"


def _ruta(fuente: str) -> Path:
    return directorio() / "cabina" / f"{fuente}.json"


def escribir_json(ruta: Path, datos: dict) -> None:
    """Escribe de una vez (archivo temporal y reemplazo): quien lee nunca ve un JSON a medias."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=ruta.parent, delete=False) as archivo:
            temporal = Path(archivo.name)
            json.dump(datos, archivo, ensure_ascii=False)
        temporal.replace(ruta)
    finally:
        if temporal is not None:
            temporal.unlink(missing_ok=True)


def leer_json(ruta: Path) -> dict | None:
    """Un JSON de estado, o None si no existe o quedó ilegible."""
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return None


def leer(fuente: str) -> dict:
    try:
        return json.loads(_ruta(fuente).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"visible": False, "campos": {}, "revision": "inicial"}


def publicar(fuente: str, datos: Publicacion) -> dict:
    estado = {**datos.model_dump(), "revision": uuid4().hex}
    escribir_json(_ruta(fuente), estado)
    return estado
