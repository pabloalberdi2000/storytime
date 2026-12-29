"""Flujo de audio: una pista de voz por escena, unidas después en voz.mp3.

Cada escena tiene su audio (audio_NN.mp3). La duración de cada audio marca cuánto
dura la imagen de esa escena en el vídeo. Si un audio ya existe de un intento
anterior del mismo job, no se vuelve a generar.
"""

from __future__ import annotations

import os
import subprocess

from langchain_core.runnables import RunnableConfig

from ..agents import TTS_VOICE, _carpeta_trabajo, _progreso
from ..state import VideoState
from ..tools.tts_tool import generar_audio

MIN_BYTES_AUDIO = 1024


def _valido(ruta: str) -> bool:
    return os.path.exists(ruta) and os.path.getsize(ruta) >= MIN_BYTES_AUDIO


def _duracion(ruta: str) -> float:
    resultado = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", ruta],
        capture_output=True, text=True, check=True,
    )
    return float(resultado.stdout.strip())


def _unir(carpeta: str, partes: list[str], salida: str) -> None:
    """Concatena los audios de las escenas en un único mp3 (ffmpeg, con rutas relativas)."""
    lista = os.path.join(carpeta, "audios.txt")
    with open(lista, "w", encoding="utf-8") as f:
        for parte in partes:
            f.write(f"file '{os.path.basename(parte)}'\n")
    resultado = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-f", "concat", "-safe", "0", "-i", "audios.txt",
         "-c:a", "libmp3lame", "-b:a", "192k", "-ac", "2", "-ar", "44100", os.path.basename(salida)],
        cwd=carpeta, capture_output=True, text=True,
    )
    if resultado.returncode != 0:
        cola = "\n".join(resultado.stderr.strip().splitlines()[-10:])
        raise RuntimeError(f"No se pudieron unir los audios de las escenas:\n{cola}")


def audio_node(state: VideoState, config: RunnableConfig) -> dict:
    guion = state["guion"]
    carpeta = _carpeta_trabajo(state["job_id"])
    total = len(guion.escenas)

    _progreso(config, f"🎙️ Generando {total} audios (uno por escena)…")
    partes: list[str] = []
    for i, escena in enumerate(guion.escenas, start=1):
        ruta = os.path.join(carpeta, f"audio_{i:02d}.mp3")
        if not _valido(ruta):
            generar_audio(escena.texto_voz, ruta, voz=TTS_VOICE)
        partes.append(ruta)

    voz = os.path.join(carpeta, "voz.mp3")
    _unir(carpeta, partes, voz)
    return {
        "audio_path": voz,
        "duraciones": [_duracion(p) for p in partes],
    }
