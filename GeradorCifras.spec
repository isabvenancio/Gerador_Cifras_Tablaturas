# -*- mode: python ; coding: utf-8 -*-
# Receita do PyInstaller. Uso: pyinstaller --noconfirm --clean GeradorCifras.spec
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = []
datas += collect_data_files("basic_pitch")  # pesos do modelo (.onnx / saved_model)
datas += collect_data_files("librosa")      # stubs .pyi usados pelo lazy_loader
datas += collect_data_files("music21", excludes=["corpus/**"])  # sem o corpus (~200 MB)
datas += [("docs/tela.png", "docs")]

hidden = []
hidden += collect_submodules("basic_pitch")
hidden += collect_submodules("music21.harmony")
hidden += ["onnxruntime", "pretty_midi", "sklearn.utils._typedefs"]

a = Analysis(
    ["main.py"],
    pathex=[],
    datas=datas,
    hiddenimports=hidden,
    excludes=["torch", "demucs", "tkinter", "matplotlib", "IPython", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="GeradorCifras",
    console=False,          # app de janela, sem console preto
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="GeradorCifras", upx=False)
