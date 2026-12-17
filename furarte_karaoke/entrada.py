"""Pasta "entrada": vídeos que o FurArte Separa manda pra cá ("Mandar pro Karaokê").

Cada um chega como <nome>.mp4 + <nome>.json ({"musica", "artista", "karaoke"}). O .json é gravado por último,
então quando ele existe o vídeo já está inteiro. Aqui o vídeo é movido pra biblioteca e registrado como importado.
Segurança: só .mp4/.mkv/.webm, conferido com o ffmpeg (tem áudio e duração) — nada é executado.
"""
from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path

from . import caminhos, importar, ytdlp

log = logging.getLogger(__name__)


def pasta() -> Path:
    p = caminhos.pasta_dados() / "entrada"
    p.mkdir(parents=True, exist_ok=True)
    return p


def pendentes() -> list[Path]:
    try:
        return sorted(p for p in pasta().glob("*.json") if p.is_file())
    except OSError:
        return []


def processar(bib) -> list[str]:
    """Importa o que estiver na pasta. Devolve os nomes das músicas que entraram."""
    feitas = []
    for j in pendentes():
        video = next((j.with_suffix(e) for e in (".mp4", ".mkv", ".webm") if j.with_suffix(e).is_file()), None)
        try:
            info = json.loads(j.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            info = None
        if video is None or not isinstance(info, dict):
            _descartar(j, video)
            continue
        sonda = importar.sondar(video)
        if not sonda.ok:
            log.warning("entrada: %s não é mídia (%s)", video.name, sonda.erro)
            _descartar(j, video)
            continue
        try:
            vid = importar.id_arquivo(video)
            destino = bib.pasta / f"{vid}{video.suffix.lower()}"
            thumb = bib.pasta / f"{vid}.jpg"
            shutil.move(str(video), str(destino))
            ganho = ytdlp.medir_ganho(destino)
            tem_thumb = importar.extrair_miniatura(destino, sonda, thumb)
            musica = str(info.get("musica") or video.stem)[:200]
            artista = str(info.get("artista") or "")[:200]
            bib.registrar_importado(vid, destino, musica, artista, int(round(sonda.duracao)), ganho, sonda.tipo,
                                    str(info.get("origem") or video.name)[:200], thumb if tem_thumb else None,
                                    "", False, bool(info.get("karaoke", True)))
            j.unlink(missing_ok=True)
            feitas.append(musica)
        except OSError as e:
            log.warning("entrada: %s: %s", j.name, e)
    return feitas


def _descartar(j: Path, video: Path | None) -> None:
    for p in (j, video):
        if p is not None:
            try:
                p.unlink()
            except OSError:
                pass
