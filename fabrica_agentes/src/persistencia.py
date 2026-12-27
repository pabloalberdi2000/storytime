"""Guarda el guion aprobado de cada job para poder reanudarlo sin volver a escribirlo.

Al reintentar un job fallido, el grafo parte de la producción (imágenes, audio, vídeo)
con el mismo guion, y los archivos ya generados en output/<job>/ se reutilizan.
"""

from __future__ import annotations

import json
import os

from .state import GuionVideo, ResultadoCritica, VideoState

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
NOMBRE_ESTADO = "estado.json"


def _ruta_estado(job_id: str) -> str:
    return os.path.join(OUTPUT_DIR, job_id, NOMBRE_ESTADO)


def guardar_estado_job(state: VideoState) -> None:
    carpeta = os.path.join(OUTPUT_DIR, state["job_id"])
    os.makedirs(carpeta, exist_ok=True)
    datos = {
        "idea": state["idea"],
        "intentos": state.get("intentos", 0),
        "guion": state["guion"].model_dump(),
        "critica": state["critica"].model_dump() if state.get("critica") else None,
    }
    with open(_ruta_estado(state["job_id"]), "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)


def cargar_estado_job(job_id: str) -> dict:
    """Devuelve el estado guardado del job (vacío si no existe o no es legible)."""
    ruta = _ruta_estado(job_id)
    if not os.path.exists(ruta):
        return {}
    with open(ruta, encoding="utf-8") as f:
        datos = json.load(f)
    return {
        "guion": GuionVideo(**datos["guion"]),
        "critica": ResultadoCritica(**datos["critica"]) if datos.get("critica") else None,
        "intentos": datos.get("intentos", 0),
    }
