"""Biblioteca: tudo que já foi baixado fica guardado e toca sem internet."""
from __future__ import annotations

import json
import shutil
import threading
import time
from pathlib import Path

from . import caminhos, nomes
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
        for d in self.itens.values():       # instrumental apagado à mão
            if d.get("sem_voz") and not (self.pasta / d["sem_voz"]).is_file():
                d.pop("sem_voz", None)
                d.pop("ganho_sem_voz", None)
            if d.get("thumb") and not (self.pasta / d["thumb"]).is_file():
                d.pop("thumb", None)

    @staticmethod
    def _nomes(d: dict) -> list[str]:
        """Todos os arquivos de uma música na pasta (vídeo/áudio, instrumental, miniatura)."""
        return [n for n in (d.get("arquivo"), d.get("sem_voz"), d.get("thumb")) if n]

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

    def atraso(self, video_id: str) -> float:
        """Sincronia desta música (s, somada à do equipamento)."""
        return float(self.itens.get(video_id, {}).get("atraso", 0.0))

    def definir_atraso(self, video_id: str, seg: float) -> bool:
        with _lock:
            if video_id not in self.itens:
                return False
            if abs(seg) < 0.001:
                self.itens[video_id].pop("atraso", None)
            else:
                self.itens[video_id]["atraso"] = round(seg, 3)
            self._salvar()
            return True

    # ------------------------------------------------------------ versão sem voz (instrumental feito pela IA)
    def arquivo_sem_voz(self, video_id: str) -> Path | None:
        d = self.itens.get(video_id)
        if d and d.get("sem_voz"):
            p = self.pasta / d["sem_voz"]
            if p.is_file():
                return p
        return None

    def ganho_sem_voz(self, video_id: str) -> float:
        return float(self.itens.get(video_id, {}).get("ganho_sem_voz", 0.0))

    def destino_sem_voz(self, video_id: str) -> Path:
        return self.pasta / f"{video_id}.semvoz.m4a"

    def registrar_sem_voz(self, video_id: str, arquivo: Path, ganho_db: float) -> None:
        with _lock:
            if video_id in self.itens:
                self.itens[video_id]["sem_voz"] = arquivo.name
                self.itens[video_id]["ganho_sem_voz"] = round(ganho_db, 2)
                self._salvar()

    def usar_sem_voz(self, video_id: str) -> bool:
        """A última escolha pra essa música (marca sozinho a caixinha "tirar a voz")."""
        return bool(self.itens.get(video_id, {}).get("usar_sem_voz", False))

    def lembrar_sem_voz(self, video_id: str, usar: bool) -> None:
        with _lock:
            if video_id in self.itens and bool(self.itens[video_id].get("usar_sem_voz")) != usar:
                self.itens[video_id]["usar_sem_voz"] = usar
                self._salvar()

    def usar_filtro_voz(self, video_id: str) -> bool:
        return bool(self.itens.get(video_id, {}).get("usar_filtro_voz", False))

    def lembrar_filtro_voz(self, video_id: str, usar: bool) -> None:
        with _lock:
            if video_id in self.itens and bool(self.itens[video_id].get("usar_filtro_voz")) != usar:
                self.itens[video_id]["usar_filtro_voz"] = usar
                self._salvar()

    def registrar(self, video_id: str, arquivo: Path, titulo: str, canal: str, duracao: int,
                  ganho_db: float = 0.0) -> None:
        with _lock:
            antigo = self.itens.get(video_id, {})
            self.itens[video_id] = {
                "titulo": titulo, "canal": canal, "duracao": duracao, "ganho_db": round(ganho_db, 2),
                "arquivo": arquivo.name, "baixado_em": antigo.get("baixado_em") or time.time(),
                "vezes": antigo.get("vezes", 0),
            }
            for k in ("sem_voz", "ganho_sem_voz", "usar_sem_voz", "usar_filtro_voz", "ultima_vez", "atraso"):
                if k in antigo:
                    self.itens[video_id][k] = antigo[k]
            self._salvar()

    # ------------------------------------------------------------ músicas importadas do computador
    def registrar_importado(self, video_id: str, arquivo: Path, titulo: str, artista: str, duracao: int,
                            ganho_db: float, tipo: str, origem: str, thumb: Path | None = None,
                            letra: str = "", letra_por_cima: bool = False, karaoke: bool = False) -> None:
        with _lock:
            d = {"titulo": titulo, "canal": artista, "duracao": duracao, "ganho_db": round(ganho_db, 2),
                 "arquivo": arquivo.name, "baixado_em": time.time(), "vezes": 0,
                 "importado": True, "tipo": tipo, "origem": origem}
            if thumb:
                d["thumb"] = thumb.name
            if letra:
                d["letra"] = letra
            if karaoke:                 # vídeo que já é de karaokê: a letra vem no próprio vídeo
                d["karaoke"] = True
            elif letra_por_cima:
                d["letra_por_cima"] = True
            self.itens[video_id] = d
            self._salvar()

    def importado(self, video_id: str) -> bool:
        return bool(self.itens.get(video_id, {}).get("importado"))

    def so_audio(self, video_id: str) -> bool:
        d = self.itens.get(video_id, {})
        return bool(d.get("importado")) and d.get("tipo") == "audio"

    def karaoke(self, video_id: str) -> bool:
        """Vídeo importado que já é de karaokê (letra no próprio vídeo): o app não põe letra."""
        return bool(self.itens.get(video_id, {}).get("karaoke"))

    def definir_karaoke(self, video_id: str, sim: bool) -> None:
        with _lock:
            if video_id in self.itens:
                if sim:
                    self.itens[video_id]["karaoke"] = True
                    self.itens[video_id].pop("letra_por_cima", None)
                else:
                    self.itens[video_id].pop("karaoke", None)
                self._salvar()

    def arquivo_thumb(self, video_id: str) -> Path | None:
        d = self.itens.get(video_id)
        if d and d.get("thumb"):
            p = self.pasta / d["thumb"]
            if p.is_file():
                return p
        return None

    def letra(self, video_id: str) -> str:
        return self.itens.get(video_id, {}).get("letra", "")

    def definir_letra(self, video_id: str, texto: str) -> None:
        with _lock:
            if video_id in self.itens:
                if texto.strip():
                    self.itens[video_id]["letra"] = texto.strip()
                else:
                    self.itens[video_id].pop("letra", None)
                self._salvar()

    def letra_por_cima(self, video_id: str) -> bool:
        return bool(self.itens.get(video_id, {}).get("letra_por_cima"))

    def definir_letra_por_cima(self, video_id: str, sim: bool) -> None:
        with _lock:
            if video_id in self.itens:
                if sim:
                    self.itens[video_id]["letra_por_cima"] = True
                else:
                    self.itens[video_id].pop("letra_por_cima", None)
                self._salvar()

    def mostra_letra(self, video_id: str) -> bool:
        """Se o app desenha a letra na TV nessa música (só áudio, ou vídeo com "letra por cima")."""
        d = self.itens.get(video_id, {})
        return bool(d.get("importado") and d.get("letra") and not d.get("karaoke")
                    and (d.get("tipo") == "audio" or d.get("letra_por_cima")))

    def atraso_letra(self, video_id: str) -> float:
        return float(self.itens.get(video_id, {}).get("atraso_letra", 0.0))

    def definir_atraso_letra(self, video_id: str, seg: float) -> bool:
        with _lock:
            if video_id not in self.itens:
                return False
            if abs(seg) < 0.001:
                self.itens[video_id].pop("atraso_letra", None)
            else:
                self.itens[video_id]["atraso_letra"] = round(seg, 3)
            self._salvar()
            return True

    def tocou(self, video_id: str) -> None:
        with _lock:
            if video_id in self.itens:
                self.itens[video_id]["vezes"] = self.itens[video_id].get("vezes", 0) + 1
                self.itens[video_id]["ultima_vez"] = time.time()
                self._salvar()

    def renomear(self, video_id: str, titulo: str, artista: str | None = None) -> None:
        with _lock:
            if video_id in self.itens:
                self.itens[video_id]["titulo"] = titulo
                if artista is not None:
                    self.itens[video_id]["canal"] = artista
                self._salvar()

    def artistas(self) -> set[str]:
        """Artistas que já estão na biblioteca (nomes compactos), pra descobrir o lado do artista nos títulos."""
        return {nomes.compacto(d.get("canal", "")) for d in self.itens.values()
                if d.get("canal") and not nomes.canal_de_karaoke(d["canal"])}

    def lista_artistas(self) -> list[str]:
        """Pro completar do campo Artista."""
        vistos: dict[str, str] = {}
        for d in self.itens.values():
            c = (d.get("canal") or "").strip()
            if c and not nomes.canal_de_karaoke(c):
                vistos.setdefault(nomes.compacto(c), c)
        return sorted(vistos.values(), key=str.casefold)

    def arrumar_nomes(self) -> list[str]:
        """Uma vez (1.3): músicas do YouTube baixadas antes ficaram com o título inteiro ("Artista - Música") e o
        canal no lugar do artista. Separa as que ainda têm "X - Y" no nome; nas outras só tira o canal de
        karaokê do lugar do artista (as editadas à mão ficam). Devolve os video_ids que mudaram."""
        mudou = []
        with _lock:
            conhecidos = self.artistas()
            for vid, d in self.itens.items():
                if d.get("importado"):
                    continue
                tit, can = d.get("titulo", ""), d.get("canal", "")
                if nomes.tem_separador(tit):
                    m, a = nomes.separar(tit, can, conhecidos)
                elif nomes.canal_de_karaoke(can):
                    m, a = nomes.limpar(tit) or tit, ""
                else:
                    continue
                if m and (m, a) != (tit, can):
                    d["titulo"], d["canal"] = m, a
                    mudou.append(vid)
            if mudou:
                self._salvar()
        return mudou

    def buscar(self, termo: str, limite: int = 30) -> list[dict]:
        palavras = normalizar(termo).split()
        out = []
        for vid, d in self.itens.items():
            alvo = normalizar(d["titulo"] + " " + d.get("canal", ""))
            if all(p in alvo for p in palavras):
                out.append({"video_id": vid, "titulo": d["titulo"], "canal": d.get("canal", ""),
                            "duracao": d.get("duracao", 0), "local": True, "vezes": d.get("vezes", 0),
                            "baixado_em": d.get("baixado_em", 0), "sem_voz": bool(d.get("sem_voz")),
                            "importado": bool(d.get("importado")), "tipo": d.get("tipo", "video"),
                            "letra": bool(d.get("letra")), "karaoke": bool(d.get("karaoke"))})
        out.sort(key=lambda x: -x["vezes"])
        return out[:limite]

    def tamanho_bytes(self) -> int:
        total = 0
        for d in list(self.itens.values()):
            for n in self._nomes(d):
                try:
                    total += (self.pasta / n).stat().st_size
                except OSError:
                    pass
        return total

    def limpar(self) -> None:
        with _lock:
            nomes = {n for d in self.itens.values() for n in self._nomes(d)}
            sobras = [*self.pasta.glob("*.mp4"), *self.pasta.glob("*.semvoz.m4a"), *self.pasta.glob("*.parcial")]
            for p in [*(self.pasta / n for n in nomes), *sobras]:
                try:
                    p.unlink()
                except OSError:
                    pass
            self.itens = {}
            self._salvar()

    def remover(self, video_id: str) -> None:
        with _lock:
            d = self.itens.get(video_id)
            for n in (self._nomes(d) if d else []):
                try:
                    (self.pasta / n).unlink()
                except OSError:
                    pass
            self.itens.pop(video_id, None)
            self._salvar()

    def mover_para(self, nova: Path) -> None:
        nova.mkdir(parents=True, exist_ok=True)
        with _lock:
            for d in self.itens.values():
                for nome in self._nomes(d):
                    src = self.pasta / nome if nome else None
                    if src and src.is_file():
                        shutil.move(str(src), str(nova / nome))
            self.pasta = nova
            self._arq = nova / "indice.json"
            self._salvar()
