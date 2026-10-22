"""wayra/config.py — la configuración PROPIA del kit de transmisiones (Wayra; nació en Qillqa el 2026-10-20 y salió a su
repositorio el 2026-10-21). No depende de nada de Qillqa.

- WAYRA_KIT: la carpeta del kit (rótulos, tarjetas, overlays y pantallas para OBS); por omisión, el de este repositorio
  (`kit/`, que vino de Unancha);
- UNANCHA_DIR: la identidad común, de la que el kit toma sus colores y su letra (`tokens/tokens.css`);
- WAYRA_DIR: solo, su carpeta (sus cuentas).
"""
from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings

# El kit de este repositorio (kit/, que vino de Unancha).
KIT_POR_OMISION = Path(__file__).resolve().parents[1] / "kit"


class ConfigWayra(BaseSettings):
    wayra_kit: str = ""
    unancha_dir: str = ""
    wayra_dir: str = ""


config = ConfigWayra()


def kit() -> Path:
    return Path(config.wayra_kit) if config.wayra_kit else KIT_POR_OMISION


def tokens() -> Path | None:
    return Path(config.unancha_dir) / "tokens" if config.unancha_dir else None
