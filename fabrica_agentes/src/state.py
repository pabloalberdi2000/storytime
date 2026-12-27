"""Estado compartido del grafo y esquemas Pydantic (salida estructurada del LLM)."""

from __future__ import annotations

from typing import TypedDict

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Esquemas Pydantic: el LLM devuelve datos ya validados contra estos modelos.
# ---------------------------------------------------------------------------

class Escena(BaseModel):
    texto_voz: str = Field(
        description="Fragmento de la voz en off para esta escena (1-2 frases, en español)."
    )
    prompt_imagen: str = Field(
        description=(
            "Prompt en INGLÉS para generar una imagen vertical 9:16 para esta escena. "
            "Describe sujeto, ambiente, iluminación y estilo fotográfico. Sin texto ni letras en la imagen."
        )
    )


class GuionVideo(BaseModel):
    titulo: str = Field(description="Título corto e interno del vídeo.")
    escenas: list[Escena] = Field(description="Escenas ordenadas que forman el vídeo completo.")


class ResultadoCritica(BaseModel):
    aprobado: bool = Field(description="True si el guion cumple todos los criterios de calidad.")
    puntuacion: int = Field(description="Calidad global del guion, entero de 0 a 10.")
    feedback: str = Field(description="Instrucciones concretas para mejorar el guion si no está aprobado.")


class PaqueteSocial(BaseModel):
    caption: str = Field(description="Descripción para TikTok/Reels: gancho en la primera línea, máx. 150 caracteres.")
    hashtags: list[str] = Field(description="5 a 8 hashtags en minúsculas, sin espacios, con el símbolo #.")


# ---------------------------------------------------------------------------
# Estado del grafo LangGraph.
# ---------------------------------------------------------------------------

class VideoState(TypedDict, total=False):
    job_id: str                   # Identificador único del trabajo (carpeta en output/)
    idea: str                     # Reflexión original enviada por el usuario
    guion: GuionVideo | None      # Último guion generado por el Director
    critica: ResultadoCritica | None
    intentos: int                 # Nº de iteraciones Director <-> Crítico
    imagenes: list[str]           # Rutas a las imágenes 1080x1920
    error_imagenes: str | None    # Escenas que no se pudieron descargar (no bloquea el audio)
    audio_path: str               # Ruta al .mp3 de la voz en off (todas las escenas unidas)
    duraciones: list[float]       # Segundos de voz de cada escena (marcan la duración de cada imagen)
    srt_path: str                 # Ruta al .ass con los subtítulos quemables
    video_path: str               # Ruta al .mp4 final
    social: PaqueteSocial | None
    error: str | None
