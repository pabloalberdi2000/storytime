"""Prompts y nodos de los agentes: Director, Crítico, Arte y Social.

Los flujos de producción (src/flujos/: imágenes, audio y vídeo) no son LLM: orquestan
herramientas deterministas (edge-tts, pollinations.ai, faster-whisper, FFmpeg). Todos reportan su progreso
mediante un callback inyectado en `config["configurable"]["progress"]`.
"""

from __future__ import annotations

import difflib
import json
import math
import os
import re
from datetime import datetime
from functools import lru_cache

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langchain_groq import ChatGroq

from .state import GuionVideo, PaqueteSocial, ResultadoCritica, VideoState

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA_EJEMPLOS = os.path.join(BASE_DIR, "estilo", "ejemplos.txt")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")

GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
CARACTERES_POR_ESCENA = int(os.getenv("CARACTERES_POR_ESCENA", "400"))
MIN_ESCENAS, MAX_ESCENAS = 3, 15
UMBRAL_FIDELIDAD = 0.9  # Proporción mínima del texto del autor que debe conservarse
MAX_INTENTOS = int(os.getenv("MAX_INTENTOS", "3"))
TTS_VOICE = os.getenv("TTS_VOICE", "es-ES-AlvaroNeural")
NOTA_MINIMA_APROBADO = 7


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

PROMPT_DIRECTOR = """Eres el DIRECTOR de una fábrica de vídeos verticales (9:16) para TikTok e Instagram Reels.
Tu trabajo es REPARTIR el texto del autor en escenas. No lo reescribes: apenas lo tocas.

Reglas de texto (muy importantes):
- Divide el texto del autor en EXACTAMENTE {n} escenas consecutivas, en el mismo orden.
- El texto_voz de cada escena es un fragmento literal del texto del autor. Unidos en orden, deben reproducir todo el texto original.
- No añadas, no resumas y no cambies palabras. Solo puedes corregir erratas evidentes.
- Corta en finales de frase o de idea. Cada escena debe tener sentido por sí sola.

Reglas de imagen (prompt_imagen):
- Escrito en INGLÉS, describe una escena realista o cinematográfica en formato vertical 9:16.
- Sin texto, letras, logotipos ni personas reconocibles.
- Mantén coherencia visual entre escenas (mismo estilo, paleta y época) y que cada imagen refleje su fragmento.
"""

PROMPT_CRITICO = """Eres el CRÍTICO de calidad de una fábrica de vídeos virales. Revisas la división del guion.
El texto del autor no se puede cambiar; solo se comprueba cómo está repartido y las imágenes.

Criterios (cada uno pesa en la nota de 0 a 10):
1. Cortes: cada escena es una idea completa y los cortes caen en pausas naturales.
2. Imágenes: los prompt_imagen están en inglés, son verticales y no piden texto ni personas reconocibles.
3. Coherencia: cada prompt_imagen refleja su fragmento de texto y las escenas mantienen un mismo estilo visual.
4. Erratas: las correcciones al texto son mínimas y no cambian el sentido.

Marca aprobado=true solo si la puntuación es {minimo} o más y no hay fallos graves.
Si no está aprobado, el feedback debe ser concreto: qué escena cambiar y cómo.
"""

PROMPT_SOCIAL = """Eres el Community Manager de una cuenta de reflexiones personales en TikTok e Instagram.
Escribe la descripción (caption) y los hashtags para publicar este vídeo.
- Caption: primera línea con gancho, tono cercano, máximo 150 caracteres, sin emojis en exceso.
- Hashtags: entre 5 y 8, en minúsculas, sin espacios, con #, mezcla de temas amplios y de nicho.
"""


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _ejemplos() -> str:
    with open(RUTA_EJEMPLOS, encoding="utf-8") as f:
        return f.read().strip()


def _llm(temperatura: float) -> ChatGroq:
    # GROQ_API_KEY se lee del entorno automáticamente.
    return ChatGroq(model=GROQ_MODEL, temperature=temperatura, max_retries=3)


def _progreso(config: RunnableConfig | None, texto: str) -> None:
    callback = ((config or {}).get("configurable") or {}).get("progress")
    if callback:
        callback(texto)


def _carpeta_trabajo(job_id: str) -> str:
    carpeta = os.path.join(OUTPUT_DIR, job_id)
    os.makedirs(carpeta, exist_ok=True)
    return carpeta


def _texto_narracion(guion: GuionVideo) -> str:
    return " ".join(escena.texto_voz.strip() for escena in guion.escenas)


# ---------------------------------------------------------------------------
# Nodo 1: Director (LLM, Structured Output)
# ---------------------------------------------------------------------------

def escenas_objetivo(texto: str) -> int:
    """Nº de escenas según la longitud del texto: una escena por CARACTERES_POR_ESCENA."""
    return min(MAX_ESCENAS, max(MIN_ESCENAS, round(len(texto) / CARACTERES_POR_ESCENA)))


def _palabras(texto: str) -> list[str]:
    return re.findall(r"\w+", texto.lower())


def fidelidad(original: str, dividido: str) -> float:
    """Proporción (0-1) del texto original que se conserva al unir las escenas."""
    return difflib.SequenceMatcher(None, _palabras(original), _palabras(dividido), autojunk=False).ratio()


def director_node(state: VideoState, config: RunnableConfig) -> dict:
    intento = state.get("intentos", 0) + 1
    _progreso(config, f"🎬 Director repartiendo el texto (versión {intento})…")

    instrucciones_extra = ""
    critica = state.get("critica")
    if critica is not None and not critica.aprobado:
        instrucciones_extra = (
            f"\n\nEl Crítico rechazó la versión anterior (nota {critica.puntuacion}/10). "
            f"Corrige obligatoriamente:\n{critica.feedback}"
        )

    n = escenas_objetivo(state["idea"])
    llm = _llm(temperatura=0.3).with_structured_output(GuionVideo, method="json_schema")
    guion: GuionVideo = llm.invoke([
        SystemMessage(content=PROMPT_DIRECTOR.format(n=n)),
        HumanMessage(content=f'Texto del autor:\n"""{state["idea"]}"""{instrucciones_extra}'),
    ])
    return {"guion": guion}


# ---------------------------------------------------------------------------
# Nodo 2: Crítico (comprobaciones deterministas + LLM)
# ---------------------------------------------------------------------------

def critico_node(state: VideoState, config: RunnableConfig) -> dict:
    _progreso(config, "🧐 Crítico evaluando el guion…")
    guion = state["guion"]
    intentos = state.get("intentos", 0) + 1

    # Nº de escenas: tolerancia del 20 % sobre el objetivo (mínimo ±1).
    objetivo = escenas_objetivo(state["idea"])
    tolerancia = max(1, objetivo // 5)
    if abs(len(guion.escenas) - objetivo) > tolerancia:
        critica = ResultadoCritica(
            aprobado=False,
            puntuacion=0,
            feedback=f"El guion debe tener unas {objetivo} escenas (±{tolerancia}) y tiene {len(guion.escenas)}.",
        )
        return {"critica": critica, "intentos": intentos}

    # Fidelidad: el texto del autor debe conservarse casi entero.
    texto_escenas = " ".join(e.texto_voz for e in guion.escenas)
    ratio = fidelidad(state["idea"], texto_escenas)
    if ratio < UMBRAL_FIDELIDAD:
        critica = ResultadoCritica(
            aprobado=False,
            puntuacion=0,
            feedback=(
                f"Has reescrito demasiado el texto (conservado {ratio:.0%}, mínimo {UMBRAL_FIDELIDAD:.0%}). "
                "Usa fragmentos literales del texto del autor y no añadas ni resumas."
            ),
        )
        return {"critica": critica, "intentos": intentos}

    llm = _llm(temperatura=0.2).with_structured_output(ResultadoCritica, method="json_schema")
    critica: ResultadoCritica = llm.invoke([
        SystemMessage(content=PROMPT_CRITICO.format(minimo=NOTA_MINIMA_APROBADO)),
        HumanMessage(content=f"Guion a evaluar (JSON):\n{guion.model_dump_json(indent=2)}"),
    ])
    # Aplicamos el umbral en código para no depender solo del booleano del modelo.
    critica.aprobado = critica.aprobado and critica.puntuacion >= NOTA_MINIMA_APROBADO
    return {"critica": critica, "intentos": intentos}


def ruta_tras_critica(state: VideoState) -> str:
    """Arista condicional: vuelve al Director o avanza a producción."""
    if state["critica"].aprobado:
        return "produccion"
    if state.get("intentos", 0) >= MAX_INTENTOS:
        # Límite alcanzado: se produce con la mejor versión disponible en vez de bloquear el flujo.
        return "produccion"
    return "director"


# ---------------------------------------------------------------------------
# Nodo 5: Social (caption y hashtags) + ficha del trabajo
# ---------------------------------------------------------------------------

def social_node(state: VideoState, config: RunnableConfig) -> dict:
    _progreso(config, "📝 Redactando caption y hashtags…")
    guion = state["guion"]

    try:
        llm = _llm(temperatura=0.7).with_structured_output(PaqueteSocial, method="json_schema")
        social: PaqueteSocial = llm.invoke([
            SystemMessage(content=PROMPT_SOCIAL),
            HumanMessage(content=f"Título: {guion.titulo}\nNarración: {_texto_narracion(guion)}"),
        ])
    except Exception:  # noqa: BLE001 - el caption no debe tumbar un vídeo ya renderizado
        social = PaqueteSocial(caption=guion.titulo, hashtags=["#reflexion", "#desarrollopersonal"])

    carpeta = _carpeta_trabajo(state["job_id"])
    ficha = {
        "job_id": state["job_id"],
        "creado": datetime.now().isoformat(timespec="seconds"),
        "idea": state["idea"],
        "titulo": guion.titulo,
        "guion": guion.model_dump(),
        "critica": state["critica"].model_dump() if state.get("critica") else None,
        "intentos": state.get("intentos", 0),
        "social": social.model_dump(),
        "video": os.path.basename(state["video_path"]),
    }
    with open(os.path.join(carpeta, "ficha.json"), "w", encoding="utf-8") as f:
        json.dump(ficha, f, ensure_ascii=False, indent=2)

    return {"social": social}
