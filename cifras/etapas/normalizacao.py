"""Passo 1: normalização com FFmpeg -> WAV mono 22.050 Hz."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

TAXA_AMOSTRAGEM = 22050


def localizar_ffmpeg() -> str:
    # 1) ffmpeg.exe ao lado do executável (versão empacotada para Windows)
    if getattr(sys, "frozen", False):
        for pasta in (Path(sys.executable).parent, Path(getattr(sys, "_MEIPASS", "."))):
            for nome in ("ffmpeg.exe", "ffmpeg"):
                if (pasta / nome).is_file():
                    return str(pasta / nome)
    # 2) ffmpeg instalado no PATH
    caminho = shutil.which("ffmpeg")
    if not caminho:
        raise RuntimeError(
            "FFmpeg não encontrado. Instale-o e deixe o executável no PATH "
            "(Windows: 'winget install ffmpeg')."
        )
    return caminho


def normalizar(entrada: Path, saida: Path, taxa: int = TAXA_AMOSTRAGEM) -> Path:
    """Converte qualquer formato suportado pelo FFmpeg para WAV PCM 16 bits, mono."""
    saida.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        localizar_ffmpeg(), "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(entrada),
        "-ac", "1",            # mono
        "-ar", str(taxa),      # 22.050 Hz
        "-c:a", "pcm_s16le",
        str(saida),
    ]
    # CREATE_NO_WINDOW: no Windows, não abre uma janela preta de console
    flags = 0x08000000 if sys.platform == "win32" else 0
    proc = subprocess.run(cmd, capture_output=True, text=True, creationflags=flags)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg falhou: {proc.stderr.strip()}")
    return saida
