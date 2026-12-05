"""Passo 4b: notas MIDI -> tablatura (corda, casa) com programação dinâmica.

Problema: a mesma nota pode ser tocada em várias posições do braço (um Lá 3
pode ser a 5ª casa da 6ª corda, a corda Lá solta, ...). Queremos a sequência
de posições mais fácil de tocar.

Modelagem (algoritmo de Viterbi / caminho mínimo em grafo em camadas):
- Cada "evento" é um grupo de notas que começam juntas (um acorde ou uma nota).
- Para cada evento geramos os dedilhados possíveis: uma corda diferente para
  cada nota, com abertura de mão de no máximo ABERTURA_MAX casas.
- Custo de um dedilhado (estático): abertura da mão + preferência leve por
  casas baixas.
- Custo de transição entre dedilhados consecutivos: distância entre as
  posições da mão (média das casas presas). Cordas soltas não movem a mão.
- A programação dinâmica escolhe, para toda a música, a sequência de
  dedilhados com menor custo total.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import product

from ..notas import Nota

# Afinação padrão, da 6ª corda (Mi grave) para a 1ª (Mi agudo), em MIDI.
AFINACAO_PADRAO = (40, 45, 50, 55, 59, 64)
NOMES_CORDAS = ("E", "A", "D", "G", "B", "e")
CASA_MAX = 19
ABERTURA_MAX = 4          # casas entre o dedo mais baixo e o mais alto
TOLERANCIA_ONSET = 0.06   # nota a <= 60 ms da anterior entra no mesmo evento (acorde em batida)
DURACAO_MAX_EVENTO = 0.15  # uma batida não dura mais que isso
MAX_CANDIDATOS = 300

PESO_ABERTURA = 1.0
PESO_ALTURA = 0.05
PESO_MOVIMENTO = 1.0

Posicao = tuple[int, int]  # (corda 0..5 a partir da 6ª, casa)


@dataclass
class Evento:
    tempo: float
    notas: list[int]  # alturas MIDI, sem repetição, ordem crescente


@dataclass
class EventoTab:
    tempo: float
    posicoes: list[Posicao]


def agrupar_eventos(notas: list[Nota], tolerancia: float = TOLERANCIA_ONSET) -> list[Evento]:
    eventos: list[Evento] = []
    ultimo_onset = -1.0
    for n in sorted(notas, key=lambda n: n.inicio):
        # encadeia: numa batida as cordas soam uma após a outra (10-30 ms)
        if (eventos and n.inicio - ultimo_onset <= tolerancia
                and n.inicio - eventos[-1].tempo <= DURACAO_MAX_EVENTO):
            if n.midi not in eventos[-1].notas:
                eventos[-1].notas.append(n.midi)
        else:
            eventos.append(Evento(n.inicio, [n.midi]))
        ultimo_onset = n.inicio
    for e in eventos:
        e.notas.sort()
    return eventos


def posicoes_da_nota(midi: int, afinacao=AFINACAO_PADRAO, casa_max: int = CASA_MAX) -> list[Posicao]:
    return [(c, midi - solta) for c, solta in enumerate(afinacao) if 0 <= midi - solta <= casa_max]


def _abertura(dedilhado: tuple[Posicao, ...]) -> int:
    presas = [casa for _, casa in dedilhado if casa > 0]
    return max(presas) - min(presas) if presas else 0


def dedilhados_possiveis(notas: list[int], afinacao=AFINACAO_PADRAO) -> list[tuple[Posicao, ...]]:
    """Todas as formas de tocar as notas juntas (uma corda por nota)."""
    opcoes = [posicoes_da_nota(m, afinacao) for m in notas]
    if any(not o for o in opcoes):
        return []
    resultado = []
    for combinacao in product(*opcoes):
        cordas = [c for c, _ in combinacao]
        if len(set(cordas)) != len(cordas):
            continue
        if _abertura(combinacao) > ABERTURA_MAX:
            continue
        resultado.append(combinacao)
        if len(resultado) >= MAX_CANDIDATOS:
            break
    return resultado


def _posicao_mao(dedilhado) -> float | None:
    presas = [casa for _, casa in dedilhado if casa > 0]
    return sum(presas) / len(presas) if presas else None


def custo_estatico(dedilhado) -> float:
    presas = [casa for _, casa in dedilhado if casa > 0]
    media = sum(presas) / len(presas) if presas else 0
    return PESO_ABERTURA * _abertura(dedilhado) + PESO_ALTURA * media


def custo_transicao(a, b) -> float:
    pa, pb = _posicao_mao(a), _posicao_mao(b)
    if pa is None or pb is None:
        return 0.0  # cordas soltas não exigem mover a mão
    return PESO_MOVIMENTO * abs(pa - pb)


def _candidatos_tocaveis(notas: list[int], afinacao) -> list[tuple[Posicao, ...]]:
    """Se o grupo não couber na mão, descarta as notas extremas até caber."""
    notas = [m for m in notas if posicoes_da_nota(m, afinacao)]
    notas = notas[:6]
    while notas:
        cands = dedilhados_possiveis(notas, afinacao)
        if cands:
            return cands
        # remove a nota mais aguda (normalmente harmônico/erro da transcrição)
        notas = notas[:-1]
    return []


def gerar_tablatura(notas: list[Nota], afinacao=AFINACAO_PADRAO) -> list[EventoTab]:
    eventos = agrupar_eventos(notas)
    camadas: list[tuple[float, list[tuple[Posicao, ...]]]] = []
    for e in eventos:
        cands = _candidatos_tocaveis(e.notas, afinacao)
        if cands:
            camadas.append((e.tempo, cands))
    if not camadas:
        return []

    # Viterbi: custo[i][j] = menor custo para chegar ao dedilhado j do evento i.
    custo = [[custo_estatico(d) for d in camadas[0][1]]]
    volta: list[list[int]] = [[-1] * len(camadas[0][1])]
    for i in range(1, len(camadas)):
        ant, atuais = camadas[i - 1][1], camadas[i][1]
        linha, ptrs = [], []
        for d in atuais:
            melhor_k = min(range(len(ant)), key=lambda k: custo[i - 1][k] + custo_transicao(ant[k], d))
            linha.append(custo[i - 1][melhor_k] + custo_transicao(ant[melhor_k], d) + custo_estatico(d))
            ptrs.append(melhor_k)
        custo.append(linha)
        volta.append(ptrs)

    j = min(range(len(custo[-1])), key=custo[-1].__getitem__)
    caminho = []
    for i in range(len(camadas) - 1, -1, -1):
        caminho.append(EventoTab(camadas[i][0], sorted(camadas[i][1][j])))
        j = volta[i][j]
    return caminho[::-1]


def tablatura_para_texto(eventos: list[EventoTab], eventos_por_linha: int = 16) -> str:
    from ..notas import formatar_tempo

    if not eventos:
        return "(nenhuma nota tocável encontrada)\n"
    blocos = []
    for ini in range(0, len(eventos), eventos_por_linha):
        trecho = eventos[ini:ini + eventos_por_linha]
        linhas = {c: f"{NOMES_CORDAS[c]}|-" for c in range(6)}
        for ev in trecho:
            casas = {c: str(f) for c, f in ev.posicoes}
            largura = max(len(s) for s in casas.values())
            for c in range(6):
                linhas[c] += casas.get(c, "-").ljust(largura, "-") + "--"
        cabecalho = f"[{formatar_tempo(trecho[0].tempo)}]"
        # a 1ª corda (e agudo) fica em cima, como em qualquer tablatura
        blocos.append(cabecalho + "\n" + "\n".join(linhas[c] + "|" for c in range(5, -1, -1)))
    return "\n\n".join(blocos) + "\n"
