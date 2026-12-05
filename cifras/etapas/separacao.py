"""Passo 2: separação de fontes com Demucs (opcional).

- Modelo 'htdemucs' (padrão do Demucs): gera drums, bass, vocals e other;
  o violão/guitarra fica em other.wav.
- Modelo 'htdemucs_6s': gera também guitar.wav (experimental, às vezes melhor
  para guitarra).

O Demucs é chamado como processo separado (python -m demucs) para não
travar a interface e para não exigir o PyTorch quando a etapa está desligada.
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

FAIXA_POR_MODELO = {"htdemucs": "other", "htdemucs_6s": "guitar"}


def demucs_disponivel() -> bool:
    # No .exe empacotado não há "python -m demucs"; a separação só funciona
    # rodando pelo código-fonte com o Demucs instalado.
    if getattr(sys, "frozen", False):
        return False
    return importlib.util.find_spec("demucs") is not None


def separar(wav: Path, pasta_saida: Path, modelo: str = "htdemucs") -> Path:
    if not demucs_disponivel():
        raise RuntimeError(
            "Demucs não está instalado. Rode 'pip install demucs' ou desmarque "
            "a opção 'Isolar instrumento'."
        )
    faixa = FAIXA_POR_MODELO.get(modelo, "other")
    cmd = [
        sys.executable, "-m", "demucs",
        "-n", modelo,
        "--two-stems", faixa,      # só separa a faixa desejada x resto (mais rápido)
        "-o", str(pasta_saida),
        str(wav),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Demucs falhou: {proc.stderr.strip()[-800:]}")
    resultado = pasta_saida / modelo / wav.stem / f"{faixa}.wav"
    if not resultado.exists():
        raise RuntimeError(f"Demucs terminou, mas {resultado} não foi gerado.")
    return resultado
