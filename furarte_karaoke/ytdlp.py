"""Busca e download no YouTube via yt-dlp (programa separado, que se atualiza sozinho)."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
from typing import Callable

from . import caminhos, config

_SEM_JANELA = 0x08000000 if caminhos.WINDOWS else 0  # CREATE_NO_WINDOW

_ID_RE = re.compile(r"(?:v=|youtu\.be/|/shorts/|/live/|/embed/)([A-Za-z0-9_-]{11})")


def extrair_id(url: str) -> str | None:
    m = _ID_RE.search(url or "")
    return m.group(1) if m else None


def url_video(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"


def thumb(video_id: str) -> str:
    return f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg"


def comando_base() -> list[str]:
    exe = caminhos.achar_ytdlp()
    if exe:
        base = [str(exe)]
    elif not getattr(sys, "frozen", False):
        base = [sys.executable, "-m", "yt_dlp"]   # desenvolvimento: pacote do pip
    else:
        raise RuntimeError("yt-dlp não encontrado.")
    deno = caminhos.achar_deno()
    if deno:
        base += ["--js-runtimes", f"deno:{deno}"]
    base += ["--no-warnings", "--encoding", "utf-8", "--color", "never"]
    return base


def _rodar(args: list[str], timeout: float = 60) -> str:
    r = subprocess.run(comando_base() + args, capture_output=True, timeout=timeout,
                       creationflags=_SEM_JANELA)
    if r.returncode != 0:
        erro = r.stderr.decode("utf-8", "replace").strip().splitlines()
        raise RuntimeError(erro[-1] if erro else "yt-dlp falhou")
    return r.stdout.decode("utf-8", "replace")


# ---------------------------------------------------------------- títulos

_LIXO = re.compile(
    r"\s*[\(\[\{][^\)\]\}]*(karaok|instrumental|vers[ãa]o|version|versi[óo]n|playback|lyrics?|letra|"
    r"backing|sing ?along|hd|4k|1080|720|official|oficial)[^\)\]\}]*[\)\]\}]",
    re.I)
_LIXO_FIM = re.compile(
    r"\s*[-–—|:/]+\s*(karaok[eê]?|instrumental|playback|vers[ãa]o karaok[eê]|karaoke version|"
    r"with lyrics|com letra|lyrics)\b.*$", re.I)
_PALAVRA_SOLTA = re.compile(r"\b(karaok[eê]|karaoke version|instrumental)\b", re.I)


def limpar_titulo(t: str) -> str:
    s = _LIXO.sub("", t or "")
    s = _LIXO_FIM.sub("", s)
    s = _PALAVRA_SOLTA.sub("", s)
    s = re.sub(r"\s{2,}", " ", s).strip(" -–—|:/")
    return s or (t or "").strip()


def normalizar(t: str) -> str:
    """Minúsculas sem acento, pra comparar buscas."""
    s = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s.lower()).strip()


# ---------------------------------------------------------------- busca

def buscar(termo: str, n: int = 15) -> list[dict]:
    if config.get("busca_add_karaoke") and "karaok" not in normalizar(termo):
        termo = termo + " karaokê"
    saida = _rodar(["--flat-playlist", "-J", f"ytsearch{n}:{termo}"], timeout=40)
    d = json.loads(saida)
    out = []
    for e in d.get("entries") or []:
        vid = e.get("id")
        if not vid or len(vid) != 11:
            continue
        out.append({
            "video_id": vid,
            "titulo_original": e.get("title") or "",
            "titulo": limpar_titulo(e.get("title") or ""),
            "canal": e.get("channel") or e.get("uploader") or "",
            "duracao": int(e.get("duration") or 0),
        })
    return out


def info(video_id: str) -> dict:
    saida = _rodar(["-J", "--no-playlist", "--skip-download", url_video(video_id)], timeout=40)
    e = json.loads(saida)
    return {
        "video_id": video_id,
        "titulo_original": e.get("title") or "",
        "titulo": limpar_titulo(e.get("title") or ""),
        "canal": e.get("channel") or e.get("uploader") or "",
        "duracao": int(e.get("duration") or 0),
    }


# ---------------------------------------------------------------- download

def formato() -> str:
    h = int(config.get("qualidade") or 720)
    # H.264 primeiro (decodifica liso até em PC fraco), depois qualquer coisa que não seja AV1
    return (f"bv*[height<={h}][vcodec^=avc1]+ba[ext=m4a]/"
            f"bv*[height<={h}][vcodec!^=av01]+ba/"
            f"b[height<={h}]/bv*+ba/b")


class Cancelado(Exception):
    pass


def baixar(video_id: str, pasta: Path, progresso: Callable[[float], None],
           cancelado: Callable[[], bool] = lambda: False) -> Path:
    """Baixa o vídeo em pasta/<id>.mp4 e devolve o caminho."""
    pasta.mkdir(parents=True, exist_ok=True)
    final = pasta / f"{video_id}.mp4"
    if final.is_file() and final.stat().st_size > 0:
        progresso(1.0)
        return final
    args = ["--no-playlist", "-f", formato(), "--merge-output-format", "mp4",
            "--newline", "--progress", "--quiet",
            "--progress-template", "download:PCT %(progress._percent_str)s",
            "--no-part", "--no-mtime",
            "-o", str(pasta / f"{video_id}.%(ext)s")]
    ff = caminhos.achar_ffmpeg()
    if ff:
        args += ["--ffmpeg-location", str(ff.parent)]
    proc = subprocess.Popen(comando_base() + args + [url_video(video_id)],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            creationflags=_SEM_JANELA)
    fase, ultimo = 0, 0.0
    assert proc.stdout is not None
    for linha in iter(proc.stdout.readline, b""):
        if cancelado():
            proc.kill()
            raise Cancelado()
        s = linha.decode("utf-8", "replace").strip()
        if s.startswith("PCT"):
            try:
                pct = float(s[3:].strip().rstrip("%")) / 100
            except ValueError:
                continue
            if pct < ultimo - 0.5:     # começou o 2º arquivo (o áudio)
                fase = 1
            ultimo = pct
            progresso(min(0.99, pct * 0.9 if fase == 0 else 0.9 + pct * 0.09))
    proc.wait()
    if proc.returncode != 0 or not final.is_file():
        erro = proc.stderr.read().decode("utf-8", "replace").strip().splitlines() if proc.stderr else []
        raise RuntimeError(erro[-1] if erro else "download falhou")
    progresso(1.0)
    return final


ALVO_LUFS = -16.0


def medir_ganho(arquivo: Path) -> float:
    """Mede o volume da música (EBU R128) e devolve quantos dB somar pra ficar todo mundo igual."""
    ff = caminhos.achar_ffmpeg()
    if not ff:
        return 0.0
    try:
        r = subprocess.run([str(ff), "-hide_banner", "-nostats", "-i", str(arquivo), "-vn", "-sn",
                            "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
                           capture_output=True, timeout=180, creationflags=_SEM_JANELA)
        txt = r.stderr.decode("utf-8", "replace")
        m = re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", txt)
        if not m:
            return 0.0
        integrado = float(m[-1])
        if integrado < -70:      # silêncio
            return 0.0
        return max(-12.0, min(12.0, ALVO_LUFS - integrado))
    except (OSError, subprocess.SubprocessError, ValueError):
        return 0.0


def atualizar_ytdlp() -> str | None:
    """Roda `yt-dlp -U` no binário próprio, no máximo 1x por dia. Devolve a mensagem ou None."""
    exe = caminhos.achar_ytdlp()
    if not exe or not str(exe).startswith(str(caminhos.pasta_bin())):
        return None
    if time.time() - float(config.get("ultimo_update_ytdlp") or 0) < 20 * 3600:
        return None
    try:
        r = subprocess.run([str(exe), "-U"], capture_output=True, timeout=120, creationflags=_SEM_JANELA)
        config.set("ultimo_update_ytdlp", time.time())
        return r.stdout.decode("utf-8", "replace").strip().splitlines()[-1]
    except (OSError, subprocess.SubprocessError, IndexError):
        return None
