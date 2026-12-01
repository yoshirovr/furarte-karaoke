"""Fila de quem vai cantar, downloads em segundo plano e histórico da noite."""
from __future__ import annotations

import csv
import json
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from . import caminhos, ytdlp
from .biblioteca import Biblioteca
from .pessoas import Pessoas, chave

TOM_MIN, TOM_MAX = -6, 6


@dataclass
class Item:
    video_id: str
    titulo: str
    participante: str
    canal: str = ""
    duracao: int = 0
    tom: int = 0
    volume: int = 100
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])
    estado: str = "baixando"     # baixando | pronto | erro
    progresso: float = 0.0
    erro: str = ""
    adicionado_em: float = field(default_factory=time.time)

    @staticmethod
    def de_dict(d: dict) -> "Item":
        campos = {k: v for k, v in d.items() if k in Item.__dataclass_fields__}
        return Item(**campos)


class Fila(QObject):
    mudou = Signal()                 # ordem/itens mudaram
    item_mudou = Signal(str)         # id: progresso/estado/tom
    atual_mudou = Signal()
    historico_mudou = Signal()

    def __init__(self, biblioteca: Biblioteca) -> None:
        super().__init__()
        self.bib = biblioteca
        self.pessoas = Pessoas()
        self.itens: list[Item] = []
        self.atual: Item | None = None
        self.historico: list[dict] = []
        self._lock = threading.Lock()
        self._sem = threading.Semaphore(2)          # 2 downloads ao mesmo tempo
        self._cancelados: set[str] = set()
        self._arq = caminhos.pasta_dados() / "fila.json"
        self._arq_hist = caminhos.pasta_historico() / f"{datetime.now():%Y-%m-%d}.json"
        self._carregar()

    # ------------------------------------------------------------ persistência
    def _carregar(self) -> None:
        try:
            d = json.loads(self._arq.read_text(encoding="utf-8"))
            itens = [Item.de_dict(x) for x in d.get("itens", [])]
            if d.get("atual"):                    # caiu no meio de uma música: volta pro começo da fila
                itens.insert(0, Item.de_dict(d["atual"]))
            self.itens = itens
        except (OSError, ValueError, TypeError):
            self.itens = []
        try:
            self.historico = json.loads(self._arq_hist.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.historico = []
        for it in self.itens:
            it.participante = self.pessoas.cadastrar(it.participante) or it.participante
            self._garantir_download(it)

    def salvar(self) -> None:
        with self._lock:
            d = {"itens": [asdict(i) for i in self.itens], "atual": asdict(self.atual) if self.atual else None}
            tmp = self._arq.with_suffix(".tmp")
            tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(self._arq)

    def _salvar_hist(self) -> None:
        tmp = self._arq_hist.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.historico, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self._arq_hist)

    # ------------------------------------------------------------ consultas
    def por_id(self, item_id: str) -> Item | None:
        if self.atual and self.atual.id == item_id:
            return self.atual
        return next((i for i in self.itens if i.id == item_id), None)

    def proximo(self) -> Item | None:
        return self.itens[0] if self.itens else None

    def quantas_de(self, participante: str) -> int:
        p = participante.strip().casefold()
        return sum(1 for i in self.itens if i.participante.strip().casefold() == p)

    def nomes_conhecidos(self) -> list[str]:
        """Pessoas cadastradas (mais recentes primeiro) + quem está na fila agora."""
        nomes = [p["nome"] for p in self.pessoas.lista()]
        vistos = {chave(n) for n in nomes}
        for i in self.itens:
            if chave(i.participante) not in vistos:
                vistos.add(chave(i.participante))
                nomes.append(i.participante)
        return nomes

    # ------------------------------------------------------------ edição
    def adicionar(self, item: Item) -> None:
        item.participante = self.pessoas.cadastrar(item.participante) or item.participante
        if self.bib.arquivo(item.video_id):
            item.estado, item.progresso = "pronto", 1.0
        self.itens.append(item)
        self.salvar()
        self.mudou.emit()
        self._garantir_download(item)

    def remover(self, item_id: str) -> None:
        self.itens = [i for i in self.itens if i.id != item_id]
        self._cancelados.add(item_id)
        self.salvar()
        self.mudou.emit()

    def reordenar(self, ids: list[str]) -> None:
        pos = {i: n for n, i in enumerate(ids)}
        self.itens.sort(key=lambda it: pos.get(it.id, 10_000))
        self.salvar()
        self.mudou.emit()

    def mover(self, item_id: str, delta: int) -> None:
        idx = next((n for n, i in enumerate(self.itens) if i.id == item_id), None)
        if idx is None:
            return
        novo = max(0, min(len(self.itens) - 1, idx + delta))
        self.itens.insert(novo, self.itens.pop(idx))
        self.salvar()
        self.mudou.emit()

    def editar(self, item_id: str, **campos) -> None:
        it = self.por_id(item_id)
        if not it:
            return
        for k, v in campos.items():
            if k == "tom":
                v = max(TOM_MIN, min(TOM_MAX, int(v)))
            if k == "volume":
                v = max(0, min(150, int(v)))
            if k == "participante":
                v = self.pessoas.cadastrar(v) or v
            setattr(it, k, v)
        if "titulo" in campos:
            self.bib.renomear(it.video_id, it.titulo)
        self.salvar()
        self.item_mudou.emit(item_id)

    def renomear_pessoa(self, antigo: str, novo: str) -> None:
        """Renomeia no cadastro e em quem já está na fila."""
        novo = self.pessoas.renomear(antigo, novo)
        for it in self.itens:
            if chave(it.participante) == chave(antigo):
                it.participante = novo
        self.salvar()
        self.mudou.emit()

    def tentar_de_novo(self, item_id: str) -> None:
        it = self.por_id(item_id)
        if it and it.estado == "erro":
            it.estado, it.erro, it.progresso = "baixando", "", 0.0
            self.item_mudou.emit(item_id)
            self._garantir_download(it)

    # ------------------------------------------------------------ vez de cantar
    def tirar_proximo(self) -> Item | None:
        """Tira o primeiro da fila e vira o atual (vai pro histórico)."""
        if not self.itens:
            return None
        self.atual = self.itens.pop(0)
        self.historico.append({
            "hora": datetime.now().strftime("%H:%M"), "participante": self.atual.participante,
            "titulo": self.atual.titulo, "video_id": self.atual.video_id, "tom": self.atual.tom,
        })
        self._salvar_hist()
        self.bib.tocou(self.atual.video_id)
        self.pessoas.cantou(self.atual.participante, self.atual.titulo)
        self.salvar()
        self.mudou.emit()
        self.atual_mudou.emit()
        self.historico_mudou.emit()
        return self.atual

    def terminar_atual(self) -> None:
        if self.atual:
            self.atual = None
            self.salvar()
            self.atual_mudou.emit()

    def arquivo_de(self, item: Item) -> Path | None:
        return self.bib.arquivo(item.video_id)

    # ------------------------------------------------------------ histórico
    def exportar_historico(self, destino: Path) -> None:
        if destino.suffix.lower() == ".csv":
            with open(destino, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f, delimiter=";")
                w.writerow(["hora", "participante", "musica", "tom", "link"])
                for h in self.historico:
                    w.writerow([h["hora"], h["participante"], h["titulo"], h.get("tom", 0),
                                ytdlp.url_video(h["video_id"])])
        else:
            linhas = [f"🎤 FurArte Karaokê — {datetime.now():%d/%m/%Y}", ""]
            for n, h in enumerate(self.historico, 1):
                linhas.append(f"{n}. {h['participante']} — {h['titulo']}")
            destino.write_text("\n".join(linhas) + "\n", encoding="utf-8")

    def limpar_historico(self) -> None:
        self.historico = []
        self._salvar_hist()
        self.historico_mudou.emit()

    # ------------------------------------------------------------ downloads
    def _garantir_download(self, item: Item) -> None:
        if self.bib.arquivo(item.video_id):
            if item.estado != "pronto":
                item.estado, item.progresso = "pronto", 1.0
                self.item_mudou.emit(item.id)
            return
        item.estado, item.erro = "baixando", ""
        threading.Thread(target=self._baixar, args=(item,), daemon=True).start()

    def _outros_com_video(self, video_id: str) -> list[Item]:
        todos = list(self.itens) + ([self.atual] if self.atual else [])
        return [i for i in todos if i.video_id == video_id]

    def _baixar(self, item: Item) -> None:
        with self._sem:
            if item.id in self._cancelados:
                return
            if self.bib.arquivo(item.video_id):       # outro item com o mesmo vídeo já baixou
                self._marcar_pronto(item.video_id)
                return

            def prog(f: float) -> None:
                for it in self._outros_com_video(item.video_id):
                    it.progresso = f
                    self.item_mudou.emit(it.id)

            try:
                arq = ytdlp.baixar(item.video_id, self.bib.pasta, prog,
                                   cancelado=lambda: item.id in self._cancelados
                                   and not any(i.id not in self._cancelados
                                               for i in self._outros_com_video(item.video_id)))
                ganho = ytdlp.medir_ganho(arq)
                self.bib.registrar(item.video_id, arq, item.titulo, item.canal, item.duracao, ganho)
                self._marcar_pronto(item.video_id)
            except ytdlp.Cancelado:
                pass
            except Exception as e:  # noqa: BLE001
                for it in self._outros_com_video(item.video_id):
                    it.estado, it.erro = "erro", str(e)[:200]
                    self.item_mudou.emit(it.id)

    def _marcar_pronto(self, video_id: str) -> None:
        for it in self._outros_com_video(video_id):
            it.estado, it.progresso = "pronto", 1.0
            self.item_mudou.emit(it.id)
        self.salvar()
