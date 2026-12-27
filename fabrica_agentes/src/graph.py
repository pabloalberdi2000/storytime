"""Grafo cíclico en LangGraph.

    START -> director -> critico --(no aprobado y quedan intentos)--> director
                              \\--(aprobado o límite alcanzado)-----> arte -> montaje -> social -> END
"""

from __future__ import annotations

import uuid
from functools import lru_cache

from langgraph.graph import END, START, StateGraph

from . import agents
from .state import VideoState


def construir_grafo():
    grafo = StateGraph(VideoState)

    grafo.add_node("director", agents.director_node)
    grafo.add_node("critico", agents.critico_node)
    grafo.add_node("arte", agents.arte_node)
    grafo.add_node("montaje", agents.montaje_node)
    grafo.add_node("social", agents.social_node)

    grafo.add_edge(START, "director")
    grafo.add_edge("director", "critico")
    grafo.add_conditional_edges(
        "critico",
        agents.ruta_tras_critica,
        {"director": "director", "arte": "arte"},
    )
    grafo.add_edge("arte", "montaje")
    grafo.add_edge("montaje", "social")
    grafo.add_edge("social", END)

    return grafo.compile()


@lru_cache(maxsize=1)
def obtener_grafo():
    """El grafo se compila una sola vez y se reutiliza en todas las peticiones."""
    return construir_grafo()


def nuevo_job_id() -> str:
    return uuid.uuid4().hex[:10]


def ejecutar_pipeline(idea: str, progreso=None, job_id: str | None = None) -> dict:
    """Ejecuta el grafo completo para una reflexión y devuelve el estado final.

    `progreso` es un callable(str) opcional que recibe mensajes de estado de cada nodo.
    """
    estado_inicial: VideoState = {
        "job_id": job_id or nuevo_job_id(),
        "idea": idea.strip(),
        "intentos": 0,
    }
    config = {
        "configurable": {"progress": progreso},
        "recursion_limit": 40,
    }
    return obtener_grafo().invoke(estado_inicial, config=config)
