"""wayra/sola.py — el kit de transmisiones SOLO: sin Qillqa, con el anfitrión mínimo de Tiqsi (Wayra). Sin base de
datos: el kit son páginas, y sus colores y su letra salen del kit común (Unancha).

    WAYRA_DIR=…  UNANCHA_DIR=…  JWT_SECRET=<32 o más caracteres> \\
      .venv/bin/uvicorn wayra.sola:app --port 8036

Las cuentas (para el panel) viven en WAYRA_CUENTAS (por omisión <WAYRA_DIR>/cuentas.json); las piezas, como en Qillqa,
son públicas para que OBS las cargue.
"""
from __future__ import annotations

import os
from pathlib import Path

from tiqsi.minimo import crear_app

from wayra.config import config
from wayra.manifiesto import MANIFIESTO

if not config.wayra_dir:
    raise SystemExit("El kit de transmisiones solo necesita su carpeta (sus cuentas): WAYRA_DIR.")
secreto = os.environ.get("JWT_SECRET", "")
if not secreto:
    raise SystemExit("El kit de transmisiones solo necesita su secreto: JWT_SECRET (firma las sesiones).")

app = crear_app([MANIFIESTO], nombre="Kit de transmisiones", secreto=secreto,
                cuentas=os.environ.get("WAYRA_CUENTAS") or Path(config.wayra_dir) / "cuentas.json",
                web=os.environ.get("WAYRA_WEB") or None)
