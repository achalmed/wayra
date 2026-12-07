"""tests/test_wayra.py — el kit de transmisiones (proyecto Wayra, editores E1; fase 10.2b, 2026-10-20): su API sirve
las piezas del kit de OBS EN LÍNEA y los tokens del kit común, sin salir de sus carpetas, y las rutas relativas de cada
pieza (`../_base/obs.css`, `../../tokens/tokens.css`…) llegan a algo que la API sirve.
"""
import json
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


def test_sirve_el_catalogo_y_las_piezas_en_linea(cliente):
    assert cliente.get(BASE + "catalogo.json").headers["content-type"].startswith("application/json")
    r = cliente.get(BASE + "rotulos/diputado.html")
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


def test_el_catalogo_nombra_piezas_y_campos_que_existen():
    """El panel (web/src/paginas/Transmisiones.tsx) arma cada URL desde `kit/catalogo.json`: cada pieza existe en el kit
    y cada campo es un parámetro que la pieza lee (`data-param` o `p("…")` de su guion)."""
    import json
    kit = Path(wayra_config.kit())
    catalogo = json.loads((kit / "catalogo.json").read_text(encoding="utf-8"))
    nombres = {c["nombre"] for c in catalogo["categorias"]}
    assert len(catalogo["piezas"]) >= 20
    for p in catalogo["piezas"]:
        assert p["categoria"] in nombres, p["archivo"]
        html = (kit / p["archivo"]).read_text(encoding="utf-8")
        for c in p["campos"]:
            assert re.search(rf"""data-param=["']{c['clave']}["']|["']{c['clave']}["']""", html), (p["archivo"], c["clave"])


# --- los textos del despacho salen del perfil de marca (2026-11-14) -------------------------------------------------

def _app():
    app = FastAPI()
    app.include_router(obs.router)
    return TestClient(app)


def test_perfil_sin_identidad_perfil_da_los_neutros(monkeypatch):
    monkeypatch.setattr(wayra_config.config, "identidad_perfil", "")
    r = _app().get("/api/obs/perfil")
    assert r.status_code == 200 and r.json()["textos"] == wayra_config.TEXTOS_NEUTROS


def test_perfil_da_sus_textos_y_nunca_sus_rutas(monkeypatch, tmp_path):
    perfil = tmp_path / "perfil.json"
    perfil.write_text(json.dumps({"organizacion": "Despacho X", "titular": {"nombre": "ANA PÉREZ", "rol": "Diputada"},
                                  "region": "Región X", "lema": "", "textos": {"programa": "Hablemos", "Malo!": "x"},
                                  "rutas": {"banco": "/secreto/banco"}}), encoding="utf-8")
    monkeypatch.setattr(wayra_config.config, "identidad_perfil", str(perfil))
    t = _app().get("/api/obs/perfil").json()["textos"]
    assert (t["titular"], t["cargo"], t["organizacion"], t["region"]) == ("ANA PÉREZ", "Diputada", "Despacho X", "Región X")
    assert t["lema"] == wayra_config.TEXTOS_NEUTROS["lema"]          # vacío en el perfil: el neutro
    assert t["programa"] == "Hablemos" and "Malo!" not in t
    assert "/secreto" not in json.dumps(t) and "rutas" not in t and "banco" not in t


def test_perfil_ilegible_da_los_neutros(monkeypatch, tmp_path):
    perfil = tmp_path / "perfil.json"
    perfil.write_text("{no es json", encoding="utf-8")
    monkeypatch.setattr(wayra_config.config, "identidad_perfil", str(perfil))
    assert wayra_config.textos_del_perfil() == wayra_config.TEXTOS_NEUTROS


def test_ninguna_pieza_escribe_un_texto_del_despacho():
    """Lo del despacho va en marcadores {{…}}; los neutros solo viven en obs.js y en config.py, y los marcadores que usan
    las piezas son todos conocidos."""
    kit = wayra_config.kit()
    neutros = [v for k, v in wayra_config.TEXTOS_NEUTROS.items() if k not in ("region", "sede", "institucion")]
    escritos, desconocidos = [], set()
    for archivo in sorted(kit.rglob("*.html")):
        texto = archivo.read_text(encoding="utf-8")
        escritos += [f"{archivo.relative_to(kit)}: {n}" for n in neutros + ["NOMBRE DEL TITULAR", "Despacho del diputado"]
                     if n in texto]
        desconocidos |= set(re.findall(r"\{\{(\w+)\}\}", texto)) - set(wayra_config.TEXTOS_NEUTROS)
    assert not escritos, escritos
    assert not desconocidos, desconocidos


def test_obs_js_tiene_los_mismos_neutros():
    js = (wayra_config.kit() / "_base" / "obs.js").read_text(encoding="utf-8")
    for clave, valor in wayra_config.TEXTOS_NEUTROS.items():
        assert f'{clave}: "{valor}"' in js, clave


def test_catalogo_los_campos_del_perfil_arrancan_vacios():
    catalogo = json.loads((wayra_config.kit() / "catalogo.json").read_text(encoding="utf-8"))
    del_perfil = [(p["archivo"], c["clave"]) for p in catalogo["piezas"] for c in p["campos"] if c.get("perfil")]
    assert ("rotulos/diputado.html", "nombre") in del_perfil
    assert all(not c.get("ejemplo") for p in catalogo["piezas"] for c in p["campos"] if c.get("perfil"))


def test_cabina_publica_solo_con_permiso_y_persiste_por_fuente(tmp_path, monkeypatch):
    from fastapi import HTTPException, Request
    from tiqsi.puertos import solo_administrador

    monkeypatch.setattr(wayra_config.config, "wayra_dir", str(tmp_path))
    app = FastAPI()
    app.include_router(obs.router)

    def acceso(request: Request):
        if request.headers.get("authorization") != "Bearer administrador":
            raise HTTPException(403, "Solo administradores")

    app.dependency_overrides[solo_administrador] = acceso
    base = "/api/obs/cabina"
    registro = {"visible": True, "campos": {"kicker": "ANÁLISIS", "tema": "Un tema", "bajada": ""}}
    cabeceras = {"Authorization": "Bearer administrador"}

    with TestClient(app) as cliente:
        assert cliente.get(base).status_code == 403
        assert cliente.put(f"{base}/tema", json=registro).status_code == 403
        assert cliente.get(f"{base}/tema").json()["visible"] is False
        assert cliente.get(f"{base}/desconocida").status_code == 404
        assert cliente.put(f"{base}/tema", headers=cabeceras, json={
            **registro, "campos": {"tema": "Incompleto"},
        }).status_code == 422
        assert cliente.put(f"{base}/tema", headers=cabeceras, json={
            **registro, "campos": {**registro["campos"], "tema": " "},
        }).status_code == 422
        publicado = cliente.put(f"{base}/tema", headers=cabeceras, json=registro)
        assert publicado.status_code == 200
        revision = publicado.json()["revision"]

    with TestClient(app) as cliente:
        respuesta = cliente.get(f"{base}/tema")
        assert respuesta.json() == {**registro, "revision": revision, "archivo": "rotulos/tema.html"}
        assert respuesta.headers["Cache-Control"] == "no-store"
        assert cliente.get(f"{base}/participacion").json()["visible"] is False
        oculto = cliente.put(f"{base}/tema", headers=cabeceras, json={**registro, "visible": False})
        assert oculto.status_code == 200 and oculto.json()["revision"] != revision
        assert cliente.get(f"{base}/tema").json()["campos"] == {}
        panel = {fuente["id"]: fuente["estado"] for fuente in cliente.get(base, headers=cabeceras).json()}
        assert panel["tema"]["campos"] == registro["campos"]
