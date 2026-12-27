"""Flujo de audio: voz en off de la narración completa (edge-tts)."""

from __future__ import annotations

import os

from langchain_core.runnables import RunnableConfig

from ..agents import TTS_VOICE, _carpeta_trabajo, _progreso, _texto_narracion
from ..state import VideoState
from ..tools.tts_tool import generar_audio


def audio_node(state: VideoState, config: RunnableConfig) -> dict:
    guion = state["guion"]
    ruta = os.path.join(_carpeta_trabajo(state["job_id"]), "voz.mp3")

    # Si el audio ya existe de un intento anterior del mismo job, se reutiliza.
    if os.path.exists(ruta) and os.path.getsize(ruta) > 0:
        return {"audio_path": ruta}

    _progreso(config, "🎙️ Generando voz en off…")
    audio = generar_audio(_texto_narracion(guion), ruta, voz=TTS_VOICE)
    return {"audio_path": audio}
