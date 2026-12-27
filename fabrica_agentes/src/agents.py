"""Prompts y nodos de los agentes: Director, Crítico, Arte y Social.

Los nodos "montaje" y "arte" no son LLM: orquestan herramientas deterministas
(edge-tts, pollinations.ai, faster-whisper, FFmpeg). Todos reportan su progreso
mediante un callback inyectado en `config["configurable"]["progress"]`.
"""

from __future__ import annotations

import json
import os
import random
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from functools import lru_cache

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langchain_groq import ChatGroq

from .state import GuionVideo, PaqueteSocial, ResultadoCritica, VideoState
from .tools.image_tool import descargar_imagen
from .tools.tts_tool import generar_audio
from .tools.video_tool import montar_video

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA_EJEMPLOS = os.path.join(BASE_DIR, "estilo", "ejemplos.txt")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")

GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
NUM_ESCENAS = int(os.getenv("NUM_ESCENAS", "5"))
MAX_INTENTOS = int(os.getenv("MAX_INTENTOS", "3"))
TTS_VOICE = os.getenv("TTS_VOICE", "es-ES-AlvaroNeural")
NOTA_MINIMA_APROBADO = 7


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

PROMPT_DIRECTOR = """Eres el DIRECTOR de una fábrica de vídeos verticales (9:16) para TikTok e Instagram Reels.
Conviertes una reflexión personal en un guion de EXACTAMENTE {n} escenas.

Reglas de guion:
- Narración en primera persona, en español, con tono cercano, honesto y reflexivo.
- La primera escena es un gancho de una frase que detenga el scroll.
- Cada texto_voz tiene 1 o 2 frases, máximo 25 palabras.
- Entre todas las escenas, la narración dura entre 25 y 45 segundos hablada.
- Evita clichés motivacionales vacíos ("tú puedes", "nunca te rindas").
- La última escena cierra con una idea que invite a reflexionar.

Reglas de imagen (prompt_imagen):
- Escrito en INGLÉS, describe una escena realista o cinematográfica en formato vertical.
- Sin texto, letras, logotipos ni personas reconocibles.
- Mantén coherencia visual entre escenas (mismo estilo, paleta y época).

Aprende el ESTILO del autor a partir de estos ejemplos. No los copies, imita su voz:
<ejemplos>
{ejemplos}
</ejemplos>
"""

PROMPT_CRITICO = """Eres el CRÍTICO de calidad de una fábrica de vídeos virales. Evalúas un guion con rigor.

Criterios (cada uno pesa en la nota de 0 a 10):
1. Gancho: ¿la primera escena detiene el scroll?
2. Autenticidad: ¿suena a una persona real reflexionando, sin clichés ni frases vacías?
3. Estilo: ¿se parece al tono de los ejemplos del autor?
4. Ritmo: ¿la narración total dura entre 25 y 45 segundos y cada escena es breve?
5. Cierre: ¿la última escena deja una idea memorable?
6. Imágenes: ¿los prompt_imagen están en inglés, son verticales y no piden texto ni personas reconocibles?

Marca aprobado=true solo si la puntuación es {minimo} o más y no hay fallos graves.
Si no está aprobado, el feedback debe ser concreto: qué escena cambiar y cómo.

Ejemplos de referencia del autor:
<ejemplos>
{ejemplos}
</ejemplos>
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

def director_node(state: VideoState, config: RunnableConfig) -> dict:
    intento = state.get("intentos", 0) + 1
    _progreso(config, f"🎬 Director escribiendo guion (versión {intento})…")

    instrucciones_extra = ""
    critica = state.get("critica")
    if critica is not None and not critica.aprobado:
        instrucciones_extra = (
            f"\n\nEl Crítico rechazó la versión anterior (nota {critica.puntuacion}/10). "
            f"Corrige obligatoriamente:\n{critica.feedback}"
        )

    llm = _llm(temperatura=0.9).with_structured_output(GuionVideo, method="json_schema")
    guion: GuionVideo = llm.invoke([
        SystemMessage(content=PROMPT_DIRECTOR.format(n=NUM_ESCENAS, ejemplos=_ejemplos())),
        HumanMessage(content=f'Reflexión del autor:\n"""{state["idea"]}"""{instrucciones_extra}'),
    ])
    return {"guion": guion}


# ---------------------------------------------------------------------------
# Nodo 2: Crítico (LLM + comprobaciones deterministas)
# ---------------------------------------------------------------------------

def critico_node(state: VideoState, config: RunnableConfig) -> dict:
    _progreso(config, "🧐 Crítico evaluando el guion…")
    guion = state["guion"]
    intentos = state.get("intentos", 0) + 1

    # Comprobación estructural: no gastamos LLM si el número de escenas es incorrecto.
    if len(guion.escenas) != NUM_ESCENAS:
        critica = ResultadoCritica(
            aprobado=False,
            puntuacion=0,
            feedback=f"El guion debe tener exactamente {NUM_ESCENAS} escenas y tiene {len(guion.escenas)}.",
        )
        return {"critica": critica, "intentos": intentos}

    llm = _llm(temperatura=0.2).with_structured_output(ResultadoCritica, method="json_schema")
    critica: ResultadoCritica = llm.invoke([
        SystemMessage(content=PROMPT_CRITICO.format(minimo=NOTA_MINIMA_APROBADO, ejemplos=_ejemplos())),
        HumanMessage(content=f"Guion a evaluar (JSON):\n{guion.model_dump_json(indent=2)}"),
    ])
    # Aplicamos el umbral en código para no depender solo del booleano del modelo.
    critica.aprobado = critica.aprobado and critica.puntuacion >= NOTA_MINIMA_APROBADO
    return {"critica": critica, "intentos": intentos}


def ruta_tras_critica(state: VideoState) -> str:
    """Arista condicional: vuelve al Director o avanza a producción."""
    if state["critica"].aprobado:
        return "arte"
    if state.get("intentos", 0) >= MAX_INTENTOS:
        # Límite alcanzado: se produce con la mejor versión disponible en vez de bloquear el flujo.
        return "arte"
    return "director"


# ---------------------------------------------------------------------------
# Nodo 3: Arte (imágenes en paralelo + voz en off)
# ---------------------------------------------------------------------------

def arte_node(state: VideoState, config: RunnableConfig) -> dict:
    guion = state["guion"]
    carpeta = _carpeta_trabajo(state["job_id"])
    semilla_base = random.randint(1, 1_000_000)
    total = len(guion.escenas)

    _progreso(config, f"🎨 Generando {total} imágenes verticales…")

    def generar(indice_escena: int) -> str:
        escena = guion.escenas[indice_escena]
        ruta = os.path.join(carpeta, f"escena_{indice_escena + 1:02d}.jpg")
        return descargar_imagen(escena.prompt_imagen, ruta, seed=semilla_base + indice_escena)

    # Tres descargas simultáneas: pollinations tarda ~5-15 s por imagen.
    with ThreadPoolExecutor(max_workers=3) as pool:
        imagenes = list(pool.map(generar, range(total)))

    _progreso(config, "🎙️ Generando voz en off…")
    audio = generar_audio(
        _texto_narracion(guion),
        os.path.join(carpeta, "voz.mp3"),
        voz=TTS_VOICE,
    )
    return {"imagenes": imagenes, "audio_path": audio}


# ---------------------------------------------------------------------------
# Nodo 4: Montaje (faster-whisper + FFmpeg)
# ---------------------------------------------------------------------------

def montaje_node(state: VideoState, config: RunnableConfig) -> dict:
    _progreso(config, "✂️ Transcribiendo palabras y montando el vídeo 9:16 (puede tardar un par de minutos)…")
    carpeta = _carpeta_trabajo(state["job_id"])
    rutas = montar_video(
        carpeta=carpeta,
        imagenes=state["imagenes"],
        audio=state["audio_path"],
        texto=_texto_narracion(state["guion"]),
    )
    return {"srt_path": rutas["srt_path"], "video_path": rutas["video_path"]}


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
