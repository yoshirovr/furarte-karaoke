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

from . import caminhos, importar, nomes, separacao, ytdlp
from .textos import t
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
    sem_voz: bool = False        # tocar a versão sem voz (a IA tira a voz depois de baixar)
    filtro_voz: bool = False     # tirar a voz sem IA: filtro na hora, cancela o que está no centro do som
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])
    estado: str = "baixando"     # baixando | separando | pronto | erro
    progresso: float = 0.0
    erro: str = ""
    adicionado_em: float = field(default_factory=time.time)

    @property
    def rotulo(self) -> str:
        """Música e artista numa linha só ("Música — Artista")."""
        return nomes.juntar(self.titulo, self.canal)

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
        self._sep_lock = threading.Lock()           # a IA tira a voz de uma música por vez
        self._separando: set[str] = set()           # video_ids na fila da IA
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

    def esperando_voz(self, item: Item) -> bool:
        """Pediu sem voz e a IA ainda não terminou: a vez passa pro próximo pronto."""
        return item.sem_voz and not self.bib.arquivo_sem_voz(item.video_id)

    def proximo(self) -> Item | None:
        return next((i for i in self.itens if not self.esperando_voz(i)), None)

    def bloqueados(self) -> list[Item]:
        """Quem está antes do próximo pronto, esperando a IA."""
        out = []
        for i in self.itens:
            if not self.esperando_voz(i):
                break
            out.append(i)
        return out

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
        self.bib.lembrar_sem_voz(item.video_id, item.sem_voz)
        self.bib.lembrar_filtro_voz(item.video_id, item.filtro_voz)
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

    def limpar(self) -> list[Item]:
        """Tira todas as músicas da fila (a que está tocando continua). Devolve o que saiu, pro Desfazer."""
        tirados = list(self.itens)
        if not tirados:
            return []
        self.itens = []
        self._cancelados.update(i.id for i in tirados)
        self.salvar()
        self.mudou.emit()
        return tirados

    def restaurar(self, itens: list[Item]) -> None:
        """Desfazer do limpar: as músicas voltam na frente de quem entrou depois, na mesma ordem."""
        ids = {i.id for i in self.itens}
        voltam = [i for i in itens if i.id not in ids]
        for it in voltam:
            self._cancelados.discard(it.id)
        self.itens = voltam + self.itens
        self.salvar()
        self.mudou.emit()
        for it in voltam:
            if it.estado == "baixando":            # o download foi cancelado no limpar: começa de novo
                self._garantir_download(it)
        for vid in {it.video_id for it in voltam if it.estado == "separando"}:
            self._marcar_pronto(vid)               # a IA também parou: volta a separar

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
        if "titulo" in campos or "canal" in campos:
            self.bib.renomear(it.video_id, it.titulo, it.canal)
            for outro in self.itens:            # quem espera a mesma música ganha o nome novo (vale pra biblioteca)
                if outro is not it and outro.video_id == it.video_id:
                    outro.titulo, outro.canal = it.titulo, it.canal
        if "filtro_voz" in campos:
            self.bib.lembrar_filtro_voz(it.video_id, it.filtro_voz)
        if "sem_voz" in campos:
            self.bib.lembrar_sem_voz(it.video_id, it.sem_voz)
            if it is not self.atual:
                if it.estado in ("separando", "erro") and not self.esperando_voz(it)                         and self.bib.arquivo(it.video_id):
                    it.estado, it.progresso, it.erro = "pronto", 1.0, ""   # desistiu: a IA para sozinha
                elif it.estado == "pronto":
                    self._marcar_pronto(it.video_id)                    # pediu agora: vai pra IA
        self.salvar()
        self.item_mudou.emit(item_id)
        self.mudou.emit()

    def renomear_musica(self, video_id: str, titulo: str, canal: str) -> int:
        """Nome novo de uma música da biblioteca: muda também em quem está esperando na fila
        (o histórico da noite fica como estava). Devolve quantos itens mudaram."""
        n = 0
        for it in self.itens:
            if it.video_id == video_id and (it.titulo, it.canal) != (titulo, canal):
                it.titulo, it.canal = titulo, canal
                n += 1
        if n:
            self.salvar()
            self.mudou.emit()
        return n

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
            self.mudou.emit()

    # ------------------------------------------------------------ vez de cantar
    def tirar_proximo(self, item_id: str | None = None) -> Item | None:
        """Tira quem foi chamado (ou o próximo pronto) da fila e vira o atual (vai pro histórico)."""
        it = next((i for i in self.itens if i.id == item_id), None) if item_id else None
        it = it or self.proximo()
        if not it:
            return None
        self.itens.remove(it)
        self.atual = it
        self.historico.append({
            "hora": datetime.now().strftime("%H:%M"), "participante": self.atual.participante,
            "titulo": self.atual.titulo, "video_id": self.atual.video_id, "tom": self.atual.tom,
            "sem_voz": self.atual.sem_voz, "filtro_voz": self.atual.filtro_voz,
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

    def sem_voz_de(self, item: Item) -> Path | None:
        return self.bib.arquivo_sem_voz(item.video_id)

    # ------------------------------------------------------------ histórico
    def exportar_historico(self, destino: Path) -> None:
        if destino.suffix.lower() == ".csv":
            with open(destino, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f, delimiter=";")
                w.writerow(["hora", "participante", "musica", "tom", "link"])
                for h in self.historico:
                    w.writerow([h["hora"], h["participante"], h["titulo"], h.get("tom", 0),
                                "" if importar.importado(h["video_id"]) else ytdlp.url_video(h["video_id"])])
        else:
            linhas = [f"🎤 FurArte Karaokê — {datetime.now():%d/%m/%Y}", ""]
            for n, h in enumerate(self.historico, 1):
                linhas.append(f"{n}. {h['participante']} — {h['titulo']}")
            destino.write_text("\n".join(linhas) + "\n", encoding="utf-8")

    def limpar_historico(self) -> list[dict]:
        antigo, self.historico = self.historico, []
        self._salvar_hist()
        self.historico_mudou.emit()
        return antigo

    def restaurar_historico(self, antigo: list[dict]) -> None:
        self.historico = antigo + self.historico
        self._salvar_hist()
        self.historico_mudou.emit()

    # ------------------------------------------------------------ downloads
    def _garantir_download(self, item: Item) -> None:
        if self.bib.arquivo(item.video_id):
            self._marcar_pronto(item.video_id)
            return
        if importar.importado(item.video_id):      # arquivo importado que sumiu da pasta
            item.estado, item.erro = "erro", t("import_sumiu")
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
                if any(i.sem_voz for i in self._outros_com_video(item.video_id)):
                    self.bib.lembrar_sem_voz(item.video_id, True)
                elif any(i.filtro_voz for i in self._outros_com_video(item.video_id)):
                    self.bib.lembrar_filtro_voz(item.video_id, True)
                self._marcar_pronto(item.video_id)
            except ytdlp.Cancelado:
                pass
            except Exception as e:  # noqa: BLE001
                for it in self._outros_com_video(item.video_id):
                    it.estado, it.erro = "erro", str(e)[:200]
                    self.item_mudou.emit(it.id)

    def _marcar_pronto(self, video_id: str) -> None:
        """O vídeo está baixado: fica pronto quem não pediu sem voz (ou já tem); o resto vai pra IA."""
        precisa_ia = False
        for it in self._outros_com_video(video_id):
            if it is not self.atual and self.esperando_voz(it):
                precisa_ia = True
                if it.estado != "separando":
                    it.estado, it.progresso, it.erro = "separando", 0.0, ""
                    self.item_mudou.emit(it.id)
            elif it.estado != "pronto":
                it.estado, it.progresso = "pronto", 1.0
                self.item_mudou.emit(it.id)
        if precisa_ia and video_id not in self._separando:
            self._separando.add(video_id)
            threading.Thread(target=self._separar, args=(video_id,), daemon=True).start()
        self.salvar()

    def _querem_sem_voz(self, video_id: str) -> list[Item]:
        return [i for i in self.itens if i.video_id == video_id and i.sem_voz]

    def _separar(self, video_id: str) -> None:
        try:
            with self._sep_lock:
                if not self._querem_sem_voz(video_id) or self.bib.arquivo_sem_voz(video_id):
                    self._separando.discard(video_id)
                    self._marcar_pronto(video_id)
                    return
                video = self.bib.arquivo(video_id)
                if not video:
                    raise RuntimeError("o vídeo não está mais na biblioteca")
                if not separacao.disponivel():
                    raise RuntimeError("a remoção de voz não veio nesta versão do app")

                def prog(f: float) -> None:
                    for it in self._querem_sem_voz(video_id):
                        if it.estado == "separando":
                            it.progresso = f
                            self.item_mudou.emit(it.id)

                destino = self.bib.destino_sem_voz(video_id)
                separacao.separar_arquivo(video, destino, prog,
                                          cancelado=lambda: not self._querem_sem_voz(video_id))
                ganho = ytdlp.medir_ganho(destino)
                self.bib.registrar_sem_voz(video_id, destino, ganho)
                self._separando.discard(video_id)
                self._marcar_pronto(video_id)
                self.mudou.emit()          # o próximo da vez pode ter mudado
        except separacao.Cancelado:
            self._separando.discard(video_id)
        except Exception as e:  # noqa: BLE001
            self._separando.discard(video_id)
            for it in self._querem_sem_voz(video_id):
                it.estado, it.erro = "erro", ("IA: " + str(e))[:200]
                self.item_mudou.emit(it.id)
            self.mudou.emit()
