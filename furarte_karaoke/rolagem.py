"""Rolagem das listas: por pixel e na velocidade escolhida nas Configurações.

Sem isso o Qt rola 3 linhas inteiras por giro da rodinha (nas listas com miniatura eram 3 músicas de uma vez).
O filtro fica no viewport de cada lista (nunca no app inteiro: filtro no app derrubava o Linux na v0.1.7).
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QAbstractItemView

from . import config

# quanto anda cada giro da rodinha, em "linhas" da lista (a altura da primeira linha)
VELOCIDADES: dict[str, float] = {"bem_devagar": 0.25, "devagar": 0.5, "normal": 1.0, "rapida": 2.0}
PADRAO = "devagar"


def fator() -> float:
    return VELOCIDADES.get(str(config.get("rolagem") or PADRAO), VELOCIDADES[PADRAO])


def _altura_linha(view: QAbstractItemView) -> int:
    try:
        h = view.sizeHintForRow(0) if view.model() and view.model().rowCount() else 0
    except Exception:  # noqa: BLE001
        h = 0
    return max(24, min(160, h or 60))


class _Rodinha(QObject):
    def __init__(self, view: QAbstractItemView) -> None:
        super().__init__(view)
        self.view = view
        self._sobra = 0.0          # fração de pixel que ficou do giro anterior (touchpad manda giros pequenos)

    def passo(self, angulo_y: int, pixel_y: int = 0) -> int:
        """Quantos pixels a lista anda (positivo = pra baixo)."""
        if pixel_y:                # touchpad/Wayland que mandam pixels: só reduz na velocidade escolhida
            d = -pixel_y * min(1.0, fator() * 1.5)
        else:
            d = -angulo_y / 120.0 * _altura_linha(self.view) * fator()
        d += self._sobra
        inteiro = int(d)
        self._sobra = d - inteiro
        return inteiro

    def eventFilter(self, obj, ev) -> bool:
        if ev.type() != QEvent.Wheel or ev.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier):
            return False
        a, p = ev.angleDelta(), ev.pixelDelta()
        if abs(a.x()) > abs(a.y()) or abs(p.x()) > abs(p.y()):
            return False           # rolagem de lado: o Qt cuida
        sb = self.view.verticalScrollBar()
        if sb.maximum() <= sb.minimum():
            return False
        d = self.passo(a.y(), p.y())
        if d:
            sb.setValue(sb.value() + d)
        ev.accept()
        return True


def aplicar(view: QAbstractItemView) -> None:
    """Lista rolando por pixel e na velocidade das Configurações."""
    view.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
    view._rodinha = _Rodinha(view)   # guardado pros testes
    view.viewport().installEventFilter(view._rodinha)
