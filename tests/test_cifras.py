import pytest

from cifras.etapas.cifras import SEM_ACORDE, gerar_cifras, identificar_por_templates, chroma_da_janela
from cifras.notas import Nota

# Formas de violão (alturas MIDI, da corda mais grave para a mais aguda)
FORMAS = {
    "C": [48, 52, 55, 60, 64],        # x32010
    "G": [43, 47, 50, 55, 59, 67],    # 320003
    "Am": [45, 52, 57, 60, 64],       # x02210
    "Em": [40, 47, 52, 55, 59, 64],   # 022000
    "D": [50, 57, 62, 66],            # xx0232
    "F": [41, 48, 53, 57, 60, 65],    # 133211
    "E7": [40, 47, 50, 56, 59, 64],   # 020100
    "Dm": [50, 57, 62, 65],           # xx0231
}


def tocar(sequencia, dur=2.0):
    notas, t = [], 0.0
    for nome in sequencia:
        notas += [Nota(t + 0.01 * k, t + dur, m, 0.8) for k, m in enumerate(FORMAS[nome])]
        t += dur
    return notas


@pytest.mark.parametrize("nome", list(FORMAS))
def test_identifica_formas_de_violao(nome):
    chroma, baixo = chroma_da_janela(tocar([nome]), 0, 2)
    assert identificar_por_templates(chroma, baixo)[0] == nome


def test_sequencia_sincronizada():
    acordes = gerar_cifras(tocar(["G", "D", "Em", "C"]), janela=1.0)
    assert [a.nome for a in acordes] == ["G", "D", "Em", "C"]
    assert [round(a.inicio) for a in acordes] == [0, 2, 4, 6]


def test_silencio_vira_sem_acorde():
    notas = tocar(["C"]) + [Nota(6, 8, m, 0.8) for m in FORMAS["G"]]
    nomes = [a.nome for a in gerar_cifras(notas, janela=1.0)]
    assert nomes == ["C", SEM_ACORDE, "G"]


def test_suavizacao_remove_ruido_curto():
    notas = tocar(["Am", "Am", "Am"])
    # nota errada forte no meio (ex: erro da transcrição)
    notas += [Nota(2.0, 2.9, 62, 1.0), Nota(2.0, 2.9, 66, 1.0), Nota(2.0, 2.9, 69, 1.0)]
    nomes = [a.nome for a in gerar_cifras(notas, janela=1.0)]
    assert nomes == ["Am"]


def test_music21():
    pytest.importorskip("music21")
    acordes = gerar_cifras(tocar(["G", "Am", "C"]), janela=1.0, metodo="music21")
    assert [a.nome for a in acordes] == ["G", "Am", "C"]


def test_triade_simples_nao_ganha_setima():
    for nome in ("C", "G", "Am", "Em", "D"):
        chroma, baixo = chroma_da_janela(tocar([nome]), 0, 2)
        assert identificar_por_templates(chroma, baixo)[0] == nome
