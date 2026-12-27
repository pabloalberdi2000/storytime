"""Generación de voz en off con edge-tts (voces neuronales gratuitas)."""

from __future__ import annotations

import asyncio
import os
import time

import edge_tts

DEFAULT_VOICE = os.getenv("TTS_VOICE", "es-ES-AlvaroNeural")


async def _guardar_audio(texto: str, ruta: str, voz: str) -> None:
    comunicador = edge_tts.Communicate(texto, voz)
    await comunicador.save(ruta)


def generar_audio(texto: str, ruta: str, voz: str = DEFAULT_VOICE, reintentos: int = 3) -> str:
    """Genera un .mp3 con la narración y devuelve la ruta. Reintenta ante fallos de red."""
    if not texto.strip():
        raise ValueError("El texto de la voz en off está vacío.")

    ultimo_error: Exception | None = None
    for intento in range(1, reintentos + 1):
        try:
            # Esta función se ejecuta en un hilo de trabajo, sin event loop activo.
            asyncio.run(_guardar_audio(texto, ruta, voz))
            if os.path.getsize(ruta) < 1024:
                raise RuntimeError("edge-tts devolvió un audio vacío.")
            return ruta
        except Exception as exc:  # noqa: BLE001 - edge-tts lanza excepciones de red heterogéneas
            ultimo_error = exc
            time.sleep(2 * intento)

    raise RuntimeError(f"Fallo generando audio con edge-tts tras {reintentos} intentos: {ultimo_error}")
