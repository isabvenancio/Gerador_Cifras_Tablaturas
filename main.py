"""Atalho: python main.py abre a interface. Também é o ponto de entrada do .exe."""
import os
import sys

# No .exe sem console (PyInstaller --windowed) stdout/stderr são None e
# bibliotecas que escrevem progresso no terminal quebrariam.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

if __name__ == "__main__":
    # Sem argumentos abre a janela; com argumentos funciona como
    # "python -m cifras musica.mp3" (resultados vão para a pasta indicada).
    from cifras.__main__ import main
    main()
