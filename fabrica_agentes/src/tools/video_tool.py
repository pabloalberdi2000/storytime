"""Subtítulos por palabra con faster-whisper.

Transcribe la voz en off con timestamps por palabra y agrupa las palabras en estados de
subtítulo (una palabra resaltada cada vez). Los estados se pasan a Remotion, que los dibuja.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from faster_whisper import WhisperModel

WHISPER_MODEL_SIZE = os.getenv("WHISPER_MODEL", "base")
PALABRAS_POR_LINEA = 4
PAUSA_MAX_S = 0.6            # Pausa que obliga a abrir una nueva línea de subtítulos.

_whisper: WhisperModel | None = None


@dataclass
class Palabra:
    texto: str
    inicio: float
    fin: float


# ---------------------------------------------------------------------------
# Transcripción con timestamps por palabra
# ---------------------------------------------------------------------------

def _modelo_whisper() -> WhisperModel:
    global _whisper
    if _whisper is None:
        _whisper = WhisperModel(WHISPER_MODEL_SIZE, device="cpu", compute_type="int8")
    return _whisper


def transcribir_palabras(audio_path: str, texto_referencia: str = "") -> list[Palabra]:
    """Devuelve las palabras del audio con sus tiempos. `texto_referencia` ayuda a Whisper con nombres y puntuación."""
    segmentos, _ = _modelo_whisper().transcribe(
        audio_path,
        language="es",
        word_timestamps=True,
        vad_filter=True,
        initial_prompt=texto_referencia[:800] or None,
    )
    palabras: list[Palabra] = []
    for segmento in segmentos:
        for w in segmento.words or []:
            texto = w.word.strip()
            if texto:
                palabras.append(Palabra(texto=texto, inicio=w.start, fin=w.end))
    return palabras


# ---------------------------------------------------------------------------
# Agrupación en líneas y estados de resaltado
# ---------------------------------------------------------------------------

@dataclass
class EstadoSubtitulo:
    palabras: list[str]   # Todas las palabras de la línea visible
    activa: int           # Índice de la palabra resaltada
    inicio: float
    fin: float


def _agrupar_lineas(palabras: list[Palabra]) -> list[list[Palabra]]:
    lineas: list[list[Palabra]] = []
    actual: list[Palabra] = []
    for p in palabras:
        if actual:
            pausa = p.inicio - actual[-1].fin
            if len(actual) >= PALABRAS_POR_LINEA or pausa > PAUSA_MAX_S:
                lineas.append(actual)
                actual = []
        actual.append(p)
    if actual:
        lineas.append(actual)
    return lineas


def _estados_subtitulo(palabras: list[Palabra]) -> list[EstadoSubtitulo]:
    """Un estado por palabra: la línea completa con esa palabra en amarillo mientras suena."""
    estados: list[EstadoSubtitulo] = []
    for linea in _agrupar_lineas(palabras):
        textos = [p.texto for p in linea]
        for i, activa in enumerate(linea):
            inicio = activa.inicio
            # La palabra se mantiene hasta que empieza la siguiente (sin parpadeos).
            fin = linea[i + 1].inicio if i + 1 < len(linea) else activa.fin
            fin = max(fin, inicio + 0.05)
            estados.append(EstadoSubtitulo(textos, i, inicio, fin))
    return estados


# ---------------------------------------------------------------------------
# API para el flujo de vídeo
# ---------------------------------------------------------------------------

def subtitulos_desde_audio(audio_path: str, texto: str) -> list[dict]:
    """Subtítulos listos para Remotion: [{palabras, activa, inicio, fin}] en segundos."""
    palabras = transcribir_palabras(audio_path, texto)
    if not palabras:
        raise RuntimeError("faster-whisper no detectó palabras en el audio.")
    return [
        {
            "palabras": est.palabras,
            "activa": est.activa,
            "inicio": round(est.inicio, 3),
            "fin": round(est.fin, 3),
        }
        for est in _estados_subtitulo(palabras)
    ]
