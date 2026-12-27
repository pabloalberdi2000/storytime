"""Grafo cíclico en LangGraph.

    START -> director -> critico --(no aprobado y quedan intentos)--> director
                              \\--(aprobado o límite alcanzado)-----> produccion
    produccion -> imagenes ─┐   (en paralelo)
    produccion -> audio ────┴-> video -> social -> END
"""

from __future__ import annotations

import logging
import os
import time
import uuid
from functools import lru_cache

from langgraph.graph import END, START, StateGraph

from . import agents
from .flujos import audio_node, imagenes_node, video_node
from .persistencia import cargar_estado_job, guardar_estado_job
from .state import VideoState

log = logging.getLogger(__name__)

# Reintentos de un job completo si falla (imagen, audio o vídeo). Se reanuda desde el guion guardado.
REINTENTOS_JOB = int(os.getenv("REINTENTOS_JOB", "3"))
ESPERA_REINTENTO_S = int(os.getenv("ESPERA_REINTENTO_MIN", "10")) * 60


def _produccion_node(state: VideoState) -> dict:
    """Guarda el guion aprobado (para reanudar) y reparte el trabajo a imágenes y audio."""
    guardar_estado_job(state)
    return {}


def _ruta_entrada(state: VideoState) -> str:
    """Un job con guion guardado se reanuda en producción; uno nuevo empieza por el Director."""
    return "produccion" if state.get("guion") else "director"


def construir_grafo():
    grafo = StateGraph(VideoState)

    grafo.add_node("director", agents.director_node)
    grafo.add_node("critico", agents.critico_node)
    grafo.add_node("produccion", _produccion_node)
    grafo.add_node("imagenes", imagenes_node)
    grafo.add_node("audio", audio_node)
    grafo.add_node("video", video_node)
    grafo.add_node("social", agents.social_node)

    grafo.add_conditional_edges(
        START,
        _ruta_entrada,
        {"director": "director", "produccion": "produccion"},
    )
    grafo.add_edge("director", "critico")
    grafo.add_conditional_edges(
        "critico",
        agents.ruta_tras_critica,
        {"director": "director", "produccion": "produccion"},
    )
    # Imágenes y audio son independientes: corren en paralelo.
    grafo.add_edge("produccion", "imagenes")
    grafo.add_edge("produccion", "audio")
    # El vídeo solo empieza cuando ambos flujos han terminado.
    grafo.add_edge(["imagenes", "audio"], "video")
    grafo.add_edge("video", "social")
    grafo.add_edge("social", END)

    return grafo.compile()


@lru_cache(maxsize=1)
def obtener_grafo():
    """El grafo se compila una sola vez y se reutiliza en todas las peticiones."""
    return construir_grafo()


def nuevo_job_id() -> str:
    return uuid.uuid4().hex[:10]


def ejecutar_pipeline(idea: str, progreso=None, job_id: str | None = None) -> dict:
    """Ejecuta el grafo para una reflexión y devuelve el estado final.

    Si el job falla, reintenta hasta REINTENTOS_JOB veces con una espera de
    ESPERA_REINTENTO_S segundos. Cada reintento reutiliza el mismo job_id: si el
    guion ya estaba aprobado, no se vuelve a escribir, y las imágenes o el audio
    ya generados no se repiten.

    `progreso` es un callable(str) opcional que recibe mensajes de estado de cada nodo.
    """
    avisar = progreso or (lambda _texto: None)
    job = job_id or nuevo_job_id()
    config = {
        "configurable": {"progress": progreso},
        "recursion_limit": 40,
    }

    for intento in range(1, REINTENTOS_JOB + 1):
        estado_inicial: VideoState = {
            "job_id": job,
            "idea": idea.strip(),
            "intentos": 0,
            **cargar_estado_job(job),
        }
        try:
            return obtener_grafo().invoke(estado_inicial, config=config)
        except Exception as exc:  # noqa: BLE001 - cualquier fallo del job se reintenta
            if intento == REINTENTOS_JOB:
                raise
            minutos = ESPERA_REINTENTO_S // 60
            log.warning("Job %s fallido (intento %d/%d): %s", job, intento, REINTENTOS_JOB, exc)
            avisar(f"⚠️ Falló el intento {intento} de {REINTENTOS_JOB}: {str(exc)[:200]}\n"
                   f"Reintento automático en {minutos} min (se reutiliza lo ya generado).")
            time.sleep(ESPERA_REINTENTO_S)
