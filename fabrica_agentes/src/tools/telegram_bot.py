"""Bot de Telegram: recibe la reflexión, muestra progreso y devuelve el vídeo con botones de aprobación.

Flujo de usuario:
  1. El usuario envía un texto (reflexión personal).
  2. El bot edita un mensaje de estado mientras corren los agentes.
  3. Envía el .mp4 con los botones inline:
       - "Aprobar y Publicar": deja el paquete (vídeo + caption + hashtags) listo para subir.
       - "Regenerar": vuelve a ejecutar el grafo con la misma reflexión.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from ..graph import ejecutar_pipeline
from ..agents import OUTPUT_DIR

log = logging.getLogger(__name__)

BOTON_APROBAR = "✅ Aprobar y Publicar"
BOTON_REGENERAR = "🔄 Regenerar"
CLAVE_SEMAFORO = "semaforo"
MIN_CARACTERES = 40
MAX_CARACTERES = 3000
MAX_CAPTION = 1000  # Límite de Telegram: 1024 caracteres por caption.


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def _chat_permitido(chat_id: int) -> bool:
    permitidos = {c.strip() for c in os.getenv("TELEGRAM_ALLOWED_CHAT_IDS", "").split(",") if c.strip()}
    if not permitidos:
        log.warning("TELEGRAM_ALLOWED_CHAT_IDS vacío: el bot responde a cualquier usuario.")
        return True
    return str(chat_id) in permitidos


def _teclado(job_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton(BOTON_APROBAR, callback_data=f"aprobar|{job_id}"),
        InlineKeyboardButton(BOTON_REGENERAR, callback_data=f"regenerar|{job_id}"),
    ]])


def _leer_ficha(job_id: str) -> dict | None:
    ruta = os.path.join(OUTPUT_DIR, job_id, "ficha.json")
    if not os.path.isfile(ruta):
        return None
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def _escribir_ficha(job_id: str, ficha: dict) -> None:
    ruta = os.path.join(OUTPUT_DIR, job_id, "ficha.json")
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(ficha, f, ensure_ascii=False, indent=2)


def _texto_caption(caption: str, hashtags: list[str]) -> str:
    texto = f"{caption}\n\n{' '.join(hashtags)}"
    return texto[:MAX_CAPTION]


# ---------------------------------------------------------------------------
# Generación de vídeo (compartida por mensajes y por "Regenerar")
# ---------------------------------------------------------------------------

async def _generar_y_enviar(chat_id: int, idea: str, context: ContextTypes.DEFAULT_TYPE) -> None:
    bot = context.bot
    semaforo: asyncio.Semaphore = context.application.bot_data[CLAVE_SEMAFORO]

    mensaje_estado = await bot.send_message(
        chat_id,
        "⏳ En cola, hay otro vídeo procesándose…" if semaforo.locked() else "⏳ Iniciando agentes…",
    )

    loop = asyncio.get_running_loop()
    ultimo_texto = {"valor": ""}

    async def _editar(texto: str) -> None:
        if texto == ultimo_texto["valor"]:
            return
        ultimo_texto["valor"] = texto
        try:
            await mensaje_estado.edit_text(texto)
        except Exception:  # noqa: BLE001 - un fallo de edición no debe parar la generación
            log.debug("No se pudo editar el mensaje de estado", exc_info=True)

    def progreso(texto: str) -> None:
        # Llamado desde el hilo del grafo: lo enviamos al event loop del bot.
        asyncio.run_coroutine_threadsafe(_editar(texto), loop)

    async with semaforo:
        try:
            estado = await asyncio.to_thread(ejecutar_pipeline, idea, progreso)
        except Exception as exc:  # noqa: BLE001
            log.exception("Fallo en el pipeline")
            await _editar("❌ Ha fallado la generación. Revisa los logs del terminal.")
            await bot.send_message(chat_id, f"Detalle del error:\n{str(exc)[:3000]}")
            return

    await _editar("✅ Vídeo listo. Revísalo y decide:")
    social = estado["social"]
    with open(estado["video_path"], "rb") as video:
        await bot.send_video(
            chat_id,
            video=video,
            caption=_texto_caption(social.caption, social.hashtags),
            supports_streaming=True,
            width=1080,
            height=1920,
            reply_markup=_teclado(estado["job_id"]),
        )


# ---------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _chat_permitido(update.effective_chat.id):
        await update.message.reply_text("No estás autorizado a usar este bot.")
        return
    await update.message.reply_text(
        "🏭 Fábrica de Agentes\n\n"
        "Envíame una reflexión personal (mínimo "
        f"{MIN_CARACTERES} caracteres) y te devolveré un vídeo vertical 9:16 "
        "con voz en off, imágenes y subtítulos."
    )


async def procesar_idea(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    if not _chat_permitido(chat_id):
        await update.message.reply_text("No estás autorizado a usar este bot.")
        return

    idea = (update.message.text or "").strip()
    if len(idea) < MIN_CARACTERES:
        await update.message.reply_text(f"La reflexión es muy corta. Escribe al menos {MIN_CARACTERES} caracteres.")
        return
    if len(idea) > MAX_CARACTERES:
        await update.message.reply_text(f"La reflexión es muy larga (máx. {MAX_CARACTERES} caracteres).")
        return

    await _generar_y_enviar(chat_id, idea, context)


async def on_boton(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    consulta = update.callback_query
    await consulta.answer()

    chat_id = consulta.message.chat_id
    if not _chat_permitido(chat_id):
        return

    accion, _, job_id = (consulta.data or "").partition("|")
    ficha = _leer_ficha(job_id) if job_id else None
    if ficha is None:
        await consulta.message.reply_text("No encuentro los datos de este vídeo (¿se borró la carpeta output/?).")
        return

    if accion == "aprobar":
        await _aprobar(consulta, ficha)
    elif accion == "regenerar":
        await consulta.edit_message_reply_markup(reply_markup=None)
        await _generar_y_enviar(chat_id, ficha["idea"], context)


async def _aprobar(consulta, ficha: dict) -> None:
    job_id = ficha["job_id"]
    ficha["estado"] = "aprobado"
    _escribir_ficha(job_id, ficha)

    await consulta.edit_message_reply_markup(reply_markup=None)
    social = ficha["social"]
    await consulta.message.reply_text(
        "✅ Aprobado. Paquete listo para publicar en TikTok / Reels:\n\n"
        f"📁 Vídeo: output/{job_id}/video_final.mp4\n\n"
        f"{_texto_caption(social['caption'], social['hashtags'])}\n\n"
        "ℹ️ La subida automática aún no está integrada: publica el vídeo y el texto manualmente."
    )


# ---------------------------------------------------------------------------
# Construcción de la aplicación
# ---------------------------------------------------------------------------

def construir_aplicacion(token: str) -> Application:
    app = ApplicationBuilder().token(token).build()
    # Una sola generación a la vez: FFmpeg y Whisper son intensivos en CPU.
    app.bot_data[CLAVE_SEMAFORO] = asyncio.Semaphore(1)

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, procesar_idea))
    app.add_handler(CallbackQueryHandler(on_boton))
    return app
