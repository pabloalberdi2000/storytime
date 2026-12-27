"""Descarga de imágenes verticales (1080x1920) desde pollinations.ai (sin API key)."""

from __future__ import annotations

import time
from urllib.parse import quote

import requests

POLLINATIONS_URL = "https://image.pollinations.ai/prompt/{prompt}"
ANCHO, ALTO = 1080, 1920
MIN_BYTES = 2048  # Por debajo de esto normalmente es una página de error, no una imagen.


def descargar_imagen(
    prompt: str,
    ruta: str,
    seed: int,
    timeout: int = 120,
    reintentos: int = 3,
) -> str:
    """Descarga una imagen vertical para `prompt` y la guarda en `ruta`."""
    url = POLLINATIONS_URL.format(prompt=quote(prompt, safe=""))
    params = {
        "width": ANCHO,
        "height": ALTO,
        "seed": seed,        # Seed fija por escena: regenerar un vídeo reproduce composiciones parecidas.
        "nologo": "true",
        "model": "flux",
    }

    ultimo_error: Exception | None = None
    for intento in range(1, reintentos + 1):
        try:
            respuesta = requests.get(url, params=params, timeout=timeout)
            respuesta.raise_for_status()
            tipo = respuesta.headers.get("Content-Type", "")
            if not tipo.startswith("image/") or len(respuesta.content) < MIN_BYTES:
                raise RuntimeError(f"Respuesta no válida (Content-Type={tipo}, bytes={len(respuesta.content)})")
            with open(ruta, "wb") as fichero:
                fichero.write(respuesta.content)
            return ruta
        except (requests.RequestException, RuntimeError) as exc:
            ultimo_error = exc
            time.sleep(3 * intento)

    raise RuntimeError(f"Fallo descargando imagen de pollinations.ai tras {reintentos} intentos: {ultimo_error}")
