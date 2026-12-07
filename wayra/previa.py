"""wayra/previa.py — la revisión previa de una transmisión (2026-12-05, tras el EP10 de la radio).

Un botón de la cabina que, antes de salir al aire, mira lo que aquella mañana falló uno por uno: OBS abierto y con el
mando conectado, el equipo sin procesos pesados, la energía (enchufada y batería), la subida de la red, la llegada a
Facebook y a VDO.Ninja, la señal en línea de la radio, los videos de las ranuras y el modo radio. Cada prueba dice ok, aviso o fallo y, en una línea, qué hacer.
"""
from __future__ import annotations

import os
import shutil
import socket
import ssl
import subprocess
import time
import urllib.request

from pathlib import Path

from wayra import cabina, control, videos

# Lo que compite con OBS por la CPU o la red. Sin npm ni node: el servidor web de Qillqa corre siempre.
PESADOS = ("lualatex", "latexmk", "biber", "pdflatex", "xelatex", "cargo", "rustc", "cc1", "cc1plus", "restic", "rsync",
           "borg", "pg_dump", "yt-dlp", "ffmpeg")


def _resultado(clave: str, titulo: str, estado: str, detalle: str) -> dict:
    return {"clave": clave, "titulo": titulo, "estado": estado, "detalle": detalle}


def _obs() -> dict:
    visto = control.estado()
    if not visto["vivo"]:
        return _resultado("obs", "OBS y su mando", "fallo",
                          "OBS cerrado o sin el script «wayra-cabina.lua»: abre OBS con la colección del programa.")
    detalle = "Mando conectado"
    if visto.get("transmitiendo"):
        detalle += " · TRANSMITIENDO"
    return _resultado("obs", "OBS y su mando", "ok", detalle + f" · al aire: {visto.get('programa') or '—'}")


def _procesos() -> dict:
    carga = os.getloadavg()[0] / (os.cpu_count() or 1)
    try:
        nombres = subprocess.run(["ps", "-eo", "comm="], capture_output=True, text=True, timeout=5).stdout.split()
    except (OSError, subprocess.SubprocessError):
        nombres = []
    pesados = sorted({n for n in nombres if n in PESADOS})
    if pesados:
        return _resultado("cpu", "Equipo libre", "fallo",
                          f"Corren tareas pesadas ({', '.join(pesados)}): termínalas antes de transmitir.")
    estado = "ok" if carga < 0.6 else "aviso"
    return _resultado("cpu", "Equipo libre", estado, f"Carga {carga:.0%} de la CPU")


def _subida() -> dict:
    datos = b"\0" * 2_000_000
    pedido = urllib.request.Request("https://speed.cloudflare.com/__up", data=datos, method="POST",
                                    headers={"Content-Type": "application/octet-stream",
                                             "User-Agent": "wayra-previa/1.0"})
    try:
        inicio = time.monotonic()
        with urllib.request.urlopen(pedido, timeout=20) as r:
            r.read()
        mbps = len(datos) * 8 / (time.monotonic() - inicio) / 1e6
    except OSError as e:
        return _resultado("red", "Subida de la red", "fallo", f"No se pudo medir: {e}")
    # Cada destino (Facebook, la página de la emisora, YouTube, TikTok…) sube su propia copia: unos 2,6 Mbps (2 500 de
    # video y 128 de audio). Con un margen del 10 % para los altibajos de la red.
    destinos = int(mbps // 2.9)
    if destinos >= 2:
        return _resultado("red", "Subida de la red", "ok",
                          f"{mbps:.1f} Mbps: alcanzan para {destinos} transmisiones a la vez (cada una sube 2,6 Mbps)")
    if destinos == 1:
        return _resultado("red", "Subida de la red", "aviso",
                          f"{mbps:.1f} Mbps: alcanza para UNA transmisión; las demás páginas, que compartan ese en vivo")
    return _resultado("red", "Subida de la red", "fallo", f"{mbps:.1f} Mbps: no alcanza ni para una; busca otra red o un cable")


def _llega(clave: str, titulo: str, host: str, tls: bool = True) -> dict:
    try:
        inicio = time.monotonic()
        with socket.create_connection((host, 443), timeout=6) as s:
            if tls:
                with ssl.create_default_context().wrap_socket(s, server_hostname=host):
                    pass
        ms = (time.monotonic() - inicio) * 1000
    except OSError as e:
        return _resultado(clave, titulo, "fallo", f"No llega a {host}: {e}")
    return _resultado(clave, titulo, "ok" if ms < 800 else "aviso", f"{host} responde en {ms:.0f} ms")


def _videos() -> dict:
    listas = [v["ranura"] for v in videos.todas() if v.get("existe")]
    libre = shutil.disk_usage(videos.carpeta() if videos.carpeta().exists() else videos.carpeta().parent.parent).free
    detalle = f"Ranuras con video: {', '.join(map(str, listas)) or 'ninguna'} · {libre / 1e9:.0f} GB libres"
    return _resultado("videos", "Videos de la transmisión", "ok" if libre > 5e9 else "aviso", detalle)


def _modo_radio() -> dict:
    radio = cabina.leer("modo_radio")
    if radio.get("visible"):
        return _resultado("radio", "Modo radio", "aviso", "Encendido: el video del diputado no se ve, solo su voz")
    return _resultado("radio", "Modo radio", "ok", "Apagado: se ve el video del diputado")


def _senal_radio() -> dict:
    """La señal en línea de la radio (la de las escenas «por la radio» y de la participación popular): ¿emite?"""
    url = control.estado().get("radio_url") or ""
    if not url:
        return _resultado("senal", "Señal de la radio", "aviso", "Sin dirección: ponla en el mando («Señal en línea de la radio»)")
    pedido = urllib.request.Request(url, headers={"User-Agent": "wayra-previa/1.0", "Icy-MetaData": "0"})
    try:
        with urllib.request.urlopen(pedido, timeout=8) as r:
            tipo = r.headers.get("Content-Type", "")
            r.read(4096)
        if tipo.startswith("audio/") or "mpeg" in tipo or "aac" in tipo:
            return _resultado("senal", "Señal de la radio", "ok", f"Emitiendo ({tipo})")
        return _resultado("senal", "Señal de la radio", "aviso", f"Responde, pero no con audio ({tipo or 'sin tipo'})")
    except OSError as e:
        return _resultado("senal", "Señal de la radio", "aviso",
                          f"No emite ahora ({e}): en la participación popular usa la escena sin la señal de la radio")


def _bateria() -> dict:
    """Si la laptop está enchufada y cuánta batería tiene (un corte de luz no debe tumbar la transmisión)."""
    fuentes = Path("/sys/class/power_supply")
    baterias = sorted(fuentes.glob("BAT*"))
    if not baterias:
        return _resultado("bateria", "Energía", "ok", "Equipo sin batería (de mesa)")
    leer = lambda p, n: (p / n).read_text().strip() if (p / n).exists() else ""  # noqa: E731
    carga = int(leer(baterias[0], "capacity") or 0)
    enchufada = any(leer(p, "online") == "1" for p in fuentes.iterdir() if p.name.startswith(("AC", "ADP")))
    if enchufada:
        return _resultado("bateria", "Energía", "ok", f"Enchufada · batería al {carga}%")
    estado = "ok" if carga >= 80 else "aviso" if carga >= 40 else "fallo"
    return _resultado("bateria", "Energía", estado, f"SIN ENCHUFAR · batería al {carga}%: enchúfala antes de salir")


def revisar() -> list[dict]:
    return [_obs(), _procesos(), _bateria(), _subida(), _llega("facebook", "Facebook en vivo", "rtmp-api.facebook.com"),
            _llega("vdo", "VDO.Ninja (diputado y celular)", "vdo.ninja"), _senal_radio(), _videos(), _modo_radio()]
