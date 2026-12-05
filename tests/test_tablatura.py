from cifras.etapas.tablatura import (
    AFINACAO_PADRAO, gerar_tablatura, posicoes_da_nota, tablatura_para_texto,
)
from cifras.notas import Nota


def casas(ev):
    return {c: f for c, f in ev.posicoes}


def test_posicoes_de_um_la():
    # Lá 3 (MIDI 57): 5ª corda casa 12, 6ª casa 17, 4ª casa 7, 3ª casa 2
    assert set(posicoes_da_nota(57)) == {(0, 17), (1, 12), (2, 7), (3, 2)}


def test_todas_posicoes_soam_a_nota_certa():
    notas = [Nota(i * 0.5, i * 0.5 + 0.4, m, 0.8) for i, m in enumerate(range(40, 80, 3))]
    for ev, n in zip(gerar_tablatura(notas), notas):
        (c, f), = ev.posicoes
        assert AFINACAO_PADRAO[c] + f == n.midi


def test_escala_fica_na_mesma_regiao():
    # Escala de Lá menor pentatônica na região da 5ª casa
    escala = [45, 48, 50, 52, 55, 57, 60, 62, 64, 67, 69]
    notas = [Nota(i * 0.3, i * 0.3 + 0.25, m, 0.8) for i, m in enumerate(escala)]
    tab = gerar_tablatura(notas)
    presas = [f for ev in tab for _, f in ev.posicoes if f > 0]
    assert max(presas) - min(presas) <= 5, tablatura_para_texto(tab)


def test_acorde_usa_cordas_diferentes_e_cabe_na_mao():
    notas = [Nota(0, 1, m, 0.8) for m in (48, 52, 55, 60, 64)]  # C
    (ev,) = gerar_tablatura(notas)
    cordas = [c for c, _ in ev.posicoes]
    assert len(cordas) == len(set(cordas)) == 5
    assert casas(ev) == {1: 3, 2: 2, 3: 0, 4: 1, 5: 0}  # x32010


def test_texto_tem_seis_cordas():
    texto = tablatura_para_texto(gerar_tablatura([Nota(0, 1, 64, 0.8)]))
    linhas = texto.strip().splitlines()
    assert linhas[1].startswith("e|") and linhas[-1].startswith("E|")


def test_batida_de_acorde_vira_um_evento():
    # cordas soando 20 ms uma após a outra, como numa batida para baixo
    notas = [Nota(0.02 * k, 1, m, 0.8) for k, m in enumerate((43, 47, 50, 55, 59, 67))]
    assert len(gerar_tablatura(notas)) == 1
