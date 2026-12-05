# Gerador de Cifras e Tablatura (TCC)

Aplicativo desktop em Python que recebe um arquivo de áudio (MP3, WAV, FLAC...)
e gera a **cifra sincronizada com o tempo** e uma **tablatura** para violão.

![Tela do aplicativo](docs/tela.png)

## Escopo desta versão (nível 2, intermediário)

Áudio de violão tocando acordes → sequência de cifras (G, D, Em, C) com o
instante de cada troca, além de uma tablatura gerada por programação dinâmica.
A separação com Demucs já está ligada ao pipeline (nível 3), mas é opcional.

## Instalação no Windows (passo a passo)

1. **Python 3.10** (tem que ser o 3.10: é a versão em que o Basic Pitch usa o
   ONNX Runtime, sem precisar do TensorFlow). Abra o PowerShell e rode:
   ```
   winget install Python.Python.3.10
   ```
2. **FFmpeg:**
   ```
   winget install Gyan.FFmpeg
   ```
   Feche e abra o PowerShell de novo para o `ffmpeg` entrar no PATH.
3. Descompacte o projeto e dê dois cliques em **`instalar_windows.bat`**
   (cria a pasta `.venv` e instala tudo; leva alguns minutos).
4. Para abrir o app: dois cliques em **`executar_windows.bat`**.

### Gerar o executável (.exe)

Depois do passo 3, dê dois cliques em **`gerar_exe_windows.bat`**. Ele usa o
PyInstaller com a receita `GeradorCifras.spec` e cria:

- `dist\GeradorCifras\GeradorCifras.exe`: o app, que roda sem Python instalado;
- `dist\GeradorCifras-windows.zip`: a pasta inteira compactada (algumas centenas de MB),
  com o `ffmpeg.exe` junto, pronta para levar a outro PC ou à banca.

O .exe precisa ser gerado num Windows: o PyInstaller não cria .exe a partir de
Linux ou Mac. A separação com Demucs fica desativada no .exe (ela depende do
PyTorch, que deixaria o pacote com vários GB); use pelo código-fonte quando
precisar dela.

Se o Windows SmartScreen avisar "aplicativo não reconhecido", clique em
"Mais informações" e "Executar assim mesmo". Isso acontece com todo .exe sem
assinatura digital.

## Instalação em Linux/macOS

Python 3.10 ou 3.11 e FFmpeg (`sudo apt install ffmpeg` ou `brew install ffmpeg`), depois:

```bash
python3.10 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install demucs   # opcional: só para músicas com banda (instala PyTorch, ~2 GB)
```

## Uso

```bash
python main.py                                  # interface gráfica
python main.py musica.mp3                       # pelo terminal (igual a python -m cifras)
python main.py musica.mp3 --separar --janela 0.5 --metodo music21
python main.py transcricao.mid                  # pula as etapas 1 a 3
```

Na interface: escolha o arquivo, clique em **Gerar cifra** e depois em
**Tocar**. O acorde atual e o próximo aparecem em destaque enquanto a música
toca; dê duplo clique numa linha da tabela para pular até aquele acorde.

Os resultados ficam em `resultados_cifras/<nome da música>/`, ao lado do
arquivo original: `normalizado.wav`, `transcricao.mid`, `cifras.txt`,
`tablatura.txt` e `resultado.json` (todas as notas, acordes e tempos de cada etapa,
útil para a seção de resultados do TCC).

## Arquitetura (o Worker)

| Passo | Arquivo | O que faz |
|---|---|---|
| 1. Normalização | `cifras/etapas/normalizacao.py` | FFmpeg → WAV mono 22.050 Hz, 16 bits |
| 2. Separação (opcional) | `cifras/etapas/separacao.py` | Demucs `htdemucs` → `other.wav` (ou `htdemucs_6s` → `guitar.wav`) |
| 3. Transcrição | `cifras/etapas/transcricao.py` | Basic Pitch → `.mid` com onset, duração e intensidade de cada nota (limitado à faixa do violão, E2 a E6) |
| 4a. Cifras | `cifras/etapas/cifras.py` | Janelas de tempo → vetor chroma (12 classes de altura) → acorde por templates (lógica própria) ou music21 → suavização |
| 4b. Tablatura | `cifras/etapas/tablatura.py` | Notas → (corda, casa) com Viterbi (programação dinâmica) minimizando o deslocamento da mão |

`cifras/pipeline.py` executa os passos em sequência e `cifras/gui.py` é a
interface (PySide6), que roda o pipeline numa thread separada.

### Identificação de acordes (passo 4a)

1. A música é dividida em janelas fixas (padrão 1 s, ajustável).
2. Em cada janela soma-se, para cada uma das 12 classes de altura, o tempo que
   a nota soa × intensidade. A nota mais grave recebe peso 1,5, porque o baixo
   costuma ser a fundamental.
3. **Templates (padrão):** similaridade de cosseno com as tríades
   maior, menor, dim, aum, sus2 e sus4 nas 12 fundamentais, com bônus quando o
   baixo é a fundamental. Depois testa a 7ª (7, 7M, m7): ela entra se tiver pelo
   menos 50% da força da nota mais fraca da tríade.
   **music21:** pega as até 4 classes mais fortes e usa
   `harmony.chordSymbolFigureFromChord`. Ter os dois métodos permite comparar
   lógica própria com biblioteca na avaliação.
4. Suavização: um acorde de uma janela só entre dois iguais é tratado como
   ruído; janelas vizinhas iguais são unidas. Janelas quase sem som viram `N`
   (sem acorde, convenção do MIREX).

### Tablatura (passo 4b)

Notas que começam juntas (até 60 ms entre uma e outra, como numa batida) formam
um evento. Para cada evento listam-se os dedilhados possíveis (uma corda por
nota, abertura de mão de até 4 casas). O custo é
`abertura + 0,05 × casa média` em cada evento e `|posição da mão anterior − posição atual|`
entre eventos (cordas soltas não movem a mão). O algoritmo de Viterbi encontra
a sequência de menor custo total, o que evita saltos da casa 2 para a 12.

## Testes

```bash
pytest -q
```

19 testes cobrem os passos 4a e 4b com notas sintéticas: as 8 formas de acorde
mais comuns, sincronização, silêncio, suavização, music21, posições no braço,
escala na mesma região e acorde de C em x32010.

Para testar o pipeline inteiro sem gravação, `ferramentas/sintetizar_progressao.py`
gera um violão sintético (Karplus-Strong):

```bash
python ferramentas/sintetizar_progressao.py teste.wav G,D,Em,C,Am,F,C,G
python -m cifras teste.wav
```

Resultado obtido: `G D Em C Am F C G`, com cada troca no segundo certo (0, 2, 4, ... 14 s).

## Suposições e limitações conhecidas

- Afinação padrão (E A D G B E), sem capotraste.
- Cifras em notação com sustenidos (C#, não Db).
- A janela fixa não acompanha o andamento; trocas de acorde no meio da janela
  podem sair atrasadas ou adiantadas em até uma janela. Melhoria natural:
  janelas alinhadas aos tempos (beat tracking do Librosa).
- A tablatura ainda sai fragmentada em gravações de acordes, porque o Basic
  Pitch detecta novos ataques de notas que continuam soando. Funciona melhor em
  melodias e dedilhados.
- O Basic Pitch é um modelo pré-treinado; ainda não treinamos um modelo próprio.
  O próximo passo, se o TCC pedir treinamento, é ajustar (fine-tuning) ou
  treinar um classificador de acordes com o GuitarSet usando o `resultado.json`
  e o `.mid` como referência de avaliação.
