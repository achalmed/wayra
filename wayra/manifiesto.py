"""wayra/manifiesto.py — el manifiesto del kit de transmisiones (Wayra): el mismo dentro de Qillqa y solo.

El kit de OBS (rótulos, tarjetas, overlays y pantallas que OBS carga como Fuente de navegador) vino de Unancha con el
estudio y vive en `kit/`. Este módulo lo sirve por su API (`wayra/api.py`) y lo muestra en su pantalla (su
panel arma la URL de cada pieza para pegarla en OBS). Sin base de datos y sin necesitar nada del anfitrión: los colores
y la letra salen del kit común (Unancha, UNANCHA_DIR). En E5, Prensa lo reúne con los otros tres editores.
"""
from __future__ import annotations

from tiqsi import Manifiesto

from wayra import api as obs

VERSION = "0.1.0"

MANIFIESTO = Manifiesto(
    id="obs", nombre="Kit de transmisiones", version=VERSION, contrato="^0.1",
    routers=[obs.router],
    # Los prefijos con que se apaga (los del registro de módulos encendibles, servicios/modulos.py).
    prefijos=("/api/obs",), publico=True,
)
