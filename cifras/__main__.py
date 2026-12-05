"""Uso:
    python -m cifras                 -> abre a interface
    python -m cifras musica.mp3      -> processa pelo terminal
"""
import argparse
from pathlib import Path


def main() -> None:
    p = argparse.ArgumentParser(description="Gerador de cifras e tablatura")
    p.add_argument("arquivo", nargs="?", help="áudio (mp3, wav, ...) ou .mid")
    p.add_argument("-o", "--saida", default="saida", help="pasta de resultados")
    p.add_argument("--separar", action="store_true", help="isolar instrumento com Demucs")
    p.add_argument("--modelo-demucs", default="htdemucs", choices=["htdemucs", "htdemucs_6s"])
    p.add_argument("--janela", type=float, default=1.0, help="segundos por janela de cifra")
    p.add_argument("--metodo", default="templates", choices=["templates", "music21"])
    p.add_argument("--sem-tab", action="store_true")
    a = p.parse_args()

    if not a.arquivo:
        from .gui import main as gui
        gui()
        return

    from .pipeline import Opcoes, executar
    op = Opcoes(separar=a.separar, modelo_demucs=a.modelo_demucs, janela=a.janela,
                metodo_cifra=a.metodo, gerar_tab=not a.sem_tab)
    r = executar(Path(a.arquivo), Path(a.saida), op, lambda passo, msg: print(f"[{passo}/4] {msg}"))
    print((r.pasta / "cifras.txt").read_text(encoding="utf-8"))
    if r.tablatura:
        print(r.tablatura)
    print(f"Arquivos salvos em: {r.pasta}")


if __name__ == "__main__":
    main()
