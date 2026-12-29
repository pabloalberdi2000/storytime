"""Flujo de vídeo: calcula los tiempos de cada escena, transcribe la voz y renderiza con Remotion.

Cada escena visual dura lo que dura su audio. Si el vídeo ya existe de un intento
anterior del mismo job, no se vuelve a renderizar.
"""

from __future__ import annotations

import os

from langchain_core.runnables import RunnableConfig

from ..agents import _carpeta_trabajo, _progreso, _texto_narracion
from ..state import GuionVideo, VideoState
from ..tools.render_tool import renderizar
from ..tools.video_tool import subtitulos_desde_audio

MAX_PALABRAS_TITULO = 6


def _escenas_para_render(guion: GuionVideo, duraciones: list[float]) -> tuple[list[dict], float]:
    """Convierte las escenas del guion en el JSON de Remotion, con inicio y fin en segundos."""
    escenas: list[dict] = []
    t = 0.0
    for escena, duracion in zip(guion.escenas, duraciones):
        datos = escena.model_dump(exclude_none=True, exclude={"texto_voz"})
        if not datos.get("titulo") and escena.tipo in ("hook", "comparison", "cardlist"):
            datos["titulo"] = " ".join(escena.texto_voz.split()[:MAX_PALABRAS_TITULO])
        datos["inicio"] = round(t, 3)
        datos["fin"] = round(t + duracion, 3)
        escenas.append(datos)
        t += duracion
    return escenas, round(t, 3)


def video_node(state: VideoState, config: RunnableConfig) -> dict:
    carpeta = _carpeta_trabajo(state["job_id"])
    salida = os.path.join(carpeta, "video_final.mp4")

    # Si el render ya existe de un intento anterior del mismo job, se reutiliza.
    if os.path.exists(salida) and os.path.getsize(salida) > 0:
        return {"video_path": salida}

    _progreso(config, "🎬 Transcribiendo la voz y renderizando la infografía animada…")
    guion = state["guion"]
    escenas, duracion_total = _escenas_para_render(guion, state["duraciones"])
    subtitulos = subtitulos_desde_audio(state["audio_path"], _texto_narracion(guion))
    renderizar(
        escenas=escenas,
        duracion_total=duracion_total,
        titulo=guion.titulo,
        subtitulos=subtitulos,
        audio=state["audio_path"],
        salida=salida,
    )
    return {"video_path": salida}
