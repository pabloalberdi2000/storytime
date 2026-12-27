"""Flujo de imágenes: una imagen vertical por escena (pollinations.ai), en paralelo.

No lanza excepciones: si alguna escena falla, lo anota en `error_imagenes` para que el
flujo de audio termine igualmente y el reintento del job pida solo las imágenes que faltan.
"""

from __future__ import annotations

import os
import random
from concurrent.futures import ThreadPoolExecutor

from langchain_core.runnables import RunnableConfig

from ..agents import _carpeta_trabajo, _progreso
from ..state import VideoState
from ..tools.image_tool import MIN_BYTES, descargar_imagen


def imagenes_node(state: VideoState, config: RunnableConfig) -> dict:
    guion = state["guion"]
    carpeta = _carpeta_trabajo(state["job_id"])
    semilla_base = random.randint(1, 1_000_000)
    total = len(guion.escenas)

    _progreso(config, f"🎨 Generando {total} imágenes verticales…")

    def generar(indice_escena: int) -> str:
        escena = guion.escenas[indice_escena]
        ruta = os.path.join(carpeta, f"escena_{indice_escena + 1:02d}.jpg")
        # Si la imagen ya se descargó en un intento anterior del mismo job, no se vuelve a pedir.
        if os.path.exists(ruta) and os.path.getsize(ruta) >= MIN_BYTES:
            return ruta
        return descargar_imagen(escena.prompt_imagen, ruta, seed=semilla_base + indice_escena)

    # Tres descargas simultáneas: pollinations tarda ~5-15 s por imagen.
    with ThreadPoolExecutor(max_workers=3) as pool:
        futuros = [pool.submit(generar, i) for i in range(total)]

        imagenes: list[str] = []
        errores: list[str] = []
        for i, futuro in enumerate(futuros):
            try:
                imagenes.append(futuro.result())
            except Exception as exc:  # noqa: BLE001 - se anota y se decide después
                errores.append(f"escena {i + 1}: {exc}")

    if errores:
        _progreso(config, f"⚠️ {len(errores)} de {total} imágenes fallaron. El audio sigue en marcha.")
        return {"error_imagenes": " | ".join(errores)}
    return {"imagenes": imagenes, "error_imagenes": None}
