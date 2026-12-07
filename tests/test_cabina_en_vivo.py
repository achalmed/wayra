"""tests/test_cabina_en_vivo.py — la cabina en vivo (2026-12-05, tras el EP10 de la radio): todas sus fuentes existen en
el kit con los mismos campos que el catálogo, el mando de OBS solo acepta sus órdenes cerradas y las deja en la cola que
lee el script de OBS, las ranuras de video descargan por enlace sin tocar OBS y la revisión previa da una línea por
prueba. Sin red: yt-dlp y las pruebas de red se reemplazan.
"""
import json
import os
import stat
import sys
import time
from pathlib import Path

import pytest
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient
from tiqsi.puertos import solo_administrador

from wayra import api as obs
from wayra import cabina, control, previa, videos
from wayra import config as wayra_config

ADMIN = {"Authorization": "Bearer administrador"}


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    monkeypatch.setattr(wayra_config.config, "wayra_dir", str(tmp_path / "estado"))
    monkeypatch.setattr(wayra_config.config, "wayra_videos", str(tmp_path / "videos"))
    monkeypatch.setattr(wayra_config.config, "wayra_obs", str(tmp_path / "sin-obs"))   # nunca el OBS de la máquina
    app = FastAPI()
    app.include_router(obs.router)

    def acceso(request: Request):
        if request.headers.get("authorization") != ADMIN["Authorization"]:
            raise HTTPException(403, "Solo administradores")

    app.dependency_overrides[solo_administrador] = acceso
    with TestClient(app) as c:
        yield c


def test_cada_fuente_de_la_cabina_existe_en_el_kit_con_los_campos_del_catalogo():
    catalogo = {p["archivo"]: p for p in json.loads((wayra_config.kit() / "catalogo.json").read_text(encoding="utf-8"))["piezas"]}
    for nombre, fuente in cabina.FUENTES.items():
        assert (wayra_config.kit() / fuente.archivo).is_file(), nombre
        assert fuente.archivo in catalogo, f"{nombre}: falta en el catálogo"
        claves = {c["clave"] for c in catalogo[fuente.archivo]["campos"]}
        assert set(fuente.campos) <= claves, f"{nombre}: campos que el catálogo no conoce"
        assert fuente.principal in fuente.campos
        html = (wayra_config.kit() / fuente.archivo).read_text(encoding="utf-8")
        for campo in fuente.campos:
            assert f'data-param="{campo}"' in html, f"{nombre}: la pieza no pinta «{campo}»"


def test_la_cabina_lista_las_fuentes_con_su_campo_principal(cliente):
    panel = cliente.get("/api/obs/cabina", headers=ADMIN).json()
    por_id = {f["id"]: f for f in panel}
    assert por_id["frase"]["principal"] == "texto" and por_id["modo_radio"]["grupo"] == "pantalla"
    registro = {"visible": True, "campos": {"texto": "Una frase", "autor": ""}}
    assert cliente.put("/api/obs/cabina/frase", headers=ADMIN, json=registro).status_code == 200
    assert cliente.get("/api/obs/cabina/frase").json()["archivo"] == "tarjetas/frase.html"
    vacio = {"visible": True, "campos": {"texto": " ", "autor": "x"}}
    assert cliente.put("/api/obs/cabina/frase", headers=ADMIN, json=vacio).status_code == 422


def test_el_mando_exige_administrador_y_solo_acepta_sus_ordenes(cliente):
    assert cliente.get("/api/obs/control").status_code == 403
    assert cliente.post("/api/obs/control", json={"ordenes": [{"accion": "escena", "escena": "05"}]}).status_code == 403
    malas = [
        {"accion": "ejecutar", "codigo": "os.execute('rm')"},
        {"accion": "vdo", "codigo": "abc/../x"},
        {"accion": "senal_radio", "url": "file:///etc/passwd"},
        {"accion": "escena", "escena": "05", "extra": 1},
    ]
    for orden in malas:
        assert cliente.post("/api/obs/control", headers=ADMIN, json={"ordenes": [orden]}).status_code == 422, orden
    assert cliente.post("/api/obs/control", headers=ADMIN, json={"ordenes": []}).status_code == 422


def test_las_ordenes_quedan_en_la_cola_que_lee_obs(cliente):
    envio = {"ordenes": [
        {"accion": "escena", "escena": "05 · Tanda publicitaria"},
        {"accion": "silenciar", "fuente": control.FUENTE_VDO, "valor": True},
        {"accion": "vdo", "codigo": "Abc_123"},
    ]}
    ids = cliente.post("/api/obs/control", headers=ADMIN, json=envio).json()["ids"]
    assert ids == [1, 2, 3]
    cola = json.loads((cabina.directorio() / "obs" / "ordenes.json").read_text(encoding="utf-8"))["ordenes"]
    assert [o["accion"] for o in cola] == ["escena", "silenciar", "url"]
    assert cola[2]["url"].startswith("https://vdo.ninja/?view=Abc_123&") and cola[2]["fuente"] == control.FUENTE_VDO
    otra = cliente.post("/api/obs/control", headers=ADMIN, json={"ordenes": [{"accion": "recargar", "fuente": "x"},
                                                                          {"accion": "captura"}]})
    assert otra.json()["ids"] == [4, 5]
    apoyo = {"ordenes": [{"accion": "vdo", "codigo": "ApoyoX1", "fuente": control.FUENTE_APOYO}]}
    cliente.post("/api/obs/control", headers=ADMIN, json=apoyo)
    ultima = json.loads((cabina.directorio() / "obs" / "ordenes.json").read_text(encoding="utf-8"))["ordenes"][-1]
    assert ultima["fuente"] == control.FUENTE_APOYO and "view=ApoyoX1&novideo" in ultima["url"]


def test_el_estado_de_obs_dice_si_el_script_responde(cliente):
    assert cliente.get("/api/obs/control", headers=ADMIN).json()["vivo"] is False
    cabina.escribir_json(cabina.directorio() / "obs" / "estado.json",
                         {"actualizado": time.time(), "programa": "02 · Posición política", "transmitiendo": True})
    visto = cliente.get("/api/obs/control", headers=ADMIN).json()
    assert visto["vivo"] is True and visto["programa"] == "02 · Posición política"
    cabina.escribir_json(cabina.directorio() / "obs" / "estado.json", {"actualizado": time.time() - 60})
    assert cliente.get("/api/obs/control", headers=ADMIN).json()["vivo"] is False


@pytest.fixture
def ytdlp_falso(tmp_path, monkeypatch):
    """Un yt-dlp que no sale a internet: imprime título y duración y deja un «video» donde se le pide."""
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    falso = bin_ / "yt-dlp"
    falso.write_text(f"""#!{sys.executable}
import sys
args = sys.argv[1:]
url = args[-1]
if "falla" in url:
    print("ERROR: no existe"); sys.exit(1)
salida = args[args.index("-o") + 1].replace("%(ext)s", "mp4")
print("Un video de prueba\\t12.5", flush=True)
print("[download]  50.0% of 1MiB", flush=True)
open(salida, "wb").write(b"video" * 100)
""")
    falso.chmod(falso.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{bin_}{os.pathsep}{os.environ['PATH']}")
    return falso


def _esperar(cliente, ranura, hasta=10):
    fin = time.time() + hasta
    while time.time() < fin:
        estado = cliente.get("/api/obs/videos", headers=ADMIN).json()[ranura - 1]
        if estado["estado"] != "descargando":
            return estado
        time.sleep(0.05)
    raise AssertionError("la descarga no terminó")


def test_una_ranura_descarga_el_video_por_enlace(cliente, ytdlp_falso):
    assert [v["estado"] for v in cliente.get("/api/obs/videos", headers=ADMIN).json()] == ["vacia"] * 3
    r = cliente.post("/api/obs/videos/2", headers=ADMIN, json={"url": "https://www.facebook.com/share/v/abc/"})
    assert r.status_code == 200
    estado = _esperar(cliente, 2)
    assert estado["estado"] == "lista" and estado["titulo"] == "Un video de prueba" and estado["duracion"] == 12.5
    assert videos.archivo(2).read_bytes().startswith(b"video")
    assert not list(videos.carpeta().glob(".descarga-*")), "deja la carpeta temporal"


def test_una_ranura_avisa_cuando_el_enlace_no_baja(cliente, ytdlp_falso):
    cliente.post("/api/obs/videos/1", headers=ADMIN, json={"url": "https://ejemplo.org/falla"})
    estado = _esperar(cliente, 1)
    assert estado["estado"] == "error" and "yt-dlp" in estado["error"] and not estado["existe"]


def test_las_ranuras_validan_su_numero_y_el_enlace(cliente):
    assert cliente.post("/api/obs/videos/4", headers=ADMIN, json={"url": "https://x.org/v"}).status_code == 404
    assert cliente.post("/api/obs/videos/1", headers=ADMIN, json={"url": "javascript:alert(1)"}).status_code == 422
    assert cliente.post("/api/obs/videos/1", json={"url": "https://x.org/v"}).status_code == 403


def test_la_revision_previa_da_una_linea_por_prueba(cliente, monkeypatch):
    monkeypatch.setattr(previa, "_subida", lambda: previa._resultado("red", "Subida de la red", "ok", "9 Mbps"))
    monkeypatch.setattr(previa, "_llega", lambda clave, titulo, host, tls=True: previa._resultado(clave, titulo, "ok", host))
    revision = cliente.get("/api/obs/previa", headers=ADMIN).json()
    assert [r["clave"] for r in revision] == ["obs", "cpu", "bateria", "red", "facebook", "vdo", "senal", "videos", "radio"]
    assert {r["estado"] for r in revision} <= {"ok", "aviso", "fallo"}
    assert revision[0]["estado"] == "fallo"  # sin OBS en la prueba


def test_la_marca_se_sirve_solo_si_es_imagen_y_sin_salir_de_su_carpeta(cliente, tmp_path, monkeypatch):
    marca = tmp_path / "marca"
    (marca / "retrato").mkdir(parents=True)
    (marca / "retrato" / "foto.png").write_bytes(b"\x89PNG\r\n\x1a\nnada")
    (marca / "notas.txt").write_text("no", encoding="utf-8")
    (tmp_path / "secreto.png").write_bytes(b"\x89PNG")
    monkeypatch.setattr(wayra_config.config, "wayra_marca", str(marca))
    r = cliente.get("/api/obs/marca/retrato/foto.png")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    assert cliente.get("/api/obs/marca/notas.txt").status_code == 404
    assert cliente.get("/api/obs/marca/..%2Fsecreto.png").status_code == 404
    assert cliente.get("/api/obs/marca/no-existe.png").status_code == 404


def test_la_cabina_elige_la_imagen_de_cada_ranura_y_las_escenas_la_leen_sin_sesion(cliente, tmp_path, monkeypatch):
    marca = tmp_path / "marca"
    (marca / "retrato").mkdir(parents=True)
    (marca / "logo").mkdir()
    (marca / "retrato" / "busto.png").write_bytes(b"\x89PNG")
    (marca / "logo" / "consigna.svg").write_text("<svg/>", encoding="utf-8")
    (marca / "logo" / "leeme.txt").write_text("no", encoding="utf-8")
    (tmp_path / "fuera.png").write_bytes(b"\x89PNG")
    monkeypatch.setattr(wayra_config.config, "wayra_marca", str(marca))

    al_aire = cliente.get("/api/obs/marca-al-aire")
    assert al_aire.headers["access-control-allow-origin"] == "*"  # las páginas locales de OBS (file://) la leen
    assert al_aire.json()["ranuras"] == {"retrato": "", "cuerpo": "", "consigna": "", "logo": "", "programa": ""}

    mesa = cliente.get("/api/obs/marca-cabina", headers=ADMIN).json()
    assert [i["ruta"] for i in mesa["imagenes"]] == ["logo/consigna.svg", "retrato/busto.png"]
    assert {r["id"] for r in mesa["ranuras"]} == {"retrato", "cuerpo", "consigna", "logo", "programa"}

    cambio = cliente.put("/api/obs/marca-al-aire", headers=ADMIN, json={"ranuras": {"retrato": "retrato/busto.png"}})
    assert cambio.status_code == 200
    cliente.put("/api/obs/marca-al-aire", headers=ADMIN, json={"ranuras": {"logo": "ninguna"}})
    leido = cliente.get("/api/obs/marca-al-aire").json()
    assert leido["ranuras"]["retrato"] == "retrato/busto.png" and leido["ranuras"]["logo"] == "ninguna"
    assert leido["revision"] == cliente.get("/api/obs/marca-al-aire").json()["revision"]

    for malo in ("../fuera.png", "logo/leeme.txt", "logo/no-existe.png"):
        assert cliente.put("/api/obs/marca-al-aire", headers=ADMIN, json={"ranuras": {"logo": malo}}).status_code == 422
    assert cliente.put("/api/obs/marca-al-aire", headers=ADMIN, json={"ranuras": {"otra": ""}}).status_code == 422
    assert cliente.put("/api/obs/marca-al-aire", json={"ranuras": {"logo": ""}}).status_code == 403


def _obs_de_prueba(tmp_path, monkeypatch):
    """Una carpeta de OBS con su colección activa: una página local, una del kit sin cabina y una tarjeta de la cabina."""
    obs = tmp_path / "obs"
    (obs / "basic" / "scenes").mkdir(parents=True)
    (obs / "user.ini").write_text("[Basic]\nSceneCollectionFile=Programa.json\n", encoding="utf-8")
    pagina = tmp_path / "paginas" / "espera.html"
    pagina.parent.mkdir()
    pagina.write_text('<h1><span data-param="titulo" data-default="En breve">En breve</span>'
                      '<em data-param="titulo2" data-default="comenzamos" data-ocultar-si-vacio>comenzamos</em></h1>'
                      '<img data-param="retrato" data-param-attr="src" data-ranura="retrato">'
                      '<span hidden data-param="cargo" data-default="x">x</span>', encoding="utf-8")
    kit = "http://127.0.0.1:8000/api/obs/video/obs-studio/"
    fuentes = [
        {"name": "Espera", "id": "browser_source", "settings": {"url": pagina.as_uri() + "?titulo=Ya+empezamos"}},
        {"name": "Vertical", "id": "browser_source", "settings": {"url": kit + "pantallas/vertical.html?titulo=Programa"}},
        {"name": "Frase", "id": "browser_source", "settings": {"url": kit + "tarjetas/frase.html?cabina=frase"}},
        {"name": "00 · En breve", "id": "scene", "settings": {"items": [{"name": "Espera", "visible": True}]}},
        {"name": "02 · Tema", "id": "scene", "settings": {"items": [{"name": "Frase", "visible": True},
                                                                       {"name": "Espera", "visible": False}]}},
        {"name": "TikTok", "id": "scene", "canvas_uuid": "v1", "settings": {"items": [{"name": "Vertical", "visible": True}]}},
    ]
    coleccion = {"sources": fuentes, "scene_order": [{"name": "00 · En breve"}, {"name": "02 · Tema"}],
                 "canvases": [{"info": {"uuid": "v1"}}]}
    (obs / "basic" / "scenes" / "Programa.json").write_text(json.dumps(coleccion), encoding="utf-8")
    monkeypatch.setattr(wayra_config.config, "wayra_obs", str(obs))


def test_la_cabina_cambia_los_textos_de_las_escenas_al_aire(cliente, tmp_path, monkeypatch):
    _obs_de_prueba(tmp_path, monkeypatch)
    paginas = {p["pagina"]: p for p in cliente.get("/api/obs/textos-cabina", headers=ADMIN).json()}
    assert set(paginas) == {"local/espera.html", "pantallas/vertical.html"}   # la tarjeta con ?cabina= va aparte
    espera = paginas["local/espera.html"]
    assert espera["escenas"] == ["00 · En breve"]                              # solo donde está visible
    assert [(c["clave"], c["escena"]) for c in espera["campos"]] == [("titulo", "Ya empezamos"), ("titulo2", "comenzamos")]
    assert paginas["pantallas/vertical.html"]["escenas"] == ["TikTok (vertical)"]

    r = cliente.put("/api/obs/textos-al-aire", headers=ADMIN,
                    json={"pagina": "local/espera.html", "campos": {"titulo": "  Ya estamos ", "titulo2": ""}})
    assert r.status_code == 200
    al_aire = cliente.get("/api/obs/al-aire")
    assert al_aire.headers["access-control-allow-origin"] == "*"
    assert al_aire.json()["textos"]["local/espera.html"] == {"titulo": "Ya estamos", "titulo2": ""}
    campos = cliente.get("/api/obs/textos-cabina", headers=ADMIN).json()[0]["campos"]
    assert campos[0]["cabina"] == "Ya estamos" and campos[0]["escena"] == "Ya empezamos"

    assert cliente.put("/api/obs/textos-al-aire", headers=ADMIN,
                       json={"pagina": "local/espera.html", "campos": {"cargo": "y"}}).status_code == 422
    assert cliente.put("/api/obs/textos-al-aire", headers=ADMIN,
                       json={"pagina": "local/otra.html", "campos": {}}).status_code == 404
    assert cliente.put("/api/obs/textos-al-aire", json={"pagina": "local/espera.html"}).status_code == 403
    cliente.put("/api/obs/textos-al-aire", headers=ADMIN, json={"pagina": "local/espera.html", "campos": None})
    assert cliente.get("/api/obs/al-aire").json()["textos"] == {}


def test_cada_tarjeta_de_la_cabina_dice_en_que_escenas_de_obs_esta(cliente, tmp_path, monkeypatch):
    _obs_de_prueba(tmp_path, monkeypatch)
    por_id = {p["id"]: p for p in cliente.get("/api/obs/cabina", headers=ADMIN).json()}
    assert por_id["frase"]["escenas"] == ["02 · Tema"]
    assert por_id["dato"]["escenas"] == []
