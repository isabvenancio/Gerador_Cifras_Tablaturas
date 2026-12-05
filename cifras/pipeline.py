"""Orquestra o Worker: os 4 passos em sequência, com aviso de progresso."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .etapas import cifras as etapa_cifras
from .etapas import tablatura as etapa_tab
from .notas import Nota

Progresso = Callable[[int, str], None]  # (passo 1..4, mensagem)


@dataclass
class Opcoes:
    separar: bool = False           # Demucs; desligado para gravações só de violão
    modelo_demucs: str = "htdemucs"
    janela: float = 1.0             # segundos por janela de cifra
    metodo_cifra: str = "templates" # "templates" ou "music21"
    gerar_tab: bool = True
    limiar_onset: float = 0.5
    limiar_frame: float = 0.3


@dataclass
class Resultado:
    pasta: Path
    audio_tocavel: Path | None
    notas: list[Nota]
    acordes: list[etapa_cifras.Acorde]
    tablatura: str
    tempos: dict[str, float] = field(default_factory=dict)


def executar(entrada: Path, pasta_saida: Path, opcoes: Opcoes,
             progresso: Progresso = lambda p, m: None) -> Resultado:
    entrada = Path(entrada)
    pasta = Path(pasta_saida) / entrada.stem
    pasta.mkdir(parents=True, exist_ok=True)
    tempos: dict[str, float] = {}
    audio_tocavel: Path | None = entrada

    if entrada.suffix.lower() in (".mid", ".midi"):
        # Atalho para testes/avaliação: pula as etapas de áudio.
        from .etapas.transcricao import ler_midi
        progresso(3, "Lendo arquivo MIDI (etapas 1 a 3 puladas)")
        notas = ler_midi(entrada)
        audio_tocavel = None
    else:
        from .etapas.normalizacao import normalizar
        from .etapas.transcricao import transcrever

        t = time.perf_counter()
        progresso(1, "Normalizando áudio com FFmpeg (WAV mono 22.050 Hz)")
        wav = normalizar(entrada, pasta / "normalizado.wav")
        tempos["normalizacao"] = time.perf_counter() - t

        if opcoes.separar:
            from .etapas.separacao import separar
            t = time.perf_counter()
            progresso(2, f"Isolando o instrumento com Demucs ({opcoes.modelo_demucs}); pode levar minutos")
            wav = separar(wav, pasta / "demucs", opcoes.modelo_demucs)
            tempos["separacao"] = time.perf_counter() - t
        else:
            progresso(2, "Separação de fontes desligada")

        t = time.perf_counter()
        progresso(3, "Transcrevendo notas com Basic Pitch")
        notas = transcrever(wav, pasta / "transcricao.mid",
                            opcoes.limiar_onset, opcoes.limiar_frame)
        tempos["transcricao"] = time.perf_counter() - t

    t = time.perf_counter()
    progresso(4, f"Identificando acordes ({len(notas)} notas)")
    acordes = etapa_cifras.gerar_cifras(notas, opcoes.janela, opcoes.metodo_cifra)
    tab_texto = ""
    if opcoes.gerar_tab:
        progresso(4, "Calculando tablatura (programação dinâmica)")
        tab_texto = etapa_tab.tablatura_para_texto(etapa_tab.gerar_tablatura(notas))
    tempos["cifras_tab"] = time.perf_counter() - t

    (pasta / "cifras.txt").write_text(etapa_cifras.cifras_para_texto(acordes), encoding="utf-8")
    if tab_texto:
        (pasta / "tablatura.txt").write_text(tab_texto, encoding="utf-8")
    (pasta / "resultado.json").write_text(json.dumps({
        "entrada": str(entrada),
        "opcoes": opcoes.__dict__,
        "tempos_segundos": {k: round(v, 2) for k, v in tempos.items()},
        "acordes": [a.to_dict() for a in acordes],
        "notas": [n.to_dict() for n in notas],
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    return Resultado(pasta, audio_tocavel, notas, acordes, tab_texto, tempos)
