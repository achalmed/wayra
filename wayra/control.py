"""wayra/control.py — el mando de OBS desde la cabina (2026-12-05, tras el EP10 de la radio).

Durante una transmisión nadie debería tener que hacer clic en OBS ni reiniciarlo. La cabina deja ÓRDENES en
`<WAYRA_DIR>/obs/ordenes.json` y el script de OBS (`obs/wayra-cabina.lua`, cargado en la colección de escenas) las
lee cada 0,3 s, las cumple y escribe lo que ve en `<WAYRA_DIR>/obs/estado.json` (escenas, audios, si transmite). Sin
puertos ni contraseñas: solo dos archivos en la carpeta de estado del usuario.

Las órdenes son pocas y cerradas (nada de código ni de rutas libres):

- `escena`: pone una escena al aire (o en la vista previa, si OBS está en modo estudio);
- `silenciar`: silencia o activa una fuente de audio (el micrófono de la cabina, el diputado);
- `recargar`: recarga una fuente de navegador (el diputado en VDO.Ninja, si se quedó sin imagen);
- `reiniciar_video`: vuelve a empezar una fuente de video;
- `vdo`: cambia el código de VDO.Ninja del diputado (cuando él comparte otro enlace);
- `senal_radio`: pone la dirección de la señal en línea de la radio (si el diputado entra por llamada a la radio);
- `captura`: guarda una imagen de lo que está al aire (para comprobar sin mirar la pantalla de OBS).
"""
from __future__ import annotations

import json
import threading
import time
from typing import Annotated, Literal, Union
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from wayra import cabina

Nombre = Annotated[str, StringConstraints(min_length=1, max_length=120, strip_whitespace=True)]
FUENTE_VDO = "Diputado · VDO.Ninja"
# El apoyo (quien abre, da los pases y cierra) habla desde otra ciudad: su voz entra por VDO.Ninja desde su celular.
FUENTE_APOYO = "Apoyo · VDO.Ninja"
FUENTE_RADIO = "Audio · Señal de la radio"
# Cómo ve OBS al diputado: VP8 (el navegador de OBS no siempre decodifica H.264) y la salida limpia de VDO.Ninja.
PARAMETROS_VDO = "codec=vp8&videobitrate=2500&audiobitrate=128&cleanoutput"
# El apoyo, solo audio: no gasta la red del celular en video.
PARAMETROS_APOYO = "novideo&audiobitrate=128&cleanoutput"
VIVO_SEGUNDOS = 5            # el script escribe su estado cada segundo; más de 5 s sin noticias = OBS cerrado
MAX_ORDENES = 40
_candado = threading.Lock()


class _Orden(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Escena(_Orden):
    accion: Literal["escena"]
    escena: Nombre
    vista: Literal["programa", "previa"] = "programa"


class Silenciar(_Orden):
    accion: Literal["silenciar"]
    fuente: Nombre
    valor: bool


class Recargar(_Orden):
    accion: Literal["recargar"]
    fuente: Nombre


class ReiniciarVideo(_Orden):
    accion: Literal["reiniciar_video"]
    fuente: Nombre


class Vdo(_Orden):
    accion: Literal["vdo"]
    codigo: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,64}$")]
    fuente: Nombre = FUENTE_VDO


class SenalRadio(_Orden):
    accion: Literal["senal_radio"]
    url: Annotated[str, StringConstraints(max_length=500, strip_whitespace=True)]
    fuente: Nombre = FUENTE_RADIO

    @field_validator("url")
    @classmethod
    def _http(cls, v: str) -> str:
        partes = urlsplit(v)
        if v and (partes.scheme not in ("http", "https") or not partes.netloc):
            raise ValueError("La señal de la radio es una dirección http:// o https://.")
        return v


class Captura(_Orden):
    accion: Literal["captura"]
    fuente: Nombre | None = None    # sin fuente, lo que está al aire; con ella, esa escena o fuente (la vertical)


Orden = Annotated[Union[Escena, Silenciar, Recargar, ReiniciarVideo, Vdo, SenalRadio, Captura],
                  Field(discriminator="accion")]


class Envio(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ordenes: list[Orden] = Field(min_length=1, max_length=10)


def _carpeta():
    return cabina.directorio() / "obs"


def _para_obs(orden: Orden) -> dict:
    """La orden tal como la entiende el script de OBS (que solo sabe de fuentes y de URL)."""
    if isinstance(orden, Vdo):
        parametros = PARAMETROS_APOYO if orden.fuente == FUENTE_APOYO else PARAMETROS_VDO
        return {"accion": "url", "fuente": orden.fuente, "url": f"https://vdo.ninja/?view={orden.codigo}&{parametros}"}
    if isinstance(orden, SenalRadio):
        return {"accion": "entrada", "fuente": orden.fuente, "url": orden.url}
    return orden.model_dump(exclude_none=True)


def enviar(envio: Envio) -> list[int]:
    """Agrega las órdenes a la cola (las últimas 40) y devuelve sus números."""
    ruta = _carpeta() / "ordenes.json"
    with _candado:
        try:
            cola = json.loads(ruta.read_text(encoding="utf-8")).get("ordenes", [])
        except (FileNotFoundError, ValueError):
            cola = []
        siguiente = max((o.get("id", 0) for o in cola), default=0) + 1
        nuevas = [{"id": siguiente + i, "creada": time.time(), **_para_obs(o)} for i, o in enumerate(envio.ordenes)]
        cabina.escribir_json(ruta, {"ordenes": (cola + nuevas)[-MAX_ORDENES:]})
    return [o["id"] for o in nuevas]


def estado() -> dict:
    """Lo que el script de OBS vio por última vez, con `vivo` (OBS abierto y el script respondiendo)."""
    try:
        visto = json.loads((_carpeta() / "estado.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        visto = {}
    actualizado = visto.get("actualizado") or 0
    return {**visto, "vivo": bool(actualizado) and time.time() - actualizado < VIVO_SEGUNDOS,
            "fuente_vdo": FUENTE_VDO, "fuente_apoyo": FUENTE_APOYO, "fuente_radio": FUENTE_RADIO}
