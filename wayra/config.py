"""wayra/config.py — la configuración PROPIA del kit de transmisiones (Wayra; nació en Qillqa el 2026-10-20 y salió a su
repositorio el 2026-10-21). No depende de nada de Qillqa.

- WAYRA_KIT: la carpeta del kit (rótulos, tarjetas, overlays y pantallas para OBS); por omisión, el de este repositorio
  (`kit/`, que vino de Unancha);
- UNANCHA_DIR: la identidad común, de la que el kit toma sus colores y su letra (`tokens/tokens.css`);
- IDENTIDAD_PERFIL: el perfil de marca de la entidad (`perfil.json`, el mismo del estudio de Prensa), del que salen los
  textos de los marcadores `{{titular}}`, `{{cargo}}`, `{{region}}`… de las piezas (`textos_del_perfil`);
- WAYRA_DIR: carpeta de estado de la cabina (en modo solo, también sus cuentas);
- WAYRA_VIDEOS: carpeta de las ranuras de video que la cabina descarga por enlace (por omisión, `~/Videos/wayra`);
- WAYRA_MARCA: carpeta de las imágenes de marca que las piezas pueden mostrar (retratos, logotipos, consignas). Por
  omisión, la de la mediateca del anfitrión (`$MEDIATECA_DIR/marca`, o `<Imágenes>/mediateca/marca`): Wayra solo
  las sirve, nunca las copia ni las trae en su código.
- WAYRA_OBS: la carpeta de configuración de OBS, de la que Wayra LEE la colección de escenas activa (qué páginas y
  textos usa cada escena); por omisión, la de OBS en Flatpak o `~/.config/obs-studio`.
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path

from pydantic_settings import BaseSettings

log = logging.getLogger(__name__)

# El kit de este repositorio (kit/, que vino de Unancha).
KIT_POR_OMISION = Path(__file__).resolve().parents[1] / "kit"


class ConfigWayra(BaseSettings):
    wayra_kit: str = ""
    unancha_dir: str = ""
    wayra_dir: str = ""
    wayra_videos: str = ""
    wayra_marca: str = ""
    wayra_obs: str = ""
    identidad_perfil: str = ""


config = ConfigWayra()


def kit() -> Path:
    return Path(config.wayra_kit) if config.wayra_kit else KIT_POR_OMISION


def marca() -> Path:
    """Las imágenes de marca: WAYRA_MARCA, o la carpeta `marca` de la mediateca del anfitrión."""
    import os

    if config.wayra_marca:
        return Path(config.wayra_marca).expanduser()
    if os.environ.get("MEDIATECA_DIR"):
        return Path(os.environ["MEDIATECA_DIR"]).expanduser() / "marca"
    imagenes = Path(os.environ["PICTURES_DIR"]).expanduser() if os.environ.get("PICTURES_DIR") else Path.home() / "Pictures"
    return imagenes / "mediateca" / "marca"


def tokens() -> Path | None:
    return Path(config.unancha_dir) / "tokens" if config.unancha_dir else None


# Los marcadores de las piezas y sus textos neutros: los mismos de las plantillas de Unancha (`plantillas/base/perfil.js`),
# del estudio de Prensa (`TEXTOS_NEUTROS`) y de `kit/_base/obs.js`.
TEXTOS_NEUTROS = {"titular": "Nombre Apellido", "cargo": "Cargo o circunscripción", "organizacion": "Nombre de la entidad",
                  "region": "Región", "sede": "Ciudad", "lugar": "Lugar del evento", "lema": "Lema de la entidad",
                  "institucion": "Institución", "entidad": "Entidad u organismo", "correo": "correo@institucion.gob",
                  "web": "www.institucion.gob"}


def textos_del_perfil() -> dict[str, str]:
    """Los textos de los marcadores desde el perfil de marca (`titular.nombre`, `titular.rol`, `organizacion`, `region`,
    `sede`, `lugar`, `lema`, `institucion`, `entidad`, `correo`, `web` y su bloque `textos`), con los neutros de reserva.

    Solo textos: las `rutas` del perfil nunca salen de aquí. Sin perfil, o con uno ilegible, los neutros.
    """
    out = dict(TEXTOS_NEUTROS)
    if not config.identidad_perfil:
        return out
    ruta = Path(config.identidad_perfil).expanduser()
    try:
        perfil = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        log.warning("No se pudo leer el perfil de marca (IDENTIDAD_PERFIL): %s", e)
        return out
    if not isinstance(perfil, dict):
        return out
    titular = perfil.get("titular") if isinstance(perfil.get("titular"), dict) else {}
    for clave, valor in (("titular", titular.get("nombre")), ("cargo", titular.get("rol")),
                         *((k, perfil.get(k)) for k in ("organizacion", "region", "sede", "lugar", "lema", "institucion",
                                                        "entidad", "correo", "web"))):
        if isinstance(valor, str) and valor.strip():
            out[clave] = valor.strip()
    textos = perfil.get("textos") if isinstance(perfil.get("textos"), dict) else {}
    for clave, valor in textos.items():
        if isinstance(valor, str) and re.fullmatch(r"[a-z_]{1,40}", clave):
            out[clave] = valor
    return out
