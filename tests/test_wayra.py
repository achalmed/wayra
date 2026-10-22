"""tests/test_wayra.py — el kit de transmisiones (proyecto Wayra, editores E1; fase 10.2b, 2026-10-20): su API sirve
las piezas del kit de OBS EN LÍNEA y los tokens del kit común, sin salir de sus carpetas, y las rutas relativas de cada
pieza (`../_base/obs.css`, `../../tokens/tokens.css`…) llegan a algo que la API sirve.
"""
import re
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from wayra import api as obs
from wayra import config as wayra_config

UNANCHA = Path(__file__).resolve().parents[2] / "unancha"   # la hermana en ~/Documents
BASE = "/api/obs/video/obs-studio/"


@pytest.fixture
def cliente(monkeypatch):
    if not (UNANCHA / "tokens" / "tokens.css").is_file():
        pytest.skip("sin Unancha en esta máquina")
    monkeypatch.setattr(wayra_config.config, "unancha_dir", str(UNANCHA))
    app = FastAPI()
    app.include_router(obs.router)
    return TestClient(app)


def test_sirve_el_panel_y_las_piezas_en_linea(cliente):
    r = cliente.get(BASE + "index.html")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert "attachment" not in r.headers.get("content-disposition", "")
    assert cliente.get(BASE + "_base/obs.css").headers["content-type"].startswith("text/css")
    assert cliente.get("/api/obs/tokens/tokens.css").status_code == 200


def test_no_sale_de_sus_carpetas(cliente):
    for ruta in (BASE + "../../../backend/app/main.py", BASE + "..%2F..%2Fmain.py", "/api/obs/tokens/..%2Fcolors.json",
                 BASE + "no-existe.html"):
        assert cliente.get(ruta).status_code == 404, ruta


def test_las_rutas_relativas_de_cada_pieza_llegan(cliente):
    """Cada href/src/url() relativo del kit, resuelto desde la URL de su pieza, es algo que la API sirve."""
    kit = wayra_config.kit()
    faltan = []
    for archivo in sorted(kit.rglob("*")):
        if archivo.suffix not in (".html", ".css"):
            continue
        texto = archivo.read_text(encoding="utf-8")
        refs = re.findall(r'(?:href|src)="([^"#?:]+)"', texto) + re.findall(r'url\("?([^")#?:]+)"?\)', texto)
        base = BASE + archivo.relative_to(kit).as_posix()
        for ref in refs:
            if ref.startswith(("/", "data", "$")) or "{" in ref:
                continue
            destino = Path(base).parent.joinpath(ref).as_posix()
            partes = []
            for p in destino.split("/"):
                if p == "..":
                    partes.pop()
                elif p not in ("", "."):
                    partes.append(p)
            url = "/" + "/".join(partes)
            if cliente.get(url).status_code != 200:
                faltan.append(f"{archivo.relative_to(kit)} → {ref} ({url})")
    assert not faltan, "\n".join(faltan)


def test_el_kit_no_trae_datos_del_despacho():
    """El kit es reutilizable (y será demo pública): sus textos por omisión son neutros (Región, Ciudad…), como los de las
    plantillas del editor (`TEXTOS_NEUTROS` del estudio); lo propio de un despacho llega por la URL."""
    vetados = re.compile(r"Ayacucho|Huamanga|SUTEP|DIPUTADO DE LA REPÚBLICA|CÁMARA DE DIPUTADOS", re.I)
    con = [str(f.relative_to(wayra_config.kit())) for f in wayra_config.kit().rglob("*")
           if f.is_file() and f.suffix in (".html", ".css", ".js", ".md") and vetados.search(f.read_text(encoding="utf-8"))]
    assert con == [], con
