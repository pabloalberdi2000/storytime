"""Render de la infografía animada con Remotion.

Python escribe los datos de la composición (escenas, subtítulos y voz) dentro de
video_engine/public/ y lanza `npx remotion render`. El render se hace en un
proceso aparte de Node; si falla, se devuelve el final del log de Remotion.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MOTOR_DIR = os.path.join(BASE_DIR, "video_engine")
PUBLIC_DIR = os.path.join(MOTOR_DIR, "public")
COMPOSICION = "Infografia"


def _escribir_datos(escenas: list[dict], duracion_total: float, titulo: str,
                    subtitulos: list[dict], audio: str) -> None:
    os.makedirs(PUBLIC_DIR, exist_ok=True)
    with open(os.path.join(PUBLIC_DIR, "scenes.json"), "w", encoding="utf-8") as f:
        json.dump({"titulo": titulo, "duracion_total": duracion_total, "escenas": escenas},
                  f, ensure_ascii=False, indent=2)
    with open(os.path.join(PUBLIC_DIR, "subtitles.json"), "w", encoding="utf-8") as f:
        json.dump(subtitulos, f, ensure_ascii=False)
    shutil.copyfile(audio, os.path.join(PUBLIC_DIR, "audio.mp3"))


def renderizar(escenas: list[dict], duracion_total: float, titulo: str,
               subtitulos: list[dict], audio: str, salida: str) -> str:
    """Escribe los datos, renderiza la composición y devuelve la ruta del .mp4."""
    _escribir_datos(escenas, duracion_total, titulo, subtitulos, audio)
    cmd = ["npx", "remotion", "render", "src/index.ts", COMPOSICION, salida,
           "--codec=h264", "--log=error"]
    resultado = subprocess.run(cmd, cwd=MOTOR_DIR, capture_output=True, text=True)
    if resultado.returncode != 0 or not os.path.exists(salida):
        cola = "\n".join((resultado.stderr or resultado.stdout).strip().splitlines()[-15:])
        raise RuntimeError(f"Remotion falló (código {resultado.returncode}):\n{cola}")
    return salida
