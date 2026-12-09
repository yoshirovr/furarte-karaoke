"""Importar músicas do computador (vídeo ou só áudio) pra biblioteca.

Segurança: só aceita extensões de mídia, confere com o ffmpeg se é mídia de verdade
(tem áudio e duração) e nunca executa nada — o arquivo só é copiado e lido pelo ffmpeg/mpv.
"""
from __future__ import annotations

import hashlib
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import caminhos, nomes

_SEM_JANELA = 0x08000000 if caminhos.WINDOWS else 0  # CREATE_NO_WINDOW

EXT_VIDEO = (".mp4", ".mkv", ".webm", ".avi", ".mov")
EXT_AUDIO = (".mp3", ".m4a", ".flac", ".ogg", ".wav", ".opus")
EXTENSOES = EXT_VIDEO + EXT_AUDIO
PREFIXO = "arq_"


class Cancelado(Exception):
    pass


def importado(video_id: str) -> bool:
    return video_id.startswith(PREFIXO)


def listar(entradas: list[Path], cancelado: Callable[[], bool] = lambda: False) -> list[Path]:
    """Arquivos de mídia das entradas (pastas: todas as subpastas também), sem repetir."""
    vistos: set[Path] = set()
    out: list[Path] = []

    def add(p: Path) -> None:
        if p.suffix.lower() in EXTENSOES and p.is_file():
            try:
                chave = p.resolve()
            except OSError:
                chave = p
            if chave not in vistos:
                vistos.add(chave)
                out.append(p)

    for e in entradas:
        if cancelado():
            break
        if e.is_dir():
            try:
                achados = sorted((p for p in e.rglob("*") if p.suffix.lower() in EXTENSOES),
                                 key=lambda p: str(p).lower())
            except OSError:
                achados = []
            for p in achados:
                if cancelado():
                    break
                add(p)
        else:
            add(e)
    return out


# ---------------------------------------------------------------- conferir com o ffmpeg

@dataclass
class Sonda:
    ok: bool = False
    tipo: str = "audio"          # "audio" ou "video"
    duracao: float = 0.0
    tags: dict[str, str] = field(default_factory=dict)
    tem_capa: bool = False
    erro: str = ""


_DUR = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
_STREAM = re.compile(r"^\s*Stream #\d+:\d+.*?:\s*(Video|Audio):\s*(\w+)?(.*)$")
_META = re.compile(r"^(\s+)([A-Za-z_][\w-]*)\s*:\s?(.*)$")
_IMAGEM = {"mjpeg", "png", "bmp", "gif", "webp", "jpeg"}


def analisar_saida(txt: str) -> Sonda:
    """Lê o que `ffmpeg -i arquivo` escreve (separado pra dar pra testar sem ffmpeg)."""
    s = Sonda()
    tem_audio = tem_video = False
    no_meta = False
    for linha in txt.splitlines():
        if linha.startswith("Input #"):
            continue
        if linha.startswith("  Metadata:"):        # metadados do arquivo (2 espaços)
            no_meta = True
            continue
        if no_meta:
            m = _META.match(linha)
            if m and len(m.group(1)) == 4:
                chave = m.group(2).lower()
                if chave not in s.tags:
                    s.tags[chave] = m.group(3).strip()
                continue
            if m and len(m.group(1)) > 4 and s.tags:   # continuação (ex.: letra em várias linhas)
                continue
            no_meta = False
        m = _DUR.search(linha)
        if m and linha.lstrip().startswith("Duration"):
            h, mi, se = m.groups()
            s.duracao = int(h) * 3600 + int(mi) * 60 + float(se)
            continue
        m = _STREAM.match(linha)
        if m:
            tipo, codec, resto = m.group(1), (m.group(2) or "").lower(), m.group(3) or ""
            if tipo == "Audio":
                tem_audio = True
            elif "attached pic" in resto or codec in _IMAGEM:
                s.tem_capa = True
            else:
                tem_video = True
    s.tipo = "video" if tem_video else "audio"
    s.ok = tem_audio and s.duracao > 1
    if not s.ok:
        s.erro = "sem_audio" if s.duracao > 1 else "nao_midia"
    return s


def sondar(arq: Path) -> Sonda:
    ff = caminhos.achar_ffmpeg()
    if not ff:
        return Sonda(erro="sem_ffmpeg")
    try:
        r = subprocess.run([str(ff), "-hide_banner", "-nostdin", "-i", str(arq)],
                           capture_output=True, timeout=60, creationflags=_SEM_JANELA)
    except (OSError, subprocess.SubprocessError):
        return Sonda(erro="nao_midia")
    return analisar_saida(r.stderr.decode("utf-8", "replace"))


# ---------------------------------------------------------------- nome e artista

_LIXO_NOME = re.compile(r"\s*[\(\[][^\)\]]*(karaok|kara[oô]k|playback|instrumental|backing|lyrics?|letra|official|oficial|"
                        r"video|v[ií]deo|audio|áudio|hd|4k|1080|720)[^\)\]]*[\)\]]", re.I)
_NUM_FAIXA = re.compile(r"^\s*\d{1,3}\s*[-.)_ ]\s*")


def adivinhar(arq: Path, tags: dict[str, str], conhecidos: set[str] | None = None) -> tuple[str, str]:
    """(música, artista): das tags; senão do nome "Artista - Música" (os artistas da biblioteca ajudam a achar o
    lado certo); senão o nome do arquivo. O que estiver entre parênteses sai."""
    titulo = (tags.get("title") or "").strip()
    artista = (tags.get("artist") or tags.get("album_artist") or "").strip()
    if titulo:
        return nomes.limpar(titulo) or titulo, artista
    nome = arq.stem.replace("_", " ")
    nome = re.sub(r"\s{2,}", " ", _LIXO_NOME.sub("", nome)).strip()
    nome = _NUM_FAIXA.sub("", nome) or nome
    for sep in (" - ", " – ", " — ", " | "):
        if sep in nome:
            a, m = nome.split(sep, 1)
            if a.strip() and m.strip():
                if sep == " | ":
                    return nomes.limpar(m) or m.strip(), artista or a.strip()
                musica, achado = nomes.separar(nome, "", conhecidos)
                return musica, artista or achado
    return nomes.limpar(nome) or nome or arq.stem, artista


_KARAOKE = re.compile(r"karaok|kara[oô]k[eê]|playback|instrumental|backing\s*track|sing\s*along|"
                      r"vers[aã]o\s+karaok|off\s*vocal", re.I)


def eh_karaoke(arq: Path, tags: dict[str, str] | None = None) -> bool:
    """Palpite pelo nome do arquivo (e pelo título das tags): vídeo que já é de karaokê/playback/instrumental."""
    alvo = arq.stem.replace("_", " ") + " " + " ".join((tags or {}).get(k, "") for k in ("title", "comment"))
    return bool(_KARAOKE.search(alvo))


# ---------------------------------------------------------------- id (mesmo arquivo = mesmo id)

def id_arquivo(arq: Path) -> str:
    """Rápido: tamanho + começo + fim do arquivo. O mesmo arquivo sempre dá o mesmo id."""
    tam = arq.stat().st_size
    h = hashlib.sha1(str(tam).encode())
    with open(arq, "rb") as f:
        h.update(f.read(1 << 20))
        if tam > 2 << 20:
            f.seek(-(1 << 20), 2)
            h.update(f.read(1 << 20))
    return PREFIXO + h.hexdigest()[:16]


# ---------------------------------------------------------------- cópia e miniatura

def copiar(origem: Path, destino: Path, progresso: Callable[[float], None] = lambda p: None,
           cancelado: Callable[[], bool] = lambda: False) -> None:
    tam = max(1, origem.stat().st_size)
    tmp = destino.with_name(destino.name + ".parcial")
    feito = 0
    try:
        with open(origem, "rb") as fi, open(tmp, "wb") as fo:
            while True:
                if cancelado():
                    raise Cancelado()
                bloco = fi.read(4 << 20)
                if not bloco:
                    break
                fo.write(bloco)
                feito += len(bloco)
                progresso(feito / tam)
        tmp.replace(destino)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def extrair_miniatura(arq: Path, sonda: Sonda, destino: Path) -> bool:
    """Um quadro do vídeo (a 20%) ou a capa do álbum, em JPG pequeno."""
    ff = caminhos.achar_ffmpeg()
    if not ff or (sonda.tipo == "audio" and not sonda.tem_capa):
        return False
    if sonda.tipo == "video":
        args = ["-ss", f"{max(0.0, sonda.duracao * 0.2):.2f}", "-i", str(arq), "-map", "0:V:0"]   # V = sem capa
    else:
        args = ["-i", str(arq), "-map", "0:v:0"]
    try:
        subprocess.run([str(ff), "-hide_banner", "-nostdin", "-loglevel", "error", "-y", *args,
                        "-frames:v", "1", "-an", "-vf", "scale=320:-2", "-q:v", "4", str(destino)],
                       capture_output=True, timeout=60, creationflags=_SEM_JANELA)
    except (OSError, subprocess.SubprocessError):
        return False
    return destino.is_file() and destino.stat().st_size > 0
