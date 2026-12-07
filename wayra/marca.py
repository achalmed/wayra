"""Las imágenes de marca al aire: qué retrato, consigna o logotipo muestran las escenas, elegido desde la cabina.

Cada pantalla que lleva una imagen de marca la marca con su RANURA (`<img data-ranura="retrato">`) y consulta
`/api/obs/marca-al-aire` cada dos segundos (`kit/_base/obs.js`, `seguirMarca`): elegir otra imagen en la cabina la
cambia al aire sin recargar ni tocar OBS. Por ranura, la elección es una ruta dentro de la carpeta de marca, «» (la que
trae cada escena en su URL) o «ninguna» (la escena se queda sin esa imagen). Las imágenes nunca entran en el repo:
se sirven desde la carpeta de marca (`config.marca()`).
"""
from __future__ import annotations

from pathlib import Path
from typing import NamedTuple
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from wayra import cabina
from wayra.config import marca as carpeta_de_marca

IMAGENES = {".png", ".jpg", ".jpeg", ".webp", ".svg"}
NINGUNA = "ninguna"
MAX_IMAGENES = 1000


class Ranura(NamedTuple):
    titulo: str
    carpeta: str            # la carpeta de la marca que la cabina abre primero
    ayuda: str


RANURAS: dict[str, Ranura] = {
    "retrato": Ranura("Retrato (busto)", "retrato", "En breve y la pantalla de radio (sin video)."),
    "cuerpo": Ranura("Retrato de cuerpo entero", "retrato", "La apertura del programa."),
    "consigna": Ranura("Consigna", "logo", "La tanda, la despedida y el pie del vertical de TikTok."),
    "logo": Ranura("Logotipo", "logo", "La despedida."),
    "programa": Ranura("Logotipo del programa", "logo", "La marca de la esquina, en lugar de la letra del logotipo."),
}


class Eleccion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ranuras: dict[str, str] = Field(max_length=len(RANURAS))

    @field_validator("ranuras")
    @classmethod
    def _conocidas(cls, v: dict[str, str]) -> dict[str, str]:
        if set(v) - set(RANURAS):
            raise ValueError("Ranura desconocida.")
        return {k: (ruta or "").strip() for k, ruta in v.items()}


def _ruta_estado() -> Path:
    return cabina.directorio() / "cabina" / "marca.json"


def leer() -> dict:
    """La elección al aire, con todas las ranuras («» las que no se eligieron)."""
    estado = cabina.leer_json(_ruta_estado()) or {}
    elegidas = estado.get("ranuras") or {}
    return {"ranuras": {r: elegidas.get(r, "") for r in RANURAS}, "revision": estado.get("revision", "inicial")}


def _valida(ruta: str) -> str:
    """Una ruta elegida, si es una imagen que existe DENTRO de la carpeta de marca (o «» o «ninguna»)."""
    if ruta in ("", NINGUNA):
        return ruta
    base = carpeta_de_marca().resolve()
    destino = (base / ruta).resolve()
    if destino.suffix.lower() not in IMAGENES or base not in destino.parents or not destino.is_file():
        raise HTTPException(422, f"No es una imagen de la carpeta de marca: {ruta}")
    return destino.relative_to(base).as_posix()


def elegir(eleccion: Eleccion) -> dict:
    """Cambia solo las ranuras que llegan; las demás quedan como estaban."""
    ranuras = {**leer()["ranuras"], **{r: _valida(v) for r, v in eleccion.ranuras.items()}}
    estado = {"ranuras": ranuras, "revision": uuid4().hex}
    cabina.escribir_json(_ruta_estado(), estado)
    return estado


def imagenes() -> list[dict]:
    """Las imágenes de la carpeta de marca, por carpeta y nombre, para elegirlas en la cabina."""
    base = carpeta_de_marca()
    if not base.is_dir():
        return []
    lista = []
    for archivo in sorted(base.rglob("*")):
        if archivo.is_file() and archivo.suffix.lower() in IMAGENES and not archivo.name.startswith("."):
            relativa = archivo.relative_to(base)
            lista.append({"ruta": relativa.as_posix(), "carpeta": relativa.parts[0] if len(relativa.parts) > 1 else "",
                          "nombre": archivo.stem})
            if len(lista) >= MAX_IMAGENES:
                break
    return lista


def mesa() -> dict:
    """Lo que la cabina necesita: las ranuras, la elección al aire y las imágenes disponibles."""
    return {"ranuras": [{"id": r, "titulo": x.titulo, "carpeta": x.carpeta, "ayuda": x.ayuda} for r, x in RANURAS.items()],
            "estado": leer(), "imagenes": imagenes()}
