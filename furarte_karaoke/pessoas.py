"""Cadastro de pessoas: quem já cantou fica salvo entre as noites (pessoas.json)."""
from __future__ import annotations

import json
import time

from PySide6.QtCore import QObject, Signal

from . import caminhos


def chave(nome: str) -> str:
    return " ".join(nome.split()).casefold()


class Pessoas(QObject):
    mudou = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._arq = caminhos.pasta_dados() / "pessoas.json"
        try:
            self.todas: dict[str, dict] = json.loads(self._arq.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.todas = {}
            self._importar_historico()

    def _importar_historico(self) -> None:
        """Primeira vez: cadastra quem aparece nos históricos das noites anteriores."""
        try:
            arqs = sorted(caminhos.pasta_historico().glob("*.json"))
        except OSError:
            arqs = []
        for arq in arqs:
            try:
                noite = json.loads(arq.read_text(encoding="utf-8"))
                quando = time.mktime(time.strptime(arq.stem, "%Y-%m-%d"))
            except (OSError, ValueError):
                continue
            for h in noite:
                if isinstance(h, dict) and h.get("participante", "").strip():
                    p = self._garantir(h["participante"], quando)
                    p["vezes"] += 1
                    p["ultima_musica"] = h.get("titulo", "")
        if self.todas:
            self._salvar()

    def _salvar(self) -> None:
        tmp = self._arq.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.todas, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self._arq)

    def _garantir(self, nome: str, quando: float | None = None) -> dict:
        nome = " ".join(nome.split())
        k = chave(nome)
        quando = quando or time.time()
        p = self.todas.get(k)
        if p is None:
            p = self.todas[k] = {"nome": nome, "vezes": 0, "criado": quando, "ultima": quando, "ultima_musica": ""}
        else:
            p["ultima"] = max(p.get("ultima", 0), quando)
        return p

    # ------------------------------------------------------------ consulta
    def existe(self, nome: str) -> bool:
        return chave(nome) in self.todas

    def nome_oficial(self, nome: str) -> str:
        """Devolve o nome como foi cadastrado ("bjorn rex" → "Bjorn Rex")."""
        p = self.todas.get(chave(nome))
        return p["nome"] if p else " ".join(nome.split())

    def lista(self) -> list[dict]:
        """Mais recentes primeiro."""
        return sorted(self.todas.values(), key=lambda p: -p.get("ultima", 0))

    # ------------------------------------------------------------ mudanças
    def cadastrar(self, nome: str) -> str:
        if not nome.strip():
            return ""
        p = self._garantir(nome)
        self._salvar()
        self.mudou.emit()
        return p["nome"]

    def cantou(self, nome: str, musica: str) -> None:
        if not nome.strip():
            return
        p = self._garantir(nome)
        p["vezes"] = p.get("vezes", 0) + 1
        p["ultima_musica"] = musica
        self._salvar()
        self.mudou.emit()

    def renomear(self, antigo: str, novo: str) -> str:
        novo = " ".join(novo.split())
        ka, kn = chave(antigo), chave(novo)
        p = self.todas.pop(ka, None)
        if not novo or p is None:
            if p is not None:
                self.todas[ka] = p
            return antigo
        if kn in self.todas and kn != ka:          # juntou com alguém que já existia
            q = self.todas[kn]
            q["vezes"] = q.get("vezes", 0) + p.get("vezes", 0)
            if p.get("ultima", 0) > q.get("ultima", 0):
                q["ultima"], q["ultima_musica"] = p["ultima"], p.get("ultima_musica", "")
            q["nome"] = novo
        else:
            p["nome"] = novo
            self.todas[kn] = p
        self._salvar()
        self.mudou.emit()
        return novo

    def remover(self, nome: str) -> None:
        if self.todas.pop(chave(nome), None) is not None:
            self._salvar()
            self.mudou.emit()
