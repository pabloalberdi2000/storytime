"""Flujo de vídeo: transcripción (faster-whisper) y montaje 9:16 (FFmpeg).

Solo se ejecuta cuando han terminado los flujos de imágenes y de audio.
Si faltan imágenes, falla aquí a propósito: el reintento del job las volverá a pedir.
"""

from __future__ import annotations

from langchain_core.runnables import RunnableConfig

from ..agents import _carpeta_trabajo, _progreso, _texto_narracion
from ..state import VideoState
from ..tools.video_tool import montar_video


def video_node(state: VideoState, config: RunnableConfig) -> dict:
    if state.get("error_imagenes"):
        raise RuntimeError(f"Faltan imágenes para montar el vídeo: {state['error_imagenes']}")

    _progreso(config, "✂️ Transcribiendo palabras y montando el vídeo 9:16 (puede tardar un par de minutos)…")
    rutas = montar_video(
        carpeta=_carpeta_trabajo(state["job_id"]),
        imagenes=state["imagenes"],
        audio=state["audio_path"],
        texto=_texto_narracion(state["guion"]),
        duraciones=state["duraciones"],
    )
    return {"srt_path": rutas["srt_path"], "video_path": rutas["video_path"]}
