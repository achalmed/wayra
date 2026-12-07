"""wayra/api.py — la API del kit de transmisiones (Wayra): sirve el kit de OBS para que OBS lo
cargue como Fuente de navegador por su URL (con los textos en la consulta: `?nombre=…&rol=…`).

- `GET /api/obs/video/obs-studio/{ruta}`: una pieza del kit, o su catálogo (`catalogo.json`, del que la pantalla del panel arma y copia la URL de cada una);
- `GET /api/obs/tokens/{archivo}`: los colores y la letra del kit común (Unancha, `tokens/tokens.css`);
- `/api/obs/cabina`: prepara y publica rótulos, tarjetas, cintillo y modo radio con sesión de administrador. OBS lee
  solo lo que está al aire;
- `/api/obs/control`: el mando de OBS (escena, silencio, recarga, diputado) que cumple su script, sin clics;
- `/api/obs/videos`: las tres ranuras de video que la cabina descarga por enlace;
- `/api/obs/previa`: la revisión previa de la transmisión;
- `GET /api/obs/marca/{ruta}`: una imagen de marca (retrato, logotipo, consigna) de WAYRA_MARCA, para las piezas;
- `/api/obs/al-aire`: lo que siguen las páginas de OBS (imágenes por ranura y textos por página; `textos-cabina` y
  `textos-al-aire`, los textos de cada escena que la cabina cambia, `wayra/escenas.py`);
- `/api/obs/marca-al-aire`: qué imagen de marca va en cada ranura (retrato, cuerpo, consigna, logo); la cabina la
  cambia y las escenas la siguen sin recargar (`/api/obs/marca-cabina`, las imágenes para elegir);
- `GET /api/obs/perfil`: los textos del perfil de marca (`IDENTIDAD_PERFIL`) con que `kit/_base/obs.js` llena los
  marcadores `{{titular}}`, `{{cargo}}`, `{{lema}}`… de cada pieza; sin perfil, los neutros.

Las rutas imitan las del repo de origen para que las rutas relativas del kit (`../_base/obs.css`,
`../../tokens/tokens.css`, `../../../tokens/tokens.css`) resuelvan sin tocar ni un archivo. Públicas: OBS no inicia
sesión, y el kit no lleva datos: los textos llegan por la URL o, los de la entidad, del perfil (solo lo que la
transmisión muestra: nombre, cargo, organización, región, sede, lema y contacto público; nunca las rutas del perfil).
"""
from __future__ import annotations

import mimetypes
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, JSONResponse

from tiqsi.puertos import solo_administrador

from wayra import cabina, config as cfg, control, escenas, marca, previa, videos

router = APIRouter(prefix="/api/obs", tags=["obs"])

TIPOS = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".md": "text/markdown; charset=utf-8",
         ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
IMAGENES = {".png", ".jpg", ".jpeg", ".webp", ".svg"}


def _dentro(raiz: Path, ruta: str) -> Path:
    """La ruta pedida, solo si queda DENTRO de `raiz` y existe (nada de «..» hacia fuera)."""
    base = raiz.resolve()
    destino = (base / ruta).resolve()
    if base not in destino.parents or not destino.is_file():
        raise HTTPException(404, "No existe en el kit.")
    return destino


def _enviar(ruta: Path) -> FileResponse:
    # En línea (OBS y el panel las muestran) y revalidadas: un cambio del kit se ve al refrescar la fuente.
    tipo = TIPOS.get(ruta.suffix.lower()) or mimetypes.guess_type(ruta.name)[0] or "application/octet-stream"
    return FileResponse(ruta, media_type=tipo, headers={"Cache-Control": "no-cache"})


@router.get("/video/obs-studio/{ruta:path}")
async def pieza(ruta: str) -> FileResponse:
    return _enviar(_dentro(cfg.kit(), ruta))


@router.get("/marca/{ruta:path}")
async def imagen_de_marca(ruta: str) -> FileResponse:
    """Una imagen de marca (retrato, logotipo, consigna) para las piezas: solo imágenes y sin salir de su carpeta."""
    if Path(ruta).suffix.lower() not in IMAGENES:
        raise HTTPException(404, "Solo imágenes de marca.")
    return _enviar(_dentro(cfg.marca(), ruta))


@router.get("/marca-al-aire")
def marca_al_aire() -> JSONResponse:
    """Qué imagen va en cada ranura de marca. Pública, como las piezas, y abierta a las páginas locales de OBS
    (`file://`, origen nulo), que la consultan sin pasar por el kit."""
    return JSONResponse(marca.leer(), headers={"Cache-Control": "no-store", "Access-Control-Allow-Origin": "*"})


@router.get("/al-aire")
def todo_al_aire() -> JSONResponse:
    """Lo que siguen las páginas en OBS: la imagen de cada ranura y los textos que la cabina cambió, por página."""
    return JSONResponse(escenas.al_aire(marca.leer()),
                        headers={"Cache-Control": "no-store", "Access-Control-Allow-Origin": "*"})


@router.get("/textos-cabina", dependencies=[Depends(solo_administrador)])
def textos_de_las_escenas() -> JSONResponse:
    return JSONResponse(escenas.paginas(), headers={"Cache-Control": "no-store"})


@router.put("/textos-al-aire", dependencies=[Depends(solo_administrador)])
def cambiar_textos(cambio: escenas.CambioDeTextos) -> dict:
    return escenas.cambiar(cambio)


@router.get("/marca-cabina", dependencies=[Depends(solo_administrador)])
def mesa_de_marca() -> JSONResponse:
    return JSONResponse(marca.mesa(), headers={"Cache-Control": "no-store"})


@router.put("/marca-al-aire", dependencies=[Depends(solo_administrador)])
def elegir_marca(eleccion: marca.Eleccion) -> dict:
    return marca.elegir(eleccion)


@router.get("/tokens/{archivo}")
async def tokens(archivo: str) -> FileResponse:
    raiz = cfg.tokens()
    if raiz is None:
        raise HTTPException(404, "Sin el kit común (UNANCHA_DIR): el kit de OBS no tiene sus colores.")
    return _enviar(_dentro(raiz, archivo))


@router.get("/perfil")
async def perfil() -> JSONResponse:
    return JSONResponse({"textos": cfg.textos_del_perfil()}, headers={"Cache-Control": "no-cache"})


@router.get("/cabina", dependencies=[Depends(solo_administrador)])
def mesa_de_cabina() -> JSONResponse:
    usos = escenas.usos_de_la_cabina()   # en qué escenas de OBS está cada tarjeta
    piezas = [
        {"id": fuente, "titulo": f.titulo, "archivo": f.archivo, "campos": list(f.campos), "principal": f.principal,
         "grupo": f.grupo, "estado": cabina.leer(fuente), "escenas": usos.get(fuente, [])}
        for fuente, f in cabina.FUENTES.items()
    ]
    return JSONResponse(piezas, headers={"Cache-Control": "no-store"})


@router.get("/cabina/{fuente}")
def rotulo_al_aire(fuente: str) -> JSONResponse:
    if fuente not in cabina.FUENTES:
        raise HTTPException(404, "Fuente desconocida.")
    estado = cabina.leer(fuente)
    if not estado["visible"]:
        estado["campos"] = {}
    estado["archivo"] = cabina.FUENTES[fuente].archivo
    return JSONResponse(estado, headers={"Cache-Control": "no-store"})


@router.put("/cabina/{fuente}", dependencies=[Depends(solo_administrador)])
def publicar_rotulo(fuente: str, datos: cabina.Publicacion) -> dict:
    pieza = cabina.FUENTES.get(fuente)
    if not pieza:
        raise HTTPException(404, "Fuente desconocida.")
    if set(datos.campos) != set(pieza.campos):
        raise HTTPException(422, "Los campos deben coincidir con los de la fuente.")
    if datos.visible and not datos.campos[pieza.principal]:
        raise HTTPException(422, "Escribe el texto principal de la pieza.")
    return cabina.publicar(fuente, datos)


# ---- Mando de OBS (wayra/control.py): órdenes que cumple el script de OBS, sin clics ni reinicios ----

@router.get("/control", dependencies=[Depends(solo_administrador)])
def estado_de_obs() -> JSONResponse:
    return JSONResponse(control.estado(), headers={"Cache-Control": "no-store"})


@router.post("/control", dependencies=[Depends(solo_administrador)])
def ordenar(envio: control.Envio) -> dict:
    return {"ids": control.enviar(envio)}


# ---- Videos por enlace (wayra/videos.py): tres ranuras que OBS ya tiene en sus escenas «Video N» ----

@router.get("/videos", dependencies=[Depends(solo_administrador)])
def ranuras() -> JSONResponse:
    return JSONResponse(videos.todas(), headers={"Cache-Control": "no-store"})


@router.post("/videos/{ranura}", dependencies=[Depends(solo_administrador)])
def descargar_video(ranura: int, pedido: videos.Pedido) -> dict:
    if ranura not in videos.RANURAS:
        raise HTTPException(404, "Las ranuras son 1, 2 y 3.")
    try:
        return videos.descargar(ranura, pedido)
    except RuntimeError as e:
        raise HTTPException(409, str(e)) from e


# ---- Revisión previa (wayra/previa.py) ----

@router.get("/previa", dependencies=[Depends(solo_administrador)])
def revision_previa() -> JSONResponse:
    return JSONResponse(previa.revisar(), headers={"Cache-Control": "no-store"})
