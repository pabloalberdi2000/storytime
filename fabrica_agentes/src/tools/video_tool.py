"""Subtítulos por palabra (faster-whisper) y ensamblaje 9:16 con FFmpeg.

Flujo:
  1. faster-whisper transcribe el audio de la voz en off con timestamps por palabra.
  2. Cada estado de subtítulo (una palabra resaltada en amarillo) se renderiza como
     PNG transparente con Pillow. Además se exporta un .ass con los mismos tiempos.
  3. FFmpeg aplica zoom suave (Ken Burns) a cada imagen, las concatena, superpone los
     PNG de subtítulos en su instante exacto y mezcla el audio en un .mp4 1080x1920.

¿Por qué PNG y no el filtro `ass`? El FFmpeg de Homebrew no incluye libass, y el
filtro `ass` no existe ahí. Superponer PNG funciona con cualquier build de FFmpeg.

FFmpeg se ejecuta con `cwd` = carpeta del trabajo y rutas relativas, para evitar
problemas de escapado de rutas (espacios, tildes) en el grafo de filtros.
"""

from __future__ import annotations

import math
import os
import subprocess
from dataclasses import dataclass

from faster_whisper import WhisperModel
from PIL import Image, ImageDraw, ImageFont

FPS = 30
ANCHO, ALTO = 1080, 1920
WHISPER_MODEL_SIZE = os.getenv("WHISPER_MODEL", "base")
PALABRAS_POR_LINEA = 4
PAUSA_MAX_S = 0.6            # Pausa que obliga a abrir una nueva línea de subtítulos.
TAM_FUENTE = 92
MARGEN_INFERIOR = 300        # Por encima de la UI de TikTok/Reels.
ALTURA_BANDA = 420           # Alto del PNG de subtítulos (solo la franja inferior del vídeo).
COLOR_ACTIVA = (255, 214, 0, 255)
COLOR_NORMAL = (255, 255, 255, 255)
COLOR_BORDE = (0, 0, 0, 255)

FUENTES_CANDIDATAS = [
    "/System/Library/Fonts/Supplemental/Arial Black.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]

_whisper: WhisperModel | None = None


@dataclass
class Palabra:
    texto: str
    inicio: float
    fin: float


@dataclass
class Overlay:
    png: str          # Nombre del PNG dentro de la carpeta de trabajo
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
# Exportación .ass (entregable independiente)
# ---------------------------------------------------------------------------

_CABECERA_ASS = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {ANCHO}
PlayResY: {ALTO}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Principal,Arial Black,92,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,7,3,2,80,80,300,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _tiempo_ass(segundos: float) -> str:
    cs = int(round(segundos * 100))
    horas, resto = divmod(cs, 360000)
    minutos, resto = divmod(resto, 6000)
    seg, cs = divmod(resto, 100)
    return f"{horas}:{minutos:02d}:{seg:02d}.{cs:02d}"


def _limpiar_ass(texto: str) -> str:
    # Llaves y barras invertidas tienen significado especial en ASS.
    return texto.replace("{", "").replace("}", "").replace("\\", "")


def generar_ass(estados: list[EstadoSubtitulo], ruta_ass: str) -> str:
    """Escribe el .ass con resaltado amarillo en la palabra activa."""
    eventos = []
    for est in estados:
        partes = []
        for j, texto in enumerate(est.palabras):
            texto = _limpiar_ass(texto)
            if j == est.activa:
                partes.append("{\\c&H0000FFFF&}" + texto + "{\\c&H00FFFFFF&}")
            else:
                partes.append(texto)
        eventos.append(
            f"Dialogue: 0,{_tiempo_ass(est.inicio)},{_tiempo_ass(est.fin)},Principal,,0,0,0,,{' '.join(partes)}"
        )
    with open(ruta_ass, "w", encoding="utf-8") as f:
        f.write(_CABECERA_ASS)
        f.write("\n".join(eventos))
        f.write("\n")
    return ruta_ass


# ---------------------------------------------------------------------------
# Subtítulos quemados: PNG con Pillow
# ---------------------------------------------------------------------------

MARGEN_LATERAL = 90
_RUTA_FUENTE = next((r for r in FUENTES_CANDIDATAS if os.path.isfile(r)), None)
_medidor = ImageDraw.Draw(Image.new("RGBA", (1, 1)))


def _fuente(tamano: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if _RUTA_FUENTE:
        return ImageFont.truetype(_RUTA_FUENTE, tamano)
    # Pillow >= 10.1 permite escalar la fuente por defecto.
    return ImageFont.load_default(size=tamano)


def _fuente_que_cabe(palabras: list[str]) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Mayor tamaño (de TAM_FUENTE hacia abajo) con el que la línea cabe con margen lateral."""
    for tamano in range(TAM_FUENTE, 47, -4):
        fuente = _fuente(tamano)
        espacio = _medidor.textlength(" ", font=fuente)
        total = sum(_medidor.textlength(p, font=fuente) for p in palabras) + espacio * (len(palabras) - 1)
        if total <= ANCHO - 2 * MARGEN_LATERAL:
            return fuente
    return _fuente(48)


def renderizar_subtitulos(estados: list[EstadoSubtitulo], carpeta: str) -> list[Overlay]:
    """Crea un PNG transparente por estado (solo la franja inferior) y devuelve los overlays con sus tiempos."""
    overlays: list[Overlay] = []
    for n, est in enumerate(estados, start=1):
        palabras = [p.upper() for p in est.palabras]
        fuente = _fuente_que_cabe(palabras)
        espacio = _medidor.textlength(" ", font=fuente)
        caja = _medidor.textbbox((0, 0), "AÉgj", font=fuente)
        alto_linea = caja[3] - caja[1]

        img = Image.new("RGBA", (ANCHO, ALTURA_BANDA), (0, 0, 0, 0))
        dibujo = ImageDraw.Draw(img)

        anchos = [dibujo.textlength(p, font=fuente) for p in palabras]
        total = sum(anchos) + espacio * (len(palabras) - 1)
        x = (ANCHO - total) / 2
        y = ALTURA_BANDA - alto_linea - 40  # Texto pegado al borde inferior de la franja

        for i, (palabra, ancho) in enumerate(zip(palabras, anchos)):
            color = COLOR_ACTIVA if i == est.activa else COLOR_NORMAL
            dibujo.text(
                (x, y), palabra, font=fuente, fill=color,
                stroke_width=7, stroke_fill=COLOR_BORDE,
            )
            x += ancho + espacio

        nombre = f"sub_{n:04d}.png"
        img.save(os.path.join(carpeta, nombre), compress_level=1)
        overlays.append(Overlay(png=nombre, inicio=est.inicio, fin=est.fin))
    return overlays


# ---------------------------------------------------------------------------
# FFmpeg
# ---------------------------------------------------------------------------

def _ejecutar(cmd: list[str], cwd: str) -> None:
    resultado = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if resultado.returncode != 0:
        cola = "\n".join(resultado.stderr.strip().splitlines()[-15:])
        raise RuntimeError(f"FFmpeg falló (código {resultado.returncode}):\n{cola}")


def duracion_audio(ruta: str) -> float:
    """Duración en segundos usando ffprobe."""
    resultado = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", ruta],
        capture_output=True, text=True, check=True,
    )
    return float(resultado.stdout.strip())


def ensamblar_video(
    carpeta: str,
    imagenes: list[str],
    audio: str,
    overlays: list[Overlay],
    salida: str,
    duraciones: list[float],
) -> str:
    """Une imágenes con Ken Burns + audio + subtítulos superpuestos en un .mp4 9:16.

    Cada imagen dura lo que dura la voz de su escena (`duraciones[i]` en segundos).
    Todas las rutas deben estar dentro de `carpeta`; se usan como nombres relativos.
    """
    if not imagenes:
        raise ValueError("No hay imágenes para ensamblar el vídeo.")
    if len(duraciones) != len(imagenes):
        raise ValueError(f"Hay {len(imagenes)} imágenes pero {len(duraciones)} duraciones de escena.")

    n_img = len(imagenes)
    idx_audio = n_img
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for img in imagenes:
        cmd += ["-i", img]
    cmd += ["-i", audio]
    for ov in overlays:
        cmd += ["-i", ov.png]

    filtros = []
    for i in range(n_img):
        frames = max(1, math.ceil(duraciones[i] * FPS)) + 1  # +1 frame de margen para no cortar la voz
        # Escala con cobertura a 2x y recorta; zoompan hace el zoom lento hacia el centro.
        filtros.append(
            f"[{i}:v]scale={ANCHO*2}:{ALTO*2}:force_original_aspect_ratio=increase,"
            f"crop={ANCHO*2}:{ALTO*2},"
            f"zoompan=z='min(zoom+0.0012,1.25)':d={frames}"
            f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":s={ANCHO}x{ALTO}:fps={FPS},setsar=1,format=yuv420p[v{i}]"
        )
    concat_in = "".join(f"[v{i}]" for i in range(n_img))
    filtros.append(f"{concat_in}concat=n={n_img}:v=1:a=0[vc]")

    # Subtítulos: cada PNG aparece solo durante su intervalo (enable=between).
    y_banda = ALTO - MARGEN_INFERIOR - ALTURA_BANDA
    actual = "vc"
    for k, ov in enumerate(overlays):
        siguiente = f"o{k}"
        filtros.append(
            f"[{actual}][{idx_audio + 1 + k}:v]overlay=x=0:y={y_banda}"
            f":enable='between(t,{ov.inicio:.3f},{ov.fin:.3f})'[{siguiente}]"
        )
        actual = siguiente
    filtros.append(f"[{actual}]null[vout]")

    cmd += [
        "-filter_complex", ";".join(filtros),
        "-map", "[vout]",
        "-map", f"{idx_audio}:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart",
        salida,
    ]
    _ejecutar(cmd, cwd=carpeta)
    return salida


# ---------------------------------------------------------------------------
# Orquestación del montaje (lo que llama el nodo "montaje" del grafo)
# ---------------------------------------------------------------------------

def montar_video(
    carpeta: str,
    imagenes: list[str],
    audio: str,
    texto: str,
    duraciones: list[float],
) -> dict[str, str]:
    """Transcribe, genera subtítulos y ensambla el .mp4. Devuelve rutas absolutas."""
    audio_nombre = os.path.basename(audio)
    palabras = transcribir_palabras(os.path.join(carpeta, audio_nombre), texto)
    if not palabras:
        raise RuntimeError("faster-whisper no detectó palabras en el audio.")

    estados = _estados_subtitulo(palabras)

    ruta_ass = os.path.join(carpeta, "subtitulos.ass")
    generar_ass(estados, ruta_ass)

    overlays = renderizar_subtitulos(estados, carpeta)

    ruta_mp4 = os.path.join(carpeta, "video_final.mp4")
    ensamblar_video(
        carpeta=carpeta,
        imagenes=[os.path.basename(i) for i in imagenes],
        audio=audio_nombre,
        overlays=overlays,
        salida="video_final.mp4",
        duraciones=duraciones,
    )
    return {"srt_path": ruta_ass, "video_path": ruta_mp4}
