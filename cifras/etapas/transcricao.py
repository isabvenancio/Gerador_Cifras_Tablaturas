"""Passo 3: transcrição áudio -> MIDI com o Basic Pitch (Spotify)."""
from __future__ import annotations

from pathlib import Path

from ..notas import Nota

# Faixa útil do violão em afinação padrão: E2 (40) até ~C6 (84).
MIDI_MIN_VIOLAO = 40
MIDI_MAX_VIOLAO = 88


def transcrever(
    wav: Path,
    arquivo_midi: Path,
    limiar_onset: float = 0.5,
    limiar_frame: float = 0.3,
    duracao_minima_ms: float = 80.0,
) -> list[Nota]:
    """Roda o Basic Pitch, salva o .mid e devolve a lista de notas."""
    # Import tardio: o TensorFlow/ONNX demora para carregar.
    from basic_pitch import ICASSP_2022_MODEL_PATH
    from basic_pitch.inference import predict

    _, midi, eventos = predict(
        str(wav),
        ICASSP_2022_MODEL_PATH,
        onset_threshold=limiar_onset,
        frame_threshold=limiar_frame,
        minimum_note_length=duracao_minima_ms,
        minimum_frequency=_midi_para_hz(MIDI_MIN_VIOLAO),
        maximum_frequency=_midi_para_hz(MIDI_MAX_VIOLAO),
        multiple_pitch_bends=False,
    )
    arquivo_midi.parent.mkdir(parents=True, exist_ok=True)
    midi.write(str(arquivo_midi))

    # eventos: (inicio, fim, pitch_midi, amplitude, pitch_bends)
    notas = [
        Nota(float(i), float(f), int(p), float(a))
        for i, f, p, a, *_ in eventos
    ]
    return sorted(notas, key=lambda n: (n.inicio, n.midi))


def ler_midi(arquivo_midi: Path) -> list[Nota]:
    """Lê um .mid existente (útil para testar as etapas 4 sem rodar a IA)."""
    import pretty_midi

    pm = pretty_midi.PrettyMIDI(str(arquivo_midi))
    notas = [
        Nota(n.start, n.end, n.pitch, n.velocity / 127)
        for inst in pm.instruments if not inst.is_drum
        for n in inst.notes
    ]
    return sorted(notas, key=lambda n: (n.inicio, n.midi))


def _midi_para_hz(m: int) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)
