"""Ponto de entrada (também usado pelo PyInstaller): python rodar.py"""
import sys

from furarte_karaoke.app import main

if __name__ == "__main__":
    sys.exit(main())
