"""Interface desktop (PySide6 / Qt).

Por que PySide6 e não Tkinter: o Qt já traz reprodução de áudio
(QtMultimedia), necessária para mostrar a cifra sincronizada com a música,
tabelas, abas e threads integradas; e o PySide6 é a biblioteca oficial
do projeto Qt, com licença LGPL (pode ser usada em trabalho acadêmico).
"""
from __future__ import annotations

import sys
import traceback
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QThread, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QFont, QFontDatabase
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout,
    QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow,
    QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QSlider, QTableWidget,
    QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from .etapas.cifras import SEM_ACORDE, acorde_no_tempo
from .etapas.separacao import demucs_disponivel
from .notas import formatar_tempo
from .pipeline import Opcoes, Resultado, executar

FILTRO_AUDIO = "Áudio ou MIDI (*.mp3 *.wav *.flac *.ogg *.m4a *.aac *.mid *.midi);;Todos (*)"


class Trabalhador(QObject):
    """Roda o pipeline fora da thread da interface para a janela não travar."""
    progresso = Signal(int, str)
    concluido = Signal(object)
    erro = Signal(str)

    def __init__(self, arquivo: Path, saida: Path, opcoes: Opcoes):
        super().__init__()
        self.arquivo, self.saida, self.opcoes = arquivo, saida, opcoes

    @Slot()
    def rodar(self):
        try:
            r = executar(self.arquivo, self.saida, self.opcoes, self.progresso.emit)
            self.concluido.emit(r)
        except Exception as e:  # noqa: BLE001 - mostra qualquer falha ao usuário
            self.erro.emit(f"{e}\n\n{traceback.format_exc()}")


class JanelaPrincipal(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Gerador de Cifras e Tablatura")
        self.resize(1000, 720)
        self.resultado: Resultado | None = None
        self.thread: QThread | None = None
        self.player = None  # criado sob demanda (QtMultimedia)

        central = QWidget()
        self.setCentralWidget(central)
        raiz = QVBoxLayout(central)

        # --- arquivo de entrada
        linha = QHBoxLayout()
        self.campo_arquivo = QLineEdit()
        self.campo_arquivo.setPlaceholderText("Escolha um arquivo de áudio (MP3, WAV...) ou MIDI")
        bt_escolher = QPushButton("Escolher…")
        bt_escolher.clicked.connect(self.escolher_arquivo)
        linha.addWidget(self.campo_arquivo, 1)
        linha.addWidget(bt_escolher)
        raiz.addLayout(linha)

        # --- opções
        grupo = QGroupBox("Opções")
        form = QFormLayout(grupo)
        self.chk_separar = QCheckBox("Isolar violão/guitarra com Demucs (use em músicas com banda)")
        self.chk_separar.setEnabled(demucs_disponivel())
        if not demucs_disponivel():
            if getattr(sys, "frozen", False):
                aviso = " — indisponível no .exe (rode pelo código-fonte)"
            else:
                aviso = " — Demucs não instalado"
                self.chk_separar.setToolTip("Instale com: pip install demucs")
            self.chk_separar.setText(self.chk_separar.text() + aviso)
        self.cmb_modelo = QComboBox()
        self.cmb_modelo.addItem("htdemucs (faixa other.wav)", "htdemucs")
        self.cmb_modelo.addItem("htdemucs_6s (faixa guitar.wav, experimental)", "htdemucs_6s")
        self.spn_janela = QDoubleSpinBox()
        self.spn_janela.setRange(0.25, 4.0)
        self.spn_janela.setSingleStep(0.25)
        self.spn_janela.setValue(1.0)
        self.spn_janela.setSuffix(" s")
        self.cmb_metodo = QComboBox()
        self.cmb_metodo.addItem("Templates de acordes (lógica própria)", "templates")
        self.cmb_metodo.addItem("music21", "music21")
        self.chk_tab = QCheckBox("Gerar tablatura")
        self.chk_tab.setChecked(True)
        self.cmb_modelo.setEnabled(False)
        self.chk_separar.toggled.connect(self.cmb_modelo.setEnabled)
        form.addRow(self.chk_separar)
        form.addRow("Modelo Demucs:", self.cmb_modelo)
        form.addRow("Janela de tempo da cifra:", self.spn_janela)
        form.addRow("Identificação de acordes:", self.cmb_metodo)
        form.addRow(self.chk_tab)
        raiz.addWidget(grupo)

        # --- processar
        linha = QHBoxLayout()
        self.bt_processar = QPushButton("Gerar cifra")
        self.bt_processar.clicked.connect(self.processar)
        self.barra = QProgressBar()
        self.barra.setRange(0, 4)
        self.lbl_status = QLabel("Pronto.")
        linha.addWidget(self.bt_processar)
        linha.addWidget(self.barra, 1)
        raiz.addLayout(linha)
        raiz.addWidget(self.lbl_status)

        # --- reprodução sincronizada
        linha = QHBoxLayout()
        self.bt_play = QPushButton("▶ Tocar")
        self.bt_play.setEnabled(False)
        self.bt_play.clicked.connect(self.alternar_play)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setEnabled(False)
        self.slider.sliderMoved.connect(lambda ms: self.player and self.player.setPosition(ms))
        self.lbl_tempo = QLabel("00:00.00")
        linha.addWidget(self.bt_play)
        linha.addWidget(self.slider, 1)
        linha.addWidget(self.lbl_tempo)
        raiz.addLayout(linha)
        self.lbl_acorde = QLabel("—")
        fonte = QFont()
        fonte.setPointSize(28)
        fonte.setBold(True)
        self.lbl_acorde.setFont(fonte)
        self.lbl_acorde.setAlignment(Qt.AlignCenter)
        raiz.addWidget(self.lbl_acorde)

        # --- resultados
        self.abas = QTabWidget()
        self.tab_cifras = self._tabela(["Início", "Fim", "Acorde", "Confiança", "Notas na janela"])
        self.tab_cifras.cellDoubleClicked.connect(self.pular_para_acorde)
        mono = QFontDatabase.systemFont(QFontDatabase.FixedFont)
        self.txt_tab = QPlainTextEdit(readOnly=True)
        self.txt_tab.setFont(mono)
        self.txt_tab.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.tab_notas = self._tabela(["Início", "Fim", "Nota", "MIDI", "Intensidade"])
        self.txt_log = QPlainTextEdit(readOnly=True)
        self.abas.addTab(self.tab_cifras, "Cifras")
        self.abas.addTab(self.txt_tab, "Tablatura")
        self.abas.addTab(self.tab_notas, "Notas (MIDI)")
        self.abas.addTab(self.txt_log, "Log")
        raiz.addWidget(self.abas, 1)

        self.bt_pasta = QPushButton("Abrir pasta de resultados")
        self.bt_pasta.setEnabled(False)
        self.bt_pasta.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.resultado.pasta))))
        raiz.addWidget(self.bt_pasta, alignment=Qt.AlignRight)

    # ---------------------------------------------------------------- helpers
    @staticmethod
    def _tabela(colunas: list[str]) -> QTableWidget:
        t = QTableWidget(0, len(colunas))
        t.setHorizontalHeaderLabels(colunas)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        t.horizontalHeader().setStretchLastSection(True)
        t.setEditTriggers(QTableWidget.NoEditTriggers)
        t.setSelectionBehavior(QTableWidget.SelectRows)
        return t

    def log(self, msg: str):
        self.txt_log.appendPlainText(msg)

    # ---------------------------------------------------------------- ações
    def escolher_arquivo(self):
        caminho, _ = QFileDialog.getOpenFileName(self, "Escolher arquivo", "", FILTRO_AUDIO)
        if caminho:
            self.campo_arquivo.setText(caminho)

    def processar(self):
        arquivo = Path(self.campo_arquivo.text().strip())
        if not arquivo.is_file():
            QMessageBox.warning(self, "Arquivo", "Escolha um arquivo que exista.")
            return
        opcoes = Opcoes(
            separar=self.chk_separar.isChecked(),
            modelo_demucs=self.cmb_modelo.currentData(),
            janela=self.spn_janela.value(),
            metodo_cifra=self.cmb_metodo.currentData(),
            gerar_tab=self.chk_tab.isChecked(),
        )
        saida = arquivo.parent / "resultados_cifras"
        self.bt_processar.setEnabled(False)
        self.barra.setValue(0)
        self.log(f"Processando {arquivo.name}…")

        self.thread = QThread()
        self.trab = Trabalhador(arquivo, saida, opcoes)
        self.trab.moveToThread(self.thread)
        self.thread.started.connect(self.trab.rodar)
        self.trab.progresso.connect(self.ao_progresso)
        self.trab.concluido.connect(self.ao_concluir)
        self.trab.erro.connect(self.ao_erro)
        self.trab.concluido.connect(self.thread.quit)
        self.trab.erro.connect(self.thread.quit)
        self.thread.start()

    @Slot(int, str)
    def ao_progresso(self, passo: int, msg: str):
        self.barra.setValue(passo - 1)
        self.lbl_status.setText(f"Passo {passo}/4: {msg}")
        self.log(f"[{passo}/4] {msg}")

    @Slot(str)
    def ao_erro(self, msg: str):
        self.bt_processar.setEnabled(True)
        self.lbl_status.setText("Erro. Veja a aba Log.")
        self.log(msg)
        QMessageBox.critical(self, "Erro", msg.split("\n\n")[0])

    @Slot(object)
    def ao_concluir(self, r: Resultado):
        self.resultado = r
        self.bt_processar.setEnabled(True)
        self.barra.setValue(4)
        n_acordes = sum(a.nome != SEM_ACORDE for a in r.acordes)
        self.lbl_status.setText(f"Concluído: {len(r.notas)} notas, {n_acordes} trechos de acorde.")
        self.log("Tempos (s): " + ", ".join(f"{k}={v:.1f}" for k, v in r.tempos.items()))
        self.log(f"Arquivos em {r.pasta}")

        self.tab_cifras.setRowCount(len(r.acordes))
        for i, a in enumerate(r.acordes):
            for j, v in enumerate([formatar_tempo(a.inicio), formatar_tempo(a.fim),
                                   a.nome, f"{a.confianca:.0%}", " ".join(a.classes)]):
                self.tab_cifras.setItem(i, j, QTableWidgetItem(v))
        self.tab_notas.setRowCount(len(r.notas))
        for i, n in enumerate(r.notas):
            for j, v in enumerate([formatar_tempo(n.inicio), formatar_tempo(n.fim),
                                   n.nome, str(n.midi), f"{n.intensidade:.2f}"]):
                self.tab_notas.setItem(i, j, QTableWidgetItem(v))
        self.txt_tab.setPlainText(r.tablatura or "(tablatura desligada)")
        self.bt_pasta.setEnabled(True)
        self._preparar_player(r.audio_tocavel)

    # ---------------------------------------------------------------- player
    def _preparar_player(self, audio: Path | None):
        if audio is None:
            self.bt_play.setEnabled(False)
            return
        try:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        except ImportError:
            self.log("QtMultimedia indisponível: reprodução desativada.")
            return
        if self.player is None:
            self.player = QMediaPlayer(self)
            self.saida_audio = QAudioOutput(self)
            self.player.setAudioOutput(self.saida_audio)
            self.player.positionChanged.connect(self.ao_tocar)
            self.player.durationChanged.connect(lambda d: self.slider.setRange(0, d))
        self.player.stop()
        self.player.setSource(QUrl.fromLocalFile(str(audio)))
        self.bt_play.setEnabled(True)
        self.slider.setEnabled(True)

    def alternar_play(self):
        from PySide6.QtMultimedia import QMediaPlayer
        if self.player.playbackState() == QMediaPlayer.PlayingState:
            self.player.pause()
            self.bt_play.setText("▶ Tocar")
        else:
            self.player.play()
            self.bt_play.setText("⏸ Pausar")

    def ao_tocar(self, ms: int):
        t = ms / 1000
        self.slider.setValue(ms)
        self.lbl_tempo.setText(formatar_tempo(t))
        if not self.resultado:
            return
        i = acorde_no_tempo(self.resultado.acordes, t)
        if i is None:
            return
        atual = self.resultado.acordes[i].nome
        prox = next((a.nome for a in self.resultado.acordes[i + 1:] if a.nome != SEM_ACORDE), "")
        self.lbl_acorde.setText(f"{atual}    <small>→ {prox}</small>" if prox else atual)
        if self.tab_cifras.currentRow() != i:
            self.tab_cifras.selectRow(i)

    def pular_para_acorde(self, linha: int, _col: int):
        if self.player and self.resultado:
            self.player.setPosition(int(self.resultado.acordes[linha].inicio * 1000))


def main():
    app = QApplication(sys.argv)
    janela = JanelaPrincipal()
    janela.show()
    sys.exit(app.exec())
