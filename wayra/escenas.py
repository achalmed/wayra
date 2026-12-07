"""Las escenas de OBS vistas desde la cabina: qué textos llevan sus páginas, cuáles cambió la cabina y dónde se usa cada
pieza.

Wayra lee la colección de escenas activa de OBS (solo lectura: `basic/scenes/<colección>.json` de la carpeta de OBS)
para saber qué páginas del kit o páginas locales cargan sus fuentes de navegador, con qué textos (los de su URL) y en
qué escenas están. La cabina cambia esos textos al aire: guarda los suyos en `$WAYRA_DIR/cabina/textos.json` y cada
página los toma de `/api/obs/al-aire` sin recargar (`kit/_base/obs.js`, `seguirAlAire`). Una página se identifica
por su archivo: `pantallas/vertical.html` (del kit) o `local/espera.html` (una página local de OBS); un cambio vale
para todas las fuentes que cargan la misma página.
"""
from __future__ import annotations

import configparser
import os
from html.parser import HTMLParser
from pathlib import Path
from typing import Annotated
from urllib.parse import parse_qsl, unquote, urlsplit
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from wayra import cabina
from wayra.config import config, kit

Texto = Annotated[str, StringConstraints(max_length=280)]
RUTA_DEL_KIT = "/video/obs-studio/"

# Cómo llama la cabina a cada campo cuando la página no trae su `data-etiqueta`.
ETIQUETAS = {
    "kicker": "Antetítulo", "acto": "Antetítulo", "titulo": "Título", "titulo2": "Título, segunda línea (en color)",
    "sub": "Bajada", "evento": "Bajada", "bajada": "Bajada", "meta": "Fecha y lugar", "texto": "Texto",
    "nombre": "Nombre", "rol": "Cargo", "tema": "Tema", "programa": "Nombre del programa",
    "monograma": "Letra del logotipo", "pie": "Invitación", "pie2": "Teléfonos o redes",
    "red1": "Red o enlace 1", "red2": "Red o enlace 2", "red3": "Red o enlace 3",
}


# ---- La colección de escenas de OBS ----

def carpeta_obs() -> Path | None:
    """La carpeta de configuración de OBS: WAYRA_OBS, o la de OBS en Flatpak, o la nativa."""
    if config.wayra_obs:
        return Path(config.wayra_obs).expanduser()
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    for candidata in (Path.home() / ".var/app/com.obsproject.Studio/config/obs-studio", base / "obs-studio"):
        if (candidata / "basic" / "scenes").is_dir():
            return candidata
    return None


def _archivo_coleccion(carpeta: Path) -> Path | None:
    for ini in ("user.ini", "global.ini"):
        lector = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            lector.read(carpeta / ini, encoding="utf-8")
            nombre = lector.get("Basic", "SceneCollectionFile", fallback="")
        except (configparser.Error, OSError, UnicodeDecodeError):
            continue
        if nombre:
            ruta = carpeta / "basic" / "scenes" / (nombre if nombre.endswith(".json") else nombre + ".json")
            if ruta.is_file():
                return ruta
    return None


def coleccion() -> dict:
    """La colección de escenas activa de OBS, o {} sin OBS."""
    carpeta = carpeta_obs()
    ruta = _archivo_coleccion(carpeta) if carpeta else None
    return cabina.leer_json(ruta) or {} if ruta else {}


def _lienzos_aparte(d: dict) -> set[str]:
    return {c.get("info", {}).get("uuid") for c in d.get("canvases", []) if c.get("info", {}).get("uuid")}


def escenas_por_fuente(d: dict) -> dict[str, list[str]]:
    """De cada fuente, las escenas donde está visible (las del lienzo vertical, con «(vertical)»)."""
    aparte = _lienzos_aparte(d)
    orden = {s.get("name"): i for i, s in enumerate(d.get("scene_order", []))}
    usos: dict[str, list[str]] = {}
    for s in d.get("sources", []):
        if s.get("id") != "scene":
            continue
        nombre = s["name"] + (" (vertical)" if s.get("canvas_uuid") in aparte else "")
        for item in s.get("settings", {}).get("items", []):
            if item.get("visible", True):
                usos.setdefault(item.get("name"), []).append(nombre)
    return {f: sorted(set(e), key=lambda n: orden.get(n, 999)) for f, e in usos.items()}


def pagina_de(url: str) -> tuple[str, Path] | None:
    """La página que carga una URL de OBS y su archivo: `pantallas/x.html` del kit o `local/x.html`."""
    partes = urlsplit(url or "")
    if partes.scheme in ("http", "https") and RUTA_DEL_KIT in partes.path:
        relativa = unquote(partes.path.split(RUTA_DEL_KIT, 1)[1])
        archivo = (kit() / relativa).resolve()
        if kit().resolve() in archivo.parents and archivo.suffix == ".html":
            return relativa, archivo
    if partes.scheme == "file" and partes.path.endswith(".html"):
        archivo = Path(unquote(partes.path))
        return f"local/{archivo.name}", archivo
    return None


def fuentes_de_navegador(d: dict) -> list[dict]:
    """Las fuentes de navegador de la colección con su página, su URL y sus parámetros."""
    lista = []
    for s in d.get("sources", []):
        if s.get("id") != "browser_source":
            continue
        url = s.get("settings", {}).get("url", "")
        lista.append({"nombre": s["name"], "url": url, "pagina": pagina_de(url),
                      "parametros": dict(parse_qsl(urlsplit(url).query))})
    return lista


# ---- Los campos de texto de una página ----

class _Campos(HTMLParser):
    """Los elementos con data-param que son texto (no imágenes, ni atributos, ni ocultos)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.campos: list[dict] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        clave = a.get("data-param")
        if not clave or tag == "img" or "data-param-attr" in a or "data-marca" in a or "hidden" in a:
            return
        if any(c["clave"] == clave for c in self.campos):
            return
        self.campos.append({"clave": clave, "etiqueta": a.get("data-etiqueta") or ETIQUETAS.get(clave, clave.capitalize()),
                            "por_defecto": a.get("data-default") or ""})


def campos_de(archivo: Path) -> list[dict]:
    try:
        lector = _Campos()
        lector.feed(archivo.read_text(encoding="utf-8"))
        return lector.campos
    except (OSError, UnicodeDecodeError):
        return []


# ---- Los textos que la cabina puso al aire ----

def _ruta_textos() -> Path:
    return cabina.directorio() / "cabina" / "textos.json"


def textos() -> dict:
    estado = cabina.leer_json(_ruta_textos()) or {}
    return {"paginas": estado.get("paginas") or {}, "revision": estado.get("revision", "inicial")}


def paginas() -> list[dict]:
    """Las páginas que no maneja otra tarjeta de la cabina (sin `?cabina=`), con sus campos y dónde se usan."""
    d = coleccion()
    usos = escenas_por_fuente(d)
    cambiados = textos()["paginas"]
    por_pagina: dict[str, dict] = {}
    for f in fuentes_de_navegador(d):
        if not f["pagina"] or "cabina" in f["parametros"]:
            continue
        clave, archivo = f["pagina"]
        campos = campos_de(archivo)
        if not campos:
            continue
        pagina = por_pagina.setdefault(clave, {"pagina": clave, "fuentes": [], "escenas": [], "campos": campos})
        pagina["fuentes"].append(f["nombre"])
        pagina["escenas"] += [e for e in usos.get(f["nombre"], []) if e not in pagina["escenas"]]
        for c in campos:   # el texto de la escena: el de la URL de su primera fuente, o el de la página
            c.setdefault("escena", f["parametros"].get(c["clave"], c["por_defecto"]))
    for p in por_pagina.values():
        propios = cambiados.get(p["pagina"]) or {}
        for c in p["campos"]:
            c["cabina"] = propios.get(c["clave"])
    orden = {s.get("name"): i for i, s in enumerate(d.get("scene_order", []))}
    return sorted(por_pagina.values(), key=lambda p: min([orden.get(e, 998) for e in p["escenas"]] or [999]))


class CambioDeTextos(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pagina: Annotated[str, StringConstraints(max_length=200)]
    campos: dict[str, Texto] | None = Field(default=None, max_length=40)   # None: vuelve a los de la escena


def cambiar(cambio: CambioDeTextos) -> dict:
    pagina = next((p for p in paginas() if p["pagina"] == cambio.pagina), None)
    if not pagina:
        raise HTTPException(404, "Esa página no está en ninguna fuente de OBS.")
    estado = textos()
    if cambio.campos is None:
        estado["paginas"].pop(cambio.pagina, None)
    else:
        validas = {c["clave"] for c in pagina["campos"]}
        if set(cambio.campos) - validas:
            raise HTTPException(422, "Campos que la página no tiene.")
        estado["paginas"][cambio.pagina] = {k: v.strip() for k, v in cambio.campos.items()}
    estado["revision"] = uuid4().hex
    cabina.escribir_json(_ruta_textos(), estado)
    return estado


def usos_de_la_cabina() -> dict[str, list[str]]:
    """De cada tarjeta de la cabina (`?cabina=<fuente>`), las escenas de OBS donde está."""
    d = coleccion()
    usos = escenas_por_fuente(d)
    salida: dict[str, list[str]] = {}
    for f in fuentes_de_navegador(d):
        fuente = f["parametros"].get("cabina")
        if fuente:
            salida.setdefault(fuente, [])
            salida[fuente] += [e for e in usos.get(f["nombre"], []) if e not in salida[fuente]]
    return salida


def al_aire(ranuras: dict) -> dict:
    """Lo que cada página consulta: imágenes por ranura y textos por página, con una revisión común."""
    t = textos()
    return {"ranuras": ranuras["ranuras"], "textos": t["paginas"], "revision": f"{ranuras['revision']}.{t['revision']}"}

