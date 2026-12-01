"""Biblioteca: tudo que já foi baixado fica guardado e toca sem internet."""
from __future__ import annotations

import json
import shutil
import threading
import time
from pathlib import Path

from . import caminhos
from .ytdlp import normalizar

_lock = threading.Lock()


class Biblioteca:
    def __init__(self) -> None:
        self.pasta = caminhos.pasta_biblioteca()
        self._arq = self.pasta / "indice.json"
        try:
            self.itens: dict[str, dict] = json.loads(self._arq.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.itens = {}
        # some com o que foi apagado à mão
        for vid in [v for v, d in self.itens.items() if not (self.pasta / d.get("arquivo", "")).is_file()]:
            del self.itens[vid]

    def _salvar(self) -> None:
        tmp = self._arq.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.itens, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self._arq)

    def arquivo(self, video_id: str) -> Path | None:
        d = self.itens.get(video_id)
        if d:
            p = self.pasta / d["arquivo"]
            if p.is_file():
                return p
        return None

    def ganho(self, video_id: str) -> float:
        return float(self.itens.get(video_id, {}).get("ganho_db", 0.0))

    def registrar(self, video_id: str, arquivo: Path, titulo: str, canal: str, duracao: int,
                  ganho_db: float = 0.0) -> None:
        with _lock:
            antigo = self.itens.get(video_id, {})
            self.itens[video_id] = {
                "titulo": titulo, "canal": canal, "duracao": duracao, "ganho_db": round(ganho_db, 2),
                "arquivo": arquivo.name, "baixado_em": antigo.get("baixado_em") or time.time(),
                "vezes": antigo.get("vezes", 0),
            }
            self._salvar()

    def tocou(self, video_id: str) -> None:
        with _lock:
            if video_id in self.itens:
                self.itens[video_id]["vezes"] = self.itens[video_id].get("vezes", 0) + 1
                self.itens[video_id]["ultima_vez"] = time.time()
                self._salvar()

    def renomear(self, video_id: str, titulo: str) -> None:
        with _lock:
            if video_id in self.itens:
                self.itens[video_id]["titulo"] = titulo
                self._salvar()

    def buscar(self, termo: str, limite: int = 30) -> list[dict]:
        palavras = normalizar(termo).split()
        out = []
        for vid, d in self.itens.items():
            alvo = normalizar(d["titulo"] + " " + d.get("canal", ""))
            if all(p in alvo for p in palavras):
                out.append({"video_id": vid, "titulo": d["titulo"], "canal": d.get("canal", ""),
                            "duracao": d.get("duracao", 0), "local": True, "vezes": d.get("vezes", 0),
                            "baixado_em": d.get("baixado_em", 0)})
        out.sort(key=lambda x: -x["vezes"])
        return out[:limite]

    def tamanho_bytes(self) -> int:
        return sum(p.stat().st_size for p in self.pasta.glob("*.mp4"))

    def limpar(self) -> None:
        with _lock:
            for p in self.pasta.glob("*.mp4"):
                try:
                    p.unlink()
                except OSError:
                    pass
            self.itens = {}
            self._salvar()

    def remover(self, video_id: str) -> None:
        with _lock:
            p = self.arquivo(video_id)
            if p:
                try:
                    p.unlink()
                except OSError:
                    pass
            self.itens.pop(video_id, None)
            self._salvar()

    def mover_para(self, nova: Path) -> None:
        nova.mkdir(parents=True, exist_ok=True)
        with _lock:
            for d in self.itens.values():
                src = self.pasta / d["arquivo"]
                if src.is_file():
                    shutil.move(str(src), str(nova / d["arquivo"]))
            self.pasta = nova
            self._arq = nova / "indice.json"
            self._salvar()
