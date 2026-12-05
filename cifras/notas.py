"""Estrutura de dados comum a todas as etapas: uma nota transcrita."""
from __future__ import annotations

from dataclasses import dataclass, asdict

NOMES_NOTAS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


@dataclass(frozen=True)
class Nota:
    inicio: float       # segundos (onset)
    fim: float          # segundos (offset)
    midi: int           # altura MIDI (60 = Dó central)
    intensidade: float  # 0..1 (amplitude estimada pelo Basic Pitch)

    @property
    def duracao(self) -> float:
        return self.fim - self.inicio

    @property
    def classe(self) -> int:
        """Classe de altura (0 = C, 1 = C#, ..., 11 = B)."""
        return self.midi % 12

    @property
    def nome(self) -> str:
        return f"{NOMES_NOTAS[self.classe]}{self.midi // 12 - 1}"

    def to_dict(self) -> dict:
        return asdict(self)


def formatar_tempo(segundos: float) -> str:
    m, s = divmod(max(0.0, segundos), 60)
    return f"{int(m):02d}:{s:05.2f}"
