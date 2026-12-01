"""Onde ficam os dados, a biblioteca de músicas e os programas auxiliares."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

WINDOWS = sys.platform == "win32"
RAIZ_PROJETO = Path(__file__).resolve().parent.parent
EXE = ".exe" if WINDOWS else ""


def pasta_dados() -> Path:
    """%LOCALAPPDATA%\\FurArteKaraoke no Windows, ~/.local/share/FurArteKaraoke no Linux.

    FURARTE_DATA troca a pasta (usado nos testes)."""
    ov = os.environ.get("FURARTE_DATA")
    if ov:
        base = Path(ov)
    elif WINDOWS:
        base = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "FurArteKaraoke"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))) / "FurArteKaraoke"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _sub(nome: str) -> Path:
    p = pasta_dados() / nome
    p.mkdir(parents=True, exist_ok=True)
    return p


def pasta_bin() -> Path:
    return _sub("bin")


def pasta_historico() -> Path:
    return _sub("historico")


def pasta_web() -> Path:
    return _sub("navegador")


def pasta_biblioteca() -> Path:
    from . import config  # evita import circular
    p = config.get("pasta_biblioteca")
    pasta = Path(p) if p else pasta_dados() / "biblioteca"
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def pasta_recursos() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "furarte_karaoke" / "recursos"  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent / "recursos"


def recurso(nome: str) -> str:
    return str(pasta_recursos() / nome)


def _procurar(nome: str, *subpastas: str) -> Path | None:
    """Procura nos dados do app, na pasta dev_bin do projeto, dentro do AppImage e no PATH."""
    candidatos = [pasta_bin() / nome]
    for sub in subpastas:
        candidatos.append(pasta_bin() / sub / nome)
        candidatos.append(RAIZ_PROJETO / "dev_bin" / sub / nome)
    if getattr(sys, "frozen", False):
        candidatos.append(Path(sys._MEIPASS) / "bin" / nome)  # type: ignore[attr-defined]
    for c in candidatos:
        if c.is_file():
            return c
    achado = shutil.which(nome)
    return Path(achado) if achado else None


def achar_ffmpeg() -> Path | None:
    p = _procurar("ffmpeg" + EXE, "ffmpeg")
    if p or not WINDOWS:
        return p
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    if base.is_dir():
        for exe in base.glob("Gyan.FFmpeg*/**/bin/ffmpeg.exe"):
            return exe
    return None


def achar_ytdlp() -> Path | None:
    return _procurar(("yt-dlp.exe" if WINDOWS else "yt-dlp"), "yt-dlp")


def achar_deno() -> Path | None:
    return _procurar("deno" + EXE, "deno")


def achar_libmpv() -> Path | None:
    """No Windows é a libmpv-2.dll; no Linux deixamos o python-mpv achar a do sistema."""
    if WINDOWS:
        return _procurar("libmpv-2.dll", "mpv")
    for nome in ("libmpv.so.2", "libmpv.so.1", "libmpv.so"):
        p = _procurar(nome, "mpv")
        if p:
            return p
    import ctypes.util
    achado = ctypes.util.find_library("mpv")
    return Path(achado) if achado else None


def preparar_libmpv() -> None:
    """Deixa a libmpv visível pro python-mpv antes do `import mpv`."""
    p = achar_libmpv()
    if p and p.is_absolute() and p.parent.is_dir():
        os.environ["PATH"] = str(p.parent) + os.pathsep + os.environ.get("PATH", "")
        if not WINDOWS:
            os.environ["LD_LIBRARY_PATH"] = str(p.parent) + os.pathsep + os.environ.get("LD_LIBRARY_PATH", "")
        if WINDOWS and hasattr(os, "add_dll_directory"):
            os.add_dll_directory(str(p.parent))
        if not WINDOWS:
            # o python-mpv usa find_library("mpv"), que não enxerga a libmpv que vem dentro do AppImage
            import ctypes.util
            original = ctypes.util.find_library
            ctypes.util.find_library = lambda nome: str(p) if nome == "mpv" else original(nome)
