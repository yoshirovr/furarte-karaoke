"""Ponto de entrada (também usado pelo PyInstaller): python rodar.py

python rodar.py --teste-ia <video> <saida.m4a>   confere a remoção de voz sem abrir a janela (código 0 = deu certo)
"""
import sys


def _teste_ia(video: str, saida: str) -> int:
    from pathlib import Path

    from furarte_karaoke import separacao
    if not separacao.disponivel():
        return 2
    separacao.separar_arquivo(Path(video), Path(saida))
    return 0 if Path(saida).is_file() else 1


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--teste-ia":
        sys.exit(_teste_ia(sys.argv[2], sys.argv[3]))
    from furarte_karaoke.app import main
    sys.exit(main())
