"""Punto de entrada: arranca el bot de Telegram y escucha mensajes."""

import logging
import os
import shutil
import sys

from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Debe cargarse ANTES de importar src/: los módulos leen el entorno al importarse.
load_dotenv(os.path.join(BASE_DIR, ".env"))

from src.tools.telegram_bot import construir_aplicacion  # noqa: E402


def comprobar_requisitos() -> str:
    if not os.getenv("GROQ_API_KEY"):
        sys.exit("Falta GROQ_API_KEY en .env (https://console.groq.com/keys)")
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        sys.exit("Falta TELEGRAM_BOT_TOKEN en .env (créalo con @BotFather)")
    if shutil.which("npx") is None:
        sys.exit("No se encuentra npx (Node.js). Instálalo con: brew install node")
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        sys.exit("No se encuentra ffmpeg/ffprobe en el PATH. Instálalo con: brew install ffmpeg")
    os.makedirs(os.path.join(BASE_DIR, "output"), exist_ok=True)
    return token


def main() -> None:
    logging.basicConfig(
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        level=logging.INFO,
    )
    # Silenciamos el ruido HTTP de la librería de Telegram.
    logging.getLogger("httpx").setLevel(logging.WARNING)

    token = comprobar_requisitos()
    app = construir_aplicacion(token)
    print("🏭 Fábrica de Agentes escuchando en Telegram. Ctrl+C para parar.")
    app.run_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    main()
