"""Ícones do estado do computador no cabeçalho azul: baterias, som e Wi-Fi (só mostram, não mexem em nada).

A leitura (sistema.ler) roda numa thread a cada poucos segundos; a tela só desenha o que chegou.
O que o computador não tem fica escondido.
"""
from __future__ import annotations

import threading

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QHBoxLayout, QWidget

from . import config, sistema
from .textos import t

BRANCO = QColor(255, 255, 255)
VERMELHO = QColor("#FF4A3D")
SOMBRA = QColor(10, 30, 90, 170)
APAGADO = QColor(255, 255, 255, 80)
INTERVALO = 5.0          # segundos entre leituras


def _texto(p: QPainter, x: float, y_base: float, txt: str, cor: QColor) -> float:
    """Texto branco com sombra (legível em cima do céu do cabeçalho). Devolve a largura."""
    fm = p.fontMetrics()
    p.setPen(SOMBRA)
    p.drawText(QPointF(x + 1, y_base + 1), txt)
    p.setPen(cor)
    p.drawText(QPointF(x, y_base), txt)
    return fm.horizontalAdvance(txt)


class Icone(QWidget):
    """Um ícone desenhado (sem depender de fonte de emoji). tipo: bateria | som | wifi."""

    def __init__(self, tipo: str) -> None:
        super().__init__()
        self.tipo = tipo
        self.dado = None
        self.alerta = False
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedHeight(30)

    def _fonte(self) -> QFont:
        f = QFont(self.font())
        f.setPointSizeF(9)
        f.setBold(True)
        return f

    def definir(self, dado, alerta: bool, dica: str) -> None:
        self.dado, self.alerta = dado, alerta
        self.setToolTip(dica)
        self.setFixedWidth(self._largura())
        self.update()

    def _largura(self) -> int:
        fm = QFontMetrics(self._fonte())
        if self.tipo == "bateria":
            return 26 + fm.horizontalAdvance(f"{self.dado.pct}%") + 14
        if self.tipo == "som":
            return 22 + (fm.horizontalAdvance(f"{self.dado.volume}%") + 4 if not self._mudo() else 0)
        return 24

    def _mudo(self) -> bool:
        return bool(self.dado and (self.dado.mudo or self.dado.volume <= 0))

    def sizeHint(self) -> QSize:
        return QSize(self._largura() if self.dado else 24, 30)

    def paintEvent(self, _e) -> None:
        if self.dado is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(self._fonte())
        cy = self.height() / 2
        if self.tipo == "bateria":
            self._bateria(p, cy)
        elif self.tipo == "som":
            self._som(p, cy)
        else:
            self._wifi(p, cy)
        p.end()

    def _bateria(self, p: QPainter, cy: float) -> None:
        b = self.dado
        cor = VERMELHO if self.alerta else BRANCO
        corpo = QRectF(2, cy - 6, 20, 12)
        p.setPen(QPen(SOMBRA, 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(corpo.translated(1, 1), 2, 2)
        p.setPen(QPen(cor, 1.6))
        p.drawRoundedRect(corpo, 2, 2)
        p.setPen(Qt.NoPen)
        p.setBrush(cor)
        p.drawRect(QRectF(22.5, cy - 3, 2, 6))
        w = max(1.0, 16 * b.pct / 100)
        p.drawRect(QRectF(4, cy - 4, w, 8))
        x = 28 + _texto(p, 28, cy + 4.5, f"{b.pct}%", cor)
        simbolo = {"carregando": "⚡", "descarregando": "↓", "parada": "⏸"}.get(b.estado, "")
        if simbolo == "⚡":       # raio desenhado (a fonte pode não ter)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#FFE04A"))
            p.drawPolygon(QPolygonF([QPointF(x + 7, cy - 8), QPointF(x + 2, cy + 1), QPointF(x + 6, cy + 1),
                                     QPointF(x + 4, cy + 8), QPointF(x + 10, cy - 2), QPointF(x + 6, cy - 2)]))
        elif simbolo == "↓":
            p.setPen(QPen(cor, 1.8))
            p.drawLine(QPointF(x + 6, cy - 6), QPointF(x + 6, cy + 5))
            p.drawLine(QPointF(x + 2.5, cy + 1.5), QPointF(x + 6, cy + 5))
            p.drawLine(QPointF(x + 9.5, cy + 1.5), QPointF(x + 6, cy + 5))
        elif simbolo == "⏸":
            p.setPen(Qt.NoPen)
            p.setBrush(cor)
            p.drawRect(QRectF(x + 3, cy - 5, 2.5, 10))
            p.drawRect(QRectF(x + 7.5, cy - 5, 2.5, 10))

    def _som(self, p: QPainter, cy: float) -> None:
        mudo = self._mudo()
        cor = VERMELHO if mudo else BRANCO
        alto = QPolygonF([QPointF(2, cy - 3), QPointF(6, cy - 3), QPointF(11, cy - 8), QPointF(11, cy + 8),
                          QPointF(6, cy + 3), QPointF(2, cy + 3)])
        p.setPen(Qt.NoPen)
        p.setBrush(SOMBRA)
        p.drawPolygon(alto.translated(1, 1))
        p.setBrush(cor)
        p.drawPolygon(alto)
        p.setBrush(Qt.NoBrush)
        if mudo:
            p.setPen(QPen(cor, 2))
            p.drawLine(QPointF(13, cy - 4), QPointF(20, cy + 4))
            p.drawLine(QPointF(20, cy - 4), QPointF(13, cy + 4))
            return
        p.setPen(QPen(cor, 1.6))
        for i, r in enumerate((4.0, 7.5)):
            if self.dado.volume < 34 and i == 1:
                break
            path = QPainterPath()
            path.arcMoveTo(QRectF(9 - r, cy - r, 2 * r, 2 * r), -45)
            path.arcTo(QRectF(9 - r, cy - r, 2 * r, 2 * r), -45, 90)
            p.drawPath(path)
        _texto(p, 21, cy + 4.5, f"{self.dado.volume}%", cor)

    def _wifi(self, p: QPainter, cy: float) -> None:
        w = self.dado
        n = sistema.barras(w.sinal) if w.conectado else 0
        p.setPen(Qt.NoPen)
        for i in range(4):
            h = 4 + i * 3.5
            r = QRectF(3 + i * 5, cy + 7 - h, 3.5, h)
            p.setBrush(SOMBRA)
            p.drawRect(r.translated(1, 1))
            p.setBrush(BRANCO if i < n else APAGADO)
            p.drawRect(r)
        if not w.conectado:
            p.setPen(QPen(VERMELHO, 1.8))
            p.drawLine(QPointF(15, cy - 8), QPointF(21, cy - 2))
            p.drawLine(QPointF(21, cy - 8), QPointF(15, cy - 2))


class PainelSistema(QWidget):
    """Baterias + som + Wi-Fi, lado a lado. Some o que não existe no computador."""
    _chegou = Signal(object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.h = QHBoxLayout(self)
        self.h.setContentsMargins(0, 0, 10, 0)
        self.h.setSpacing(8)
        self.baterias: list[Icone] = []
        self.som = Icone("som")
        self.wifi = Icone("wifi")
        self.som.hide()
        self.wifi.hide()
        self.h.addWidget(self.som)
        self.h.addWidget(self.wifi)
        self.estado: sistema.Estado | None = None
        self._chegou.connect(self._mostrar)
        self._acordar = threading.Event()
        self._parar = threading.Event()
        self.hide()
        threading.Thread(target=self._laco, daemon=True, name="estado-pc").start()

    def atualizar_agora(self) -> None:
        self._acordar.set()

    def parar(self) -> None:
        self._parar.set()
        self._acordar.set()

    def _laco(self) -> None:
        while not self._parar.is_set():
            try:
                e = sistema.ler(str(config.get("audio_device") or "auto"))
            except Exception:  # noqa: BLE001
                e = sistema.Estado()
            if self._parar.is_set():
                return
            try:
                self._chegou.emit(e)
            except RuntimeError:       # a janela já foi embora
                return
            self._acordar.wait(INTERVALO)
            self._acordar.clear()

    def _mostrar(self, e: sistema.Estado) -> None:
        self.estado = e
        # baterias: uma por bateria
        while len(self.baterias) < len(e.baterias):
            ic = Icone("bateria")
            self.h.insertWidget(len(self.baterias), ic)
            self.baterias.append(ic)
        while len(self.baterias) > len(e.baterias):
            ic = self.baterias.pop()
            ic.setParent(None)
            ic.deleteLater()
        varias = len(e.baterias) > 1
        for i, (ic, b) in enumerate(zip(self.baterias, e.baterias), 1):
            estado = t("bat_" + b.estado) if b.estado else ""
            nome = t("bat_nome_n", n=i) if varias or b.nome else t("bat_nome")
            if b.nome:
                nome += f" ({b.nome})"
            dica = f"{nome}: {b.pct}%" + (f", {estado}" if estado else "")
            alerta = b.estado == "descarregando" and b.pct < 15
            if alerta:
                dica += "\n⚠ " + t("bat_fraca")
            ic.definir(b, alerta, dica)
            ic.show()
        # som
        if e.som:
            s = e.som
            mudo = s.mudo or s.volume <= 0
            dica = f"{t('som_saida')}: {s.dispositivo}\n{t('som_volume')}: {s.volume}% · " \
                   + (t("som_mudo") if s.mudo else t("som_zero") if s.volume <= 0 else t("som_com"))
            if mudo:
                dica += "\n⚠ " + t("som_alerta")
            self.som.definir(s, mudo, dica)
            self.som.show()
        else:
            self.som.hide()
        # Wi-Fi
        if e.wifi:
            w = e.wifi
            if w.conectado:
                rede = w.rede or t("wifi_rede")
                dica = f"{rede} ({t('wifi_conectado')}) · {t('wifi_sinal')} {w.sinal}% ({t(sistema.qualidade(w.sinal))})"
            else:
                dica = t("wifi_nao")
            self.wifi.definir(w, not w.conectado, dica)
            self.wifi.show()
        else:
            self.wifi.hide()
        self.setVisible(bool(e.baterias or e.som or e.wifi))
