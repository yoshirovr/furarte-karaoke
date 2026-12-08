"""Letra na TV das músicas importadas.

- Só áudio: tela escura lisa com a letra (sincronizada: linha da vez em destaque e a próxima embaixo;
  texto simples: rola devagar até o fim da música).
- Vídeo com "letra por cima": faixa escura embaixo do vídeo com a linha da vez e a próxima.
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter

from . import arte
from . import letra as L

FUNDO = QColor("#0B0A18")
BRANCA = QColor("#FFFFFF")
PROXIMA = QColor("#B9BEF2")
TITULO = QColor(255, 255, 255, 120)
PAUSA = "♪"


class Letra:
    """A letra já lida, com o tempo de cada linha (texto simples ganha tempos espalhados pela música)."""

    def __init__(self, texto: str) -> None:
        self.sinc, self.linhas = L.analisar(texto)
        self._tempos: list[tuple[float, str]] | None = None
        self._dur = -1.0

    @property
    def sincronizada(self) -> bool:
        return self.sinc is not None

    def vazia(self) -> bool:
        return not any(x.strip() for x in self.linhas)

    def tempos(self, dur: float) -> list[tuple[float, str]]:
        if self.sinc is not None:
            return self.sinc
        if self._tempos is None or abs(dur - self._dur) > 0.5:
            cheias = [x for x in self.linhas if x.strip()]
            ini, fim = dur * 0.06, dur * 0.92
            passo = (fim - ini) / max(1, len(cheias))
            self._tempos = [(ini + i * passo, x) for i, x in enumerate(cheias)]
            self._dur = dur
        return self._tempos

    def atual_e_proxima(self, t: float, dur: float) -> tuple[int, str, str]:
        tp = self.tempos(dur)
        i = L.linha_em(tp, t)
        atual = tp[i][1].strip() if i >= 0 else ""
        prox = next((x.strip() for _, x in tp[i + 1:] if x.strip()), "")
        return i, atual or PAUSA, prox


def _fonte(px: float, negrito: bool = True) -> QFont:
    f = QFont(arte.fonte_ui())
    f.setPixelSize(max(6, int(px)))
    f.setBold(negrito)
    return f


def _linha(p: QPainter, texto: str, cx: float, cy: float, largura: float, px: float, cor: QColor,
           negrito: bool = True) -> None:
    """Uma linha centralizada: diminui até 72% pra caber; se ainda não couber, quebra em 2 linhas."""
    tam = px
    while tam > px * 0.72 and QFontMetricsF(_fonte(tam, negrito)).horizontalAdvance(texto) > largura:
        tam *= 0.95
    f = _fonte(tam, negrito)
    p.setFont(f)
    p.setPen(cor)
    alt = QFontMetricsF(f).height()
    if QFontMetricsF(f).horizontalAdvance(texto) <= largura:
        p.drawText(QRectF(cx - largura / 2, cy - alt / 2, largura, alt), Qt.AlignCenter, texto)
    else:
        p.drawText(QRectF(cx - largura / 2, cy - alt, largura, alt * 2.1), Qt.AlignCenter | Qt.TextWordWrap, texto)


def _suave(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def desenhar_tela(p: QPainter, r: QRectF, letra: Letra | None, t: float, dur: float, titulo: str,
                  artista: str) -> None:
    """Tela escura das músicas só de áudio. r = área livre (sem o painel dos próximos)."""
    p.fillRect(r, FUNDO)
    W, H = r.width(), r.height()
    cx = r.center().x()
    larg = W * 0.86
    cab = titulo + (f" — {artista}" if artista else "")
    if letra is None or letra.vazia():          # sem letra: o nome da música grande
        _linha(p, "♪", cx, r.top() + H * 0.34, larg, H * 0.16, QColor(255, 255, 255, 170), False)
        _linha(p, titulo, cx, r.top() + H * 0.56, larg, H * 0.085, BRANCA)
        if artista:
            _linha(p, artista, cx, r.top() + H * 0.67, larg, H * 0.05, PROXIMA, False)
        return
    _corpo(p, r, letra, t, dur, cx, larg)
    g = QLinearGradient(0, r.top() + H * 0.70, 0, r.top() + H * 0.86)   # embaixo fica o "Cantando agora"
    g.setColorAt(0, QColor(FUNDO.red(), FUNDO.green(), FUNDO.blue(), 0))
    g.setColorAt(1, FUNDO)
    p.fillRect(QRectF(r.left(), r.top() + H * 0.70, W, H * 0.30), g)
    g = QLinearGradient(0, r.top(), 0, r.top() + H * 0.16)    # título em cima, a letra some por baixo dele
    g.setColorAt(0, FUNDO)
    g.setColorAt(0.6, FUNDO)
    g.setColorAt(1, QColor(FUNDO.red(), FUNDO.green(), FUNDO.blue(), 0))
    p.fillRect(QRectF(r.left(), r.top(), W, H * 0.16), g)
    _linha(p, "♪ " + cab, cx, r.top() + H * 0.06, larg, H * 0.032, TITULO, False)


def _corpo(p: QPainter, r: QRectF, letra: Letra, t: float, dur: float, cx: float, larg: float) -> None:
    H = r.height()
    cy = r.top() + H * 0.44                    # um pouco acima do meio: embaixo fica o "Cantando agora"
    if letra.sincronizada:
        tp = letra.tempos(dur)
        i = L.linha_em(tp, t)
        t_i = tp[i][0] if i >= 0 else 0.0
        sobe = 1.0 - _suave((t - t_i) / 0.35) if i >= 0 else 0.0   # a linha nova entra subindo
        gap = H * 0.15
        for k in range(-2, 4):
            j = i + k
            if j < -1 or j >= len(tp):
                continue
            txt = (tp[j][1].strip() if j >= 0 else "") or PAUSA
            y = cy + (k + sobe) * gap
            if k == 0:
                _linha(p, txt, cx, y, larg, H * 0.085, BRANCA)
            elif k == 1:
                _linha(p, txt, cx, y, larg, H * 0.06, PROXIMA)
            else:
                c = QColor(PROXIMA if k > 0 else BRANCA)
                c.setAlpha(70 if abs(k) == 1 else 38)
                _linha(p, txt, cx, y, larg, H * 0.05, c, False)
        return
    # texto simples: a coluna inteira rola devagar; a linha do meio fica em destaque
    linhas = letra.linhas
    n = len(linhas)
    gap = H * 0.09
    ini, fim = dur * 0.04, dur * 0.94
    prog = (t - ini) / (fim - ini) if fim > ini else 0.0
    centro = max(0.0, min(1.0, prog)) * max(0, n - 1)
    primeira = max(0, int(centro - H / gap / 2) - 1)
    ultima = min(n, int(centro + H / gap / 2) + 2)
    for j in range(primeira, ultima):
        txt = linhas[j].strip()
        if not txt:
            continue
        dist = abs(j - centro)
        y = cy + (j - centro) * gap
        if dist < 0.5:
            _linha(p, txt, cx, y, larg, H * 0.064, BRANCA)
        else:
            c = QColor(PROXIMA)
            c.setAlpha(int(max(30, 190 - dist * 38)))
            _linha(p, txt, cx, y, larg, H * 0.052, c, False)


def altura_faixa(H: int) -> int:
    return int(H * 0.2)


def faixa(atual: str, prox: str, W: int, H: int) -> QImage:
    """Faixa escura translúcida pra ir por cima do vídeo (overlay do mpv)."""
    h = altura_faixa(H)
    img = QImage(max(1, int(W)), max(1, h), QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
    p.fillRect(QRectF(0, 0, W, h), QColor(8, 6, 20, 175))
    larg = W * 0.9
    _linha(p, atual, W / 2, h * 0.38, larg, H * 0.064, BRANCA)
    if prox:
        _linha(p, prox, W / 2, h * 0.78, larg, H * 0.042, PROXIMA, False)
    p.end()
    return img
