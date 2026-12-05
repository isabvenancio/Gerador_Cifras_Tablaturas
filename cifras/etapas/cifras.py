"""Passo 4a: notas MIDI -> sequência de cifras sincronizada com o tempo.

Algoritmo (lógica própria, documentável na metodologia):
1. Divide a música em janelas de tempo fixas (padrão: 1 s).
2. Para cada janela, monta um vetor de 12 posições (chroma) somando, para cada
   classe de altura (C, C#, ..., B), o tempo que a nota soa dentro da janela
   multiplicado pela intensidade. A nota mais grave recebe um peso extra,
   porque o baixo costuma ser a fundamental do acorde.
3. Identifica o acorde de duas formas (escolha na interface):
   - 'templates': compara o chroma com modelos de tríades (maior, menor, dim,
     aum, sus2, sus4) pela similaridade de cosseno e, em seguida, acrescenta a
     sétima (7, 7M, m7) quando ela soa com força suficiente;
   - 'music21': seleciona as classes mais fortes e pede o nome do acorde ao
     music21 (harmony.chordSymbolFigureFromChord).
4. Suaviza a sequência: um acorde isolado de uma janela entre dois acordes
   iguais é tratado como ruído, e janelas vizinhas iguais são unidas.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict, field

from ..notas import NOMES_NOTAS, Nota

SEM_ACORDE = "N"  # convenção do MIREX para "sem acorde" (silêncio/ruído)

# Tríades: intervalos em semitons a partir da fundamental; sufixo da cifra.
QUALIDADES: dict[str, tuple[int, ...]] = {
    "": (0, 4, 7),
    "m": (0, 3, 7),
    "dim": (0, 3, 6),
    "aug": (0, 4, 8),
    "sus4": (0, 5, 7),
    "sus2": (0, 2, 7),
}
# Penalidade para acordes raros: na dúvida, prefere a tríade maior/menor.
PENALIDADE = {"": 0.0, "m": 0.0, "dim": 0.06, "aug": 0.08, "sus4": 0.06, "sus2": 0.06}
# Sétimas testadas depois da tríade (intervalo -> sufixo), só para maior/menor.
SETIMAS = {"": {10: "7", 11: "7M"}, "m": {10: "m7", 11: "m(7M)"}}
LIMIAR_SETIMA = 0.5      # a 7ª precisa ter >= 50% da nota mais fraca da tríade
BONUS_BAIXO = 0.08       # bônus quando a nota mais grave é a fundamental
PESO_BAIXO = 1.5         # peso extra da nota mais grave no chroma
ENERGIA_MINIMA = 0.05    # abaixo disso (nota*segundo) a janela é "sem acorde"


@dataclass
class Acorde:
    inicio: float
    fim: float
    nome: str
    confianca: float
    classes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def chroma_da_janela(notas: list[Nota], inicio: float, fim: float) -> tuple[list[float], int | None]:
    """Devolve (chroma, classe do baixo) para o intervalo [inicio, fim)."""
    chroma = [0.0] * 12
    ativas = [n for n in notas if n.inicio < fim and n.fim > inicio]
    if not ativas:
        return chroma, None
    grave = min(n.midi for n in ativas)
    for n in ativas:
        sobreposicao = min(n.fim, fim) - max(n.inicio, inicio)
        peso = sobreposicao * max(n.intensidade, 0.1)
        if n.midi == grave:
            peso *= PESO_BAIXO
        chroma[n.classe] += peso
    return chroma, grave % 12


def identificar_por_templates(chroma: list[float], baixo: int | None) -> tuple[str, float]:
    norma = math.sqrt(sum(c * c for c in chroma))
    if norma == 0:
        return SEM_ACORDE, 0.0
    melhor, melhor_nota = (0, ""), -1.0
    for raiz in range(12):
        for sufixo, intervalos in QUALIDADES.items():
            classes = {(raiz + i) % 12 for i in intervalos}
            # cosseno entre chroma e template binário
            produto = sum(chroma[c] for c in classes)
            cos = produto / (norma * math.sqrt(len(classes)))
            nota = cos - PENALIDADE[sufixo] + (BONUS_BAIXO if baixo == raiz else 0.0)
            if nota > melhor_nota:
                melhor, melhor_nota = (raiz, sufixo), nota
    raiz, sufixo = melhor
    return NOMES_NOTAS[raiz] + _setima(chroma, raiz, sufixo), max(0.0, min(1.0, melhor_nota))


def _setima(chroma: list[float], raiz: int, sufixo: str) -> str:
    """Segundo passo: a tríade vencedora vira tétrade se a 7ª soa com força."""
    triade = [chroma[(raiz + i) % 12] for i in QUALIDADES[sufixo]]
    melhor, forca = sufixo, LIMIAR_SETIMA * min(triade)
    for intervalo, nome in SETIMAS.get(sufixo, {}).items():
        valor = chroma[(raiz + intervalo) % 12]
        if valor >= forca and valor >= 0.15 * max(chroma):
            melhor, forca = nome, valor
    return melhor


def identificar_por_music21(chroma: list[float], baixo: int | None) -> tuple[str, float]:
    from music21 import chord, harmony

    maximo = max(chroma)
    if maximo == 0:
        return SEM_ACORDE, 0.0
    fortes = sorted(range(12), key=lambda c: -chroma[c])
    fortes = [c for c in fortes[:4] if chroma[c] >= 0.2 * maximo]
    if len(fortes) < 2:
        return SEM_ACORDE, 0.0
    # Monta as alturas com o baixo na oitava mais grave para o music21
    # reconhecer inversões corretamente.
    alturas = []
    for c in fortes:
        oitava = 3 if c == baixo else 4
        alturas.append(NOMES_NOTAS[c] + str(oitava))
    figura = harmony.chordSymbolFigureFromChord(chord.Chord(alturas))
    if not figura or "Cannot Be Identified" in figura:
        return SEM_ACORDE, 0.0
    figura = _normalizar_figura_music21(figura)
    confianca = sum(chroma[c] for c in fortes) / sum(chroma)
    return figura, confianca


def _normalizar_figura_music21(figura: str) -> str:
    """music21 usa '-' para bemol e alguns nomes longos; traduz para cifra usual."""
    figura = figura.replace("-", "b")
    trocas = {"maj7": "7M", "dim7": "°7", "/o7": "m7(b5)", "o7": "°7", "power": "5"}
    for a, b in trocas.items():
        figura = figura.replace(a, b)
    return figura


def gerar_cifras(
    notas: list[Nota],
    janela: float = 1.0,
    metodo: str = "templates",
) -> list[Acorde]:
    if not notas:
        return []
    identificar = identificar_por_music21 if metodo == "music21" else identificar_por_templates
    duracao_total = max(n.fim for n in notas)
    n_janelas = max(1, math.ceil(duracao_total / janela))

    brutos: list[Acorde] = []
    for k in range(n_janelas):
        ini, fim = k * janela, min((k + 1) * janela, duracao_total)
        chroma, baixo = chroma_da_janela(notas, ini, fim)
        if sum(chroma) < ENERGIA_MINIMA * (fim - ini):
            nome, conf = SEM_ACORDE, 0.0
        else:
            nome, conf = identificar(chroma, baixo)
        classes = [NOMES_NOTAS[c] for c in range(12) if chroma[c] > 0.25 * max(chroma or [0]) > 0]
        brutos.append(Acorde(ini, fim, nome, round(conf, 3), classes))

    return unir_iguais(suavizar(brutos))


def suavizar(acordes: list[Acorde]) -> list[Acorde]:
    """Remove 'piscadas': A B A (B com uma janela só) vira A A A."""
    saida = [Acorde(**a.to_dict()) for a in acordes]
    for i in range(1, len(saida) - 1):
        ant, atual, prox = saida[i - 1], saida[i], saida[i + 1]
        if ant.nome == prox.nome != atual.nome and atual.confianca < max(ant.confianca, prox.confianca):
            atual.nome = ant.nome
    return saida


def unir_iguais(acordes: list[Acorde]) -> list[Acorde]:
    unidos: list[Acorde] = []
    for a in acordes:
        if unidos and unidos[-1].nome == a.nome:
            u = unidos[-1]
            dur_u, dur_a = u.fim - u.inicio, a.fim - a.inicio
            u.confianca = round((u.confianca * dur_u + a.confianca * dur_a) / max(dur_u + dur_a, 1e-9), 3)
            u.fim = a.fim
            u.classes = sorted(set(u.classes) | set(a.classes), key=NOMES_NOTAS.index)
        else:
            unidos.append(Acorde(**a.to_dict()))
    return unidos


def acorde_no_tempo(acordes: list[Acorde], t: float) -> int | None:
    """Índice do acorde que soa no instante t (para o destaque durante a reprodução)."""
    for i, a in enumerate(acordes):
        if a.inicio <= t < a.fim:
            return i
    return None


def cifras_para_texto(acordes: list[Acorde]) -> str:
    from ..notas import formatar_tempo

    linhas = ["# Cifra sincronizada (início  acorde)", ""]
    for a in acordes:
        if a.nome != SEM_ACORDE:
            linhas.append(f"[{formatar_tempo(a.inicio)}]  {a.nome}")
    linhas += ["", "Sequência: " + "  ".join(a.nome for a in acordes if a.nome != SEM_ACORDE)]
    return "\n".join(linhas) + "\n"
