"""Estado compartido del grafo y esquemas Pydantic (salida estructurada del LLM)."""

from __future__ import annotations

from typing import Literal, TypedDict

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Esquemas Pydantic: el LLM devuelve datos ya validados contra estos modelos.
# ---------------------------------------------------------------------------

TipoEscena = Literal["hook", "comparison", "cardlist", "quote"]
Icono = Literal["persona", "reloj", "corazon", "bombilla", "flecha"]


class Barra(BaseModel):
    etiqueta: str = Field(description="Nombre corto de la barra (1-3 palabras).")
    valor: float = Field(description="Valor numérico que aparece en el texto del autor.")


class Escena(BaseModel):
    texto_voz: str = Field(
        description="Fragmento literal del texto del autor para esta escena (1-2 frases, en español)."
    )
    tipo: TipoEscena = Field(
        description=(
            "hook: gancho con icono (primera escena). "
            "comparison: cifra destacada y 2 barras, SOLO si el texto da dos cantidades comparables. "
            "cardlist: 2 a 4 puntos clave tomados del texto. "
            "quote: frase de reflexión o cierre."
        )
    )
    titulo: str | None = Field(default=None, description="Texto corto para la pastilla amarilla (máx. 6 palabras), tomado del texto.")
    icono: Icono | None = Field(default=None, description="Solo para hook: el icono que acompaña al gancho.")
    cifra: str | None = Field(default=None, description="Solo para comparison: la cifra destacada, tal como aparece en el texto.")
    barras: list[Barra] | None = Field(default=None, description="Solo para comparison: exactamente 2 barras.")
    puntos: list[str] | None = Field(default=None, description="Solo para cardlist: 2 a 4 puntos clave.")
    cita: str | None = Field(default=None, description="Solo para quote: la frase a destacar.")
    autor: str | None = Field(default=None, description="Opcional, solo para quote.")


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
    audio_path: str               # Ruta al .mp3 de la voz en off (todas las escenas unidas)
    duraciones: list[float]       # Segundos de voz de cada escena (marcan cuánto dura cada escena visual)
    video_path: str               # Ruta al .mp4 final
    social: PaqueteSocial | None
    error: str | None
