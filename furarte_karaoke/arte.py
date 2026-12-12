"""Arte da tela 2: céu animado, cartaz de 'Próximo(a)', tela de espera e as faixas por cima do vídeo.

Tudo é desenhado com QPainter, no visual dos logos da FurArte (céu azul, pata 3D, nome laranja itálico).
"""
from __future__ import annotations

import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (QBrush, QColor, QFont, QFontDatabase, QFontMetricsF, QImage, QLinearGradient,
                           QPainter, QPainterPath, QPen, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import QWidget

from . import caminhos
from .textos import t

# paleta tirada dos logos
LARANJA = QColor("#D2642F")
LARANJA_CLARO = QColor("#F08A45")
SOMBRA = QColor("#2A120A")
MARROM = QColor("#6C4031")
ROSA = QColor("#E58AD6")
VERDE = QColor("#A9D88A")
LILAS = QColor("#9A9EF0")
AMARELO = QColor("#E8DC7C")
CEU_TOPO = QColor("#1E6FD9")
CEU_BAIXO = QColor("#9CCDF5")
AZUL_XP = QColor("#0A50D0")

_fonte_marca: str | None = None
_pata: QPixmap | None = None


def fonte_marca() -> str:
    global _fonte_marca
    if _fonte_marca is None:
        fid = QFontDatabase.addApplicationFont(caminhos.recurso("RussoOne-Regular.ttf"))
        fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
        _fonte_marca = fams[0] if fams else "Arial Black"
    return _fonte_marca


def fonte_ui() -> str:
    return "Tahoma" if caminhos.WINDOWS else "DejaVu Sans"


def pata() -> QPixmap:
    global _pata
    if _pata is None:
        _pata = QPixmap(caminhos.recurso("pata.png"))
    return _pata


# ---------------------------------------------------------------- céu

def _nuvem(rng: random.Random, w: int, h: int) -> QImage:
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    base_y = h * 0.68
    for _ in range(rng.randint(9, 15)):
        r = rng.uniform(h * 0.16, h * 0.34)
        cx = rng.uniform(w * 0.2, w * 0.8)
        cy = base_y - rng.uniform(0, h * 0.3) * (1 - abs(cx - w / 2) / (w / 2)) - r * 0.2
        g = QRadialGradient(QPointF(cx, cy - r * 0.25), r)
        g.setColorAt(0.0, QColor(255, 255, 255, 235))
        g.setColorAt(0.55, QColor(250, 252, 255, 190))
        g.setColorAt(0.85, QColor(225, 238, 252, 70))
        g.setColorAt(1.0, QColor(210, 230, 250, 0))
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(cx, cy), r * 1.25, r)
    p.end()
    # desfoca um pouco (reduz e amplia) pra ficar fofinha
    pequena = img.scaled(w // 4, h // 4, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    return pequena.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


class Ceu:
    def __init__(self, semente: int = 7) -> None:
        rng = random.Random(semente)
        self.sprites = [_nuvem(rng, 640, 300) for _ in range(5)]
        self.nuvens = []
        for i in range(9):
            self.nuvens.append({
                "s": i % len(self.sprites),
                "x": rng.random(), "y": rng.uniform(0.02, 0.85),
                "esc": rng.uniform(0.45, 1.25), "vel": rng.uniform(0.006, 0.018),
                "alfa": rng.uniform(0.55, 0.95),
            })
        self.nuvens.sort(key=lambda n: n["esc"])   # as grandes (mais perto) por cima

    def desenhar(self, p: QPainter, r: QRectF, tempo: float) -> None:
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, CEU_TOPO)
        g.setColorAt(1, CEU_BAIXO)
        p.fillRect(r, g)
        esc_tela = r.width() / 1920
        for n in self.nuvens:
            img = self.sprites[n["s"]]
            w = img.width() * n["esc"] * esc_tela * 1.3
            h = img.height() * n["esc"] * esc_tela * 1.3
            faixa = r.width() + w
            x = ((n["x"] + tempo * n["vel"]) % 1.0) * faixa - w
            y = r.top() + n["y"] * r.height() - h / 2
            p.setOpacity(n["alfa"])
            p.drawImage(QRectF(x, y, w, h), img)
        p.setOpacity(1.0)


# ---------------------------------------------------------------- textos no estilo do logo

def caminho_texto(texto: str, familia: str, px: float, inclinar: float = -0.22) -> QPainterPath:
    f = QFont(familia)
    f.setPixelSize(max(1, int(px)))
    path = QPainterPath()
    path.addText(0, 0, f, texto)
    return QTransform().shear(inclinar, 0).map(path)


def ajustar_px(texto: str, familia: str, largura_max: float, px_max: float, px_min: float = 18) -> float:
    px = px_max
    while px > px_min:
        f = QFont(familia)
        f.setPixelSize(int(px))
        if QFontMetricsF(f).horizontalAdvance(texto) * 1.05 <= largura_max:
            break
        px *= 0.93
    return px


def texto_marca(p: QPainter, texto: str, centro: QPointF, px: float, largura_max: float,
                cor1: QColor = LARANJA_CLARO, cor2: QColor = LARANJA) -> float:
    """Texto laranja itálico com 'extrusão' escura, igual ao FurArte do logo. Devolve a altura."""
    px = ajustar_px(texto, fonte_marca(), largura_max, px)
    path = caminho_texto(texto, fonte_marca(), px)
    br = path.boundingRect()
    path.translate(centro.x() - br.center().x(), centro.y() - br.center().y())
    prof = max(2.0, px * 0.07)
    p.setPen(Qt.NoPen)
    p.setBrush(SOMBRA)
    passos = int(prof)
    for i in range(passos, 0, -1):
        p.drawPath(path.translated(i * 0.55, i))
    g = QLinearGradient(0, path.boundingRect().top(), 0, path.boundingRect().bottom())
    g.setColorAt(0, cor1)
    g.setColorAt(1, cor2)
    p.setBrush(g)
    p.setPen(QPen(SOMBRA, max(1.5, px * 0.025)))
    p.drawPath(path)
    return br.height()


def texto_contorno(p: QPainter, texto: str, centro: QPointF, px: float, largura_max: float,
                   cor: QColor = QColor("white"), contorno: QColor = QColor(20, 40, 90),
                   familia: str | None = None, inclinar: float = 0.0) -> None:
    familia = familia or fonte_ui()
    px = ajustar_px(texto, familia, largura_max, px)
    f = QFont(familia)
    f.setPixelSize(int(px))
    f.setBold(True)
    path = QPainterPath()
    path.addText(0, 0, f, texto)
    if inclinar:
        path = QTransform().shear(inclinar, 0).map(path)
    br = path.boundingRect()
    path.translate(centro.x() - br.center().x(), centro.y() - br.center().y())
    p.setPen(QPen(contorno, max(3.0, px * 0.12), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)
    p.setPen(Qt.NoPen)
    p.setBrush(cor)
    p.drawPath(path)


def desenhar_pata(p: QPainter, centro: QPointF, altura: float, sombra: bool = True) -> None:
    pm = pata()
    w = altura * pm.width() / pm.height()
    r = QRectF(centro.x() - w / 2, centro.y() - altura / 2, w, altura)
    if sombra:
        p.setOpacity(0.25)
        g = QRadialGradient(QPointF(centro.x(), r.bottom() + altura * 0.06), w * 0.45)
        g.setColorAt(0, QColor(0, 0, 40, 160))
        g.setColorAt(1, QColor(0, 0, 40, 0))
        p.setBrush(g)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(centro.x(), r.bottom() + altura * 0.06), w * 0.45, altura * 0.07)
        p.setOpacity(1)
    p.drawPixmap(r, pm, QRectF(pm.rect()))


def caixa_xp(p: QPainter, r: QRectF, raio: float, cor: QColor = AZUL_XP, alfa: int = 235) -> None:
    """Retângulo brilhante tipo barra de título do Windows XP."""
    g = QLinearGradient(r.topLeft(), r.bottomLeft())
    c = QColor(cor)
    claro = c.lighter(160)
    claro.setAlpha(alfa)
    meio = QColor(c)
    meio.setAlpha(alfa)
    escuro = c.darker(130)
    escuro.setAlpha(alfa)
    g.setColorAt(0.0, claro)
    g.setColorAt(0.12, meio)
    g.setColorAt(0.85, meio)
    g.setColorAt(1.0, escuro)
    p.setPen(QPen(QColor(0, 20, 80, 200), max(1.5, r.height() * 0.025)))
    p.setBrush(g)
    p.drawRoundedRect(r, raio, raio)
    brilho = QRectF(r.left() + raio * 0.6, r.top() + r.height() * 0.06, r.width() - raio * 1.2, r.height() * 0.38)
    gb = QLinearGradient(brilho.topLeft(), brilho.bottomLeft())
    gb.setColorAt(0, QColor(255, 255, 255, 120))
    gb.setColorAt(1, QColor(255, 255, 255, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(gb)
    p.drawRoundedRect(brilho, raio * 0.7, raio * 0.7)


# ---------------------------------------------------------------- tela da arte (espera / próximo)

class ArteTela(QWidget):
    """Página da tela 2 que mostra a espera ou o cartaz do próximo participante."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.ceu = Ceu()
        self.modo = "espera"
        self.nome = ""
        self.musica = ""
        self.artista = ""
        self.fila_txt: list[str] = []
        self.contagem = 0             # "começa em N" no cartaz do próximo (0 = sem contagem)
        self._t0 = time.monotonic()
        self._entrou = time.monotonic()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.update)
        self._timer.start(33)

    def mostrar_espera(self) -> None:
        self.modo = "espera"
        self._entrou = time.monotonic()
        self.update()

    def mostrar_proximo(self, nome: str, musica: str, artista: str = "") -> None:
        self.modo, self.nome, self.musica, self.artista = "proximo", nome, musica, artista
        self._entrou = time.monotonic()
        self.update()

    def pausar_animacao(self, pausar: bool) -> None:
        if pausar:
            self._timer.stop()
        elif not self._timer.isActive():
            self._timer.start(33)

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        desenhar_cena(p, QRectF(self.rect()), self.modo, self.nome, self.musica,
                      time.monotonic() - self._t0, time.monotonic() - self._entrou, self.ceu, self.contagem, self.artista)
        p.end()


def desenhar_cena(p: QPainter, r: QRectF, modo: str, nome: str, musica: str,
                  tempo: float, desde: float, ceu: Ceu, contagem: int = 0, artista: str = "") -> None:
    ceu.desenhar(p, r, tempo)
    W, H = r.width(), r.height()
    bob = math.sin(tempo * 1.6) * H * 0.012
    if modo == "proximo":
        # entrada: a pata cai e o nome 'pula'
        k = min(1.0, desde / 0.6)
        pop = 1 + 0.18 * math.sin(min(1.0, desde / 0.45) * math.pi) if desde < 0.45 else 1.0
        desenhar_pata(p, QPointF(W / 2, H * 0.22 + bob - (1 - k) * H * 0.4), H * 0.26)
        texto_contorno(p, t("arte_proximo").upper(), QPointF(W / 2, H * 0.42), H * 0.055, W * 0.8,
                       familia=fonte_marca(), inclinar=-0.18)
        p.save()
        p.translate(W / 2, H * 0.57)
        p.scale(pop, pop)
        texto_marca(p, nome, QPointF(0, 0), H * 0.19, W * 0.9)
        p.restore()
        if musica and artista:      # música e, numa linha menor embaixo, o artista
            texto_contorno(p, "♪ " + musica, QPointF(W / 2, H * 0.715), H * 0.056, W * 0.86)
            texto_contorno(p, artista, QPointF(W / 2, H * 0.778), H * 0.042, W * 0.8, cor=QColor("#FFE9A8"))
        elif musica:
            texto_contorno(p, "♪ " + musica, QPointF(W / 2, H * 0.74), H * 0.06, W * 0.86)
        # faixa XP piscando devagar no rodapé
        txt = t("arte_microfone")
        if contagem > 0:
            txt += "   ·   " + t("arte_comeca_em", n=contagem)
        fr = QRectF(W * (0.3 if contagem <= 0 else 0.2), H * 0.84, W * (0.4 if contagem <= 0 else 0.6), H * 0.085)
        brilho = 0.5 + 0.5 * math.sin(tempo * 3.2)
        caixa_xp(p, fr, fr.height() * 0.45, QColor("#2E9E3E").lighter(100 + int(18 * brilho)))
        texto_contorno(p, txt, fr.center(), fr.height() * 0.5, fr.width() * 0.9,
                       contorno=QColor(10, 60, 20))
    else:
        desenhar_pata(p, QPointF(W / 2, H * 0.34 + bob), H * 0.38)
        texto_marca(p, "FurArte Karaokê", QPointF(W / 2, H * 0.64), H * 0.13, W * 0.85)
        alfa = 0.8 + 0.2 * math.sin(tempo * 2.4)
        p.setOpacity(alfa)
        texto_contorno(p, t("arte_peca"), QPointF(W / 2, H * 0.80), H * 0.065, W * 0.8)
        p.setOpacity(1)


# ---------------------------------------------------------------- faixas por cima do vídeo (viram overlay do mpv)

def _img(w: int, h: int) -> tuple[QImage, QPainter]:
    img = QImage(max(1, int(w)), max(1, int(h)), QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
    return img, p


def faixa_cantando(nome: str, musica: str, W: int, H: int) -> QImage:
    """Faixa de baixo: pata + 'Cantando: NOME' + música."""
    w, h = W * 0.42, H * 0.17
    img, p = _img(w, h)
    caixa = QRectF(h * 0.35, h * 0.12, w - h * 0.4, h * 0.8)
    caixa_xp(p, caixa, caixa.height() * 0.3)
    desenhar_pata(p, QPointF(h * 0.42, h * 0.5), h * 0.82, sombra=False)
    x0 = h * 0.9
    largura = w - x0 - h * 0.2
    texto_contorno(p, t("overlay_cantando"), QPointF(x0 + largura / 2, h * 0.27), h * 0.17, largura,
                   cor=QColor("#FFE9A8"), contorno=QColor(0, 20, 80))
    texto_marca(p, nome, QPointF(x0 + largura / 2, h * 0.52), h * 0.32, largura)
    if musica:
        texto_contorno(p, "♪ " + musica, QPointF(x0 + largura / 2, h * 0.77), h * 0.15, largura)
    p.end()
    return img


def faixa_proximo(nome: str, musica: str, W: int, H: int) -> QImage:
    w, h = W * 0.3, H * 0.1
    img, p = _img(w, h)
    caixa = QRectF(2, 2, w - 4, h - 4)
    caixa_xp(p, caixa, caixa.height() * 0.3, QColor("#2E9E3E"))
    texto_contorno(p, t("overlay_proximo") + " " + nome, QPointF(w / 2, h * 0.36), h * 0.27, w * 0.9,
                   contorno=QColor(10, 60, 20))
    if musica:
        texto_contorno(p, "♪ " + musica, QPointF(w / 2, h * 0.7), h * 0.18, w * 0.9, contorno=QColor(10, 60, 20))
    p.end()
    return img


def faixa_tom(tom: int, W: int, H: int) -> QImage:
    s = H * 0.14
    img, p = _img(s * 1.9, s)
    caixa = QRectF(2, 2, s * 1.9 - 4, s - 4)
    caixa_xp(p, caixa, s * 0.25, QColor("#B04FA0"))
    txt = ("♯ +" if tom > 0 else "♭ " if tom < 0 else "♮ ") + (str(tom) if tom else t("tom_original"))
    texto_contorno(p, txt, caixa.center(), s * 0.42, caixa.width() * 0.85, contorno=QColor(60, 0, 50))
    p.end()
    return img


def marca_dagua(W: int, H: int) -> QImage:
    h = H * 0.085
    pm = pata()
    w = h * pm.width() / pm.height()
    img, p = _img(w, h)
    p.setOpacity(0.55)
    p.drawPixmap(QRectF(0, 0, w, h), pm, QRectF(pm.rect()))
    p.end()
    return img


def largura_painel(W: int, H: int) -> int:
    """Largura da coluna dos próximos (o vídeo encolhe pra caber do lado)."""
    return int(min(W * 0.25, H * 0.46))


def _texto_cabe(p: QPainter, texto: str, r: QRectF, px: float, cor: QColor, negrito: bool = True,
                alinhar=Qt.AlignLeft | Qt.AlignVCenter) -> None:
    """Texto simples numa linha: diminui um pouco e, se ainda não couber, corta com '…'."""
    px = ajustar_px(texto, fonte_ui(), r.width(), px, px * 0.75)
    f = QFont(fonte_ui())
    f.setPixelSize(max(1, int(px)))
    f.setBold(negrito)
    texto = QFontMetricsF(f).elidedText(texto, Qt.ElideRight, r.width())
    p.setFont(f)
    p.setPen(QColor(0, 10, 40, 170))
    p.drawText(r.translated(max(1.0, px * 0.06), max(1.0, px * 0.06)), alinhar, texto)
    p.setPen(cor)
    p.drawText(r, alinhar, texto)


def _relogio_icone(p: QPainter, c: QPointF, r: float, cor: QColor) -> None:
    """Reloginho desenhado (sem depender de fonte de emoji)."""
    p.setPen(QPen(cor, max(1.5, r * 0.16)))
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(c, r, r)
    p.drawLine(c, QPointF(c.x(), c.y() - r * 0.6))
    p.drawLine(c, QPointF(c.x() + r * 0.45, c.y()))


def _largura_texto(texto: str, px: float, negrito: bool = True) -> float:
    f = QFont(fonte_ui())
    f.setPixelSize(max(1, int(px)))
    f.setBold(negrito)
    return QFontMetricsF(f).horizontalAdvance(texto)


def painel_fila(lista: list[tuple], total: int, W: int, H: int, relogio: str = "") -> QImage:
    """Coluna da direita com os próximos a cantar (o 1º em destaque). Cada item: (nome, música[, horário]).
    relogio = hora de agora, mostrada em cima pra quem olha ter referência."""
    w = largura_painel(W, H)
    img, p = _img(w, H)
    # fundo: céu da noite, bem escuro, com um fio de luz na borda (o vídeo fica do lado)
    g = QLinearGradient(0, 0, 0, H)
    g.setColorAt(0, QColor(12, 38, 96, 240))
    g.setColorAt(1, QColor(4, 12, 40, 245))
    p.fillRect(QRectF(0, 0, w, H), g)
    gb = QLinearGradient(0, 0, w * 0.06, 0)
    gb.setColorAt(0, QColor(140, 200, 255, 110))
    gb.setColorAt(1, QColor(140, 200, 255, 0))
    p.fillRect(QRectF(0, 0, w * 0.06, H), gb)
    m = w * 0.07
    largura = w - 2 * m
    # relógio de agora
    y0 = H * 0.045
    if relogio:
        hr = H * 0.065
        px = hr * 0.78
        tw = _largura_texto(relogio, px)
        ic = hr * 0.3
        x = w / 2 - (tw + ic * 2.6) / 2
        _relogio_icone(p, QPointF(x + ic, H * 0.025 + hr / 2), ic, QColor(255, 233, 168))
        _texto_cabe(p, relogio, QRectF(x + ic * 2.6, H * 0.025, tw + 4, hr), px, QColor("white"))
        y0 = H * 0.025 + hr + H * 0.015
    # título
    ht = H * 0.085
    topo = QRectF(m, y0, largura, ht)
    caixa_xp(p, topo, ht * 0.32)
    desenhar_pata(p, QPointF(topo.left() + ht * 0.55, topo.center().y()), ht * 0.78, sombra=False)
    texto_contorno(p, t("painel_titulo"), QPointF(topo.left() + ht * 1.05 + (largura - ht * 1.15) / 2,
                                                  topo.center().y()), ht * 0.36, largura - ht * 1.3,
                   cor=QColor("#FFE9A8"), contorno=QColor(0, 20, 80))
    y = topo.bottom() + H * 0.035
    if not lista:
        texto_contorno(p, t("painel_vazia"), QPointF(w / 2, H * 0.42), H * 0.04, largura)
        texto_marca(p, t("painel_peca"), QPointF(w / 2, H * 0.5), H * 0.055, largura)
        p.end()
        return img
    # cabem todos (até 6): as caixas encolhem se precisar, guardando lugar pro "+n na fila"
    sobra = H * 0.975 - y - (H * 0.065 if total > len(lista) else 0)
    hc = min(H * 0.125, sobra / len(lista) - H * 0.018)
    for n, (nome, musica, *resto) in enumerate(lista, 1):
        hora = t("painel_hora", h=resto[0]) if resto and resto[0] else ""
        r = QRectF(m, y, largura, hc)
        if n == 1:
            caixa_xp(p, r, hc * 0.22, QColor("#2E9E3E"), 240)
        else:
            caixa_xp(p, r, hc * 0.22, QColor("#2A4FA8"), 150)
        # número numa bolinha laranja
        d = hc * 0.52
        c = QPointF(r.left() + hc * 0.42, r.center().y())
        gn = QLinearGradient(c.x(), c.y() - d / 2, c.x(), c.y() + d / 2)
        gn.setColorAt(0, LARANJA_CLARO)
        gn.setColorAt(1, LARANJA)
        p.setPen(QPen(SOMBRA, max(1.5, d * 0.06)))
        p.setBrush(gn)
        p.drawEllipse(c, d / 2, d / 2)
        _texto_cabe(p, str(n), QRectF(c.x() - d / 2, c.y() - d / 2, d, d), d * 0.62, QColor("white"),
                    alinhar=Qt.AlignCenter)
        x0 = r.left() + hc * 0.82
        tw = r.right() - x0 - hc * 0.15
        # horário previsto à direita, na linha de cima
        ph = hc * 0.19
        lh = _largura_texto(hora, ph) + hc * 0.1 if hora else 0.0
        if n == 1:
            linha = QRectF(x0, r.top() + hc * 0.07, tw, hc * 0.22)
            if hora:
                _texto_cabe(p, hora, linha, ph, QColor("#FFE9A8"), alinhar=Qt.AlignRight | Qt.AlignVCenter)
            _texto_cabe(p, t("overlay_proximo").rstrip(":"), QRectF(x0, linha.top(), tw - lh, linha.height()),
                        hc * 0.17, QColor("#FFE9A8"))
            _texto_cabe(p, nome, QRectF(x0, r.top() + hc * 0.27, tw, hc * 0.38), hc * 0.3, QColor("white"))
            if musica:
                _texto_cabe(p, "♪ " + musica, QRectF(x0, r.top() + hc * 0.64, tw, hc * 0.26), hc * 0.17,
                            QColor(225, 255, 225), negrito=False)
        elif hora:      # horário em cima (como o "Próximo" do 1º); o nome fica com a largura toda
            _texto_cabe(p, hora, QRectF(x0, r.top() + hc * 0.07, tw, hc * 0.22), ph * 0.9, QColor("#FFE9A8"))
            _texto_cabe(p, nome, QRectF(x0, r.top() + hc * 0.27, tw, hc * 0.36 if musica else hc * 0.6),
                        hc * 0.27, QColor("white"))
            if musica:
                _texto_cabe(p, "♪ " + musica, QRectF(x0, r.top() + hc * 0.64, tw, hc * 0.26), hc * 0.17,
                            QColor(215, 230, 255), negrito=False)
        elif not musica:
            _texto_cabe(p, nome, QRectF(x0, r.top(), tw, hc), hc * 0.28, QColor("white"))
        else:
            _texto_cabe(p, nome, QRectF(x0, r.top() + hc * 0.14, tw, hc * 0.4), hc * 0.28, QColor("white"))
            if musica:
                _texto_cabe(p, "♪ " + musica, QRectF(x0, r.top() + hc * 0.56, tw, hc * 0.28), hc * 0.17,
                            QColor(215, 230, 255), negrito=False)
        y = r.bottom() + H * 0.018
    if total > len(lista):
        _texto_cabe(p, t("painel_mais", n=total - len(lista)), QRectF(m, y + H * 0.01, largura, H * 0.05),
                    H * 0.03, QColor(200, 220, 255), alinhar=Qt.AlignCenter)
    p.end()
    return img


def com_alfa(img: QImage, alfa: float) -> QImage:
    if alfa >= 0.999:
        return img
    out = QImage(img.size(), QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setOpacity(max(0.0, alfa))
    p.drawImage(0, 0, img)
    p.end()
    return out
