"""Janela do operador: busca / YouTube à esquerda, agora + fila à direita."""
from __future__ import annotations

import logging
import queue
import threading
import time
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (QTextLayout, QTextOption, QAction, QColor, QIcon, QImage, QKeySequence, QLinearGradient,
                           QPainter, QPainterPath, QPen, QPixmap)
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (QAbstractItemView, QAbstractSpinBox, QDoubleSpinBox, QApplication, QCheckBox, QComboBox, QCompleter, QDialog,
                               QDialogButtonBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu, QPlainTextEdit,
                               QProgressBar, QPushButton, QSizePolicy, QSlider, QSpinBox, QSplitter,
                               QTableWidget, QTableWidgetItem, QTabWidget, QToolButton, QVBoxLayout, QWidget)

from . import NOME, SITE, VERSAO, arte, atualizacao, caixas, caminhos, config, entrada, importar, letra, nomes, rolagem, separacao, textos, ytdlp
from .biblioteca import Biblioteca
from .fila import TOM_MAX, TOM_MIN, Fila, Item
from .pessoas import chave
from .painel_sistema import PainelSistema
from .player import Tela2
from .textos import t

try:
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
    from PySide6.QtWebEngineWidgets import QWebEngineView
    TEM_WEB = True
except ImportError:  # pragma: no cover
    TEM_WEB = False


def fmt_tempo(s: float) -> str:
    s = max(0, int(s))
    return f"{s // 60}:{s % 60:02d}"


def fmt_tom(tom: int) -> str:
    return "♮ 0" if tom == 0 else (f"♯ +{tom}" if tom > 0 else f"♭ {tom}")


def fmt_seg(seg: float) -> str:
    """+0,15 s (vírgula em português)."""
    txt = f"{seg:+.2f} s"
    return txt.replace(".", ",") if textos.idioma() == "pt" else txt


class RotuloLinhas(QLabel):
    """Texto que nunca empurra a largura: quebra em até N linhas e termina com "…" (títulos longos na fila)."""

    def __init__(self, max_linhas: int = 2, ao_mudar_linhas=None) -> None:
        super().__init__()
        self.max_linhas = max_linhas
        self.ao_mudar_linhas = ao_mudar_linhas
        self._texto = ""
        self.linhas = 1
        self.setTextFormat(Qt.PlainText)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(20)

    def definir(self, texto: str) -> None:
        self._texto = texto
        self.setToolTip(texto)
        self._refazer()

    def resizeEvent(self, ev) -> None:
        super().resizeEvent(ev)
        self._refazer()

    def _refazer(self) -> None:
        txt, w = self._texto, max(20, self.contentsRect().width())
        fm = self.fontMetrics()
        if fm.horizontalAdvance(txt) <= w:
            partes = [txt]
        else:
            lay = QTextLayout(txt, self.font())
            op = QTextOption()
            op.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
            lay.setTextOption(op)
            lay.beginLayout()
            cortes = []
            while len(cortes) < self.max_linhas:
                ln = lay.createLine()
                if not ln.isValid():
                    break
                ln.setLineWidth(w)
                cortes.append(ln.textStart())
            lay.endLayout()
            u = txt.encode("utf-16-le")   # as posições do Qt são em unidades UTF-16 (emoji = 2)

            def pedaco(a, b=None):
                return u[2 * a:(2 * b if b is not None else None)].decode("utf-16-le", errors="ignore")

            partes = [pedaco(cortes[i], cortes[i + 1]).rstrip() for i in range(len(cortes) - 1)]
            partes.append(fm.elidedText(pedaco(cortes[-1]).strip(), Qt.ElideRight, w))
        novo = "\n".join(partes)
        if novo != self.text():
            self.setText(novo)
        if len(partes) != self.linhas:
            self.linhas = len(partes)
            if self.ao_mudar_linhas:
                QTimer.singleShot(0, self.ao_mudar_linhas)


def botao(texto: str, tipo: str = "", dica: str = "") -> QPushButton:
    b = QPushButton(texto)
    if tipo:
        b.setProperty("tipo", tipo)
    if dica:
        b.setToolTip(dica)
    b.setCursor(Qt.PointingHandCursor)
    return b


def caixa_xp(titulo: str, tipo: str = "") -> tuple[QWidget, QVBoxLayout, QLabel]:
    """Caixinha do painel de tarefas do XP: título em degradê + corpo azul-claro."""
    w = QWidget()
    v = QVBoxLayout(w)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(0)
    lt = QLabel(titulo)
    lt.setObjectName("titulo_caixa")
    if tipo:
        lt.setProperty("tipo", tipo)
    corpo = QFrame()
    corpo.setObjectName("caixa")
    vc = QVBoxLayout(corpo)
    vc.setContentsMargins(8, 8, 8, 8)
    vc.setSpacing(6)
    v.addWidget(lt)
    v.addWidget(corpo, 1)
    return w, vc, lt


# ---------------------------------------------------------------- miniaturas

class Miniaturas(QObject):
    pronta = Signal(str, QPixmap)

    def __init__(self, bib: Biblioteca | None = None) -> None:
        super().__init__()
        self.bib = bib
        self.rede = QNetworkAccessManager(self)
        self.cache: dict[str, QPixmap] = {}
        self._pedidas: set[str] = set()

    @staticmethod
    def sem_imagem(audio: bool) -> QPixmap:
        """Miniatura de quem não tem imagem (música importada só de áudio, sem capa)."""
        pm = QPixmap(160, 90)
        p = QPainter(pm)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        g = QLinearGradient(0, 0, 160, 90)
        g.setColorAt(0, QColor("#2A2160"))
        g.setColorAt(1, QColor("#0E0B24"))
        p.fillRect(pm.rect(), g)
        f = p.font()
        f.setPixelSize(44)
        p.setFont(f)
        p.setPen(QColor(255, 255, 255, 200))
        p.drawText(pm.rect(), Qt.AlignCenter, "♪" if audio else "▶")
        p.end()
        return pm

    def esquecer(self, video_id: str) -> None:
        self.cache.pop(video_id, None)
        self._pedidas.discard(video_id)

    def pedir(self, video_id: str) -> QPixmap | None:
        if video_id in self.cache:
            return self.cache[video_id]
        if importar.importado(video_id):        # do computador: miniatura guardada na biblioteca
            arq = self.bib.arquivo_thumb(video_id) if self.bib else None
            pm = QPixmap(str(arq)) if arq else QPixmap()
            if pm.isNull():
                pm = self.sem_imagem(bool(self.bib and self.bib.so_audio(video_id)))
            else:
                pm = pm.scaled(160, 90, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            self.cache[video_id] = pm
            return pm
        if video_id not in self._pedidas:
            self._pedidas.add(video_id)
            r = self.rede.get(QNetworkRequest(QUrl(ytdlp.thumb(video_id))))
            r.finished.connect(lambda r=r, v=video_id: self._chegou(r, v))
        return None

    def _chegou(self, r: QNetworkReply, vid: str) -> None:
        pm = QPixmap()
        if r.error() == QNetworkReply.NoError and pm.loadFromData(r.readAll()):
            pm = pm.scaled(160, 90, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            self.cache[vid] = pm
            self.pronta.emit(vid, pm)
        r.deleteLater()


# ---------------------------------------------------------------- cabeçalho com o céu

TROCA_SEG = 45          # tempo médio entre o fim de uma música e o começo da próxima (chamar, pegar o microfone)
MUSICA_SEG = 240        # música sem duração conhecida


class Cabecalho(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setFixedHeight(74)
        self.ceu = arte.Ceu(semente=3)
        self.wordmark = QPixmap(caminhos.recurso("wordmark.png"))
        self._t0 = time.monotonic()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.update)
        self._timer.start(80)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 12, 0)
        h.addStretch(1)
        self.botoes = h
        self.vidro: QWidget | None = None      # ganha um vidro fosco atrás (ícones do computador)

    def _desenhar_vidro(self, p: QPainter, ceu: QRectF, tempo: float) -> None:
        """Vidro fosco atrás dos ícones: o céu dali desenhado pequeno e ampliado (fica desfocado) + um véu azul."""
        w = self.vidro
        if w is None or not w.isVisible() or w.width() < 4:
            return
        g = QRectF(w.geometry())
        alvo = QRectF(g.left() - 4, g.center().y() - 19, g.width() - 2, 38)   # o painel já tem 10 px de margem à direita
        if alvo.width() < 8:
            return
        esc = 1 / 10
        img = QImage(max(2, int(alvo.width() * esc) + 2), max(2, int(alvo.height() * esc) + 2),
                     QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        q = QPainter(img)
        q.setRenderHint(QPainter.Antialiasing)
        q.scale(esc, esc)
        q.translate(-alvo.left(), -alvo.top())
        self.ceu.desenhar(q, ceu, tempo)
        q.end()
        img = img.scaled(int(alvo.width() / 2), int(alvo.height() / 2), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        cam = QPainterPath()
        cam.addRoundedRect(alvo, 12, 12)
        p.save()
        p.setClipPath(cam)
        p.drawImage(alvo, img)
        p.fillPath(cam, QColor(18, 52, 130, 95))
        p.restore()
        p.setPen(QPen(QColor(255, 255, 255, 70), 1))
        p.drawPath(cam)

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect())
        ceu = QRectF(0, -r.height() * 2, r.width(), r.height() * 4)
        tempo = (time.monotonic() - self._t0) * 0.4
        self.ceu.desenhar(p, ceu, tempo)
        self._desenhar_vidro(p, ceu, tempo)
        # borda de baixo laranja tipo barra do XP
        g = QLinearGradient(0, r.bottom() - 4, 0, r.bottom())
        g.setColorAt(0, QColor("#F8B33A"))
        g.setColorAt(1, QColor("#C9741C"))
        p.fillRect(QRectF(0, r.bottom() - 3, r.width(), 3), g)
        arte.desenhar_pata(p, QPointF(44, r.height() / 2), r.height() * 0.78, sombra=False)
        wh = r.height() * 0.5
        ww = wh * self.wordmark.width() / self.wordmark.height()
        p.drawPixmap(QRectF(84, r.height() * 0.12, ww, wh), self.wordmark, QRectF(self.wordmark.rect()))
        arte.texto_contorno(p, "Karaokê", QPointF(84 + ww + 70, r.height() * 0.38), r.height() * 0.36, 160,
                            familia=arte.fonte_marca(), inclinar=-0.2)
        p.setPen(QColor(255, 255, 255, 230))
        f = p.font()
        f.setPointSizeF(8)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(86, r.height() * 0.66, 400, 20), Qt.AlignLeft, f"App by yoshirovr · v{VERSAO}")
        p.end()


# ---------------------------------------------------------------- diálogo de adicionar / editar

class DialogoItem(QDialog):
    def __init__(self, parent, fila: Fila, minis: Miniaturas, video_id: str, titulo: str,
                 item: Item | None = None, nome: str = "", tom: int = 0, modo_voz: str | None = None,
                 artista: str = "") -> None:
        super().__init__(parent)
        self.fila = fila
        self.item = item
        self.setWindowTitle(t("editar").rstrip("…") if item else t("add_titulo"))
        self.setMinimumWidth(560)
        v = QVBoxLayout(self)
        topo = QHBoxLayout()
        self.mini = QLabel()
        self.mini.setFixedSize(160, 90)
        self.mini.setStyleSheet("background:black; border:1px solid #7F9DB9;")
        pm = minis.pedir(video_id)
        if pm:
            self.mini.setPixmap(pm)
        else:
            minis.pronta.connect(lambda vid, pm: vid == video_id and self.mini.setPixmap(pm))
        topo.addWidget(self.mini)
        form = QFormLayout()
        self.ed_titulo = QLineEdit(titulo)
        self.cb_nome = QComboBox()
        self.cb_nome.setEditable(True)
        self.cb_nome.setInsertPolicy(QComboBox.NoInsert)
        nomes = fila.nomes_conhecidos()
        self.cb_nome.addItems(nomes)
        self.cb_nome.setCurrentIndex(-1)
        comp = QCompleter(nomes, self)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        comp.setFilterMode(Qt.MatchContains)
        self.cb_nome.setCompleter(comp)
        self.cb_nome.setMaxVisibleItems(15)
        self.cb_nome.lineEdit().setPlaceholderText(t("participante") + "…")
        form.addRow(t("participante") + ":", self.cb_nome)
        form.addRow(t("musica") + ":", self.ed_titulo)
        # artista: já vem com o palpite (separado do título do YouTube); ⇄ troca quando o palpite inverteu
        self.ed_artista = QLineEdit(item.canal if item else artista)
        self.ed_artista.setPlaceholderText(t("artista_dica"))
        comp_art = QCompleter(fila.bib.lista_artistas(), self)
        comp_art.setCaseSensitivity(Qt.CaseInsensitive)
        comp_art.setFilterMode(Qt.MatchContains)
        self.ed_artista.setCompleter(comp_art)
        self.b_trocar = QToolButton()
        self.b_trocar.setText("⇄")
        self.b_trocar.setToolTip(t("trocar_musica_artista"))
        self.b_trocar.clicked.connect(self._trocar)
        linha_art = QHBoxLayout()
        linha_art.addWidget(self.ed_artista, 1)
        linha_art.addWidget(self.b_trocar)
        form.addRow(t("import_col_artista") + ":", linha_art)
        linha_tom = QHBoxLayout()
        self.tom = 0
        self.lb_tom = QLabel(fmt_tom(0))
        self.lb_tom.setObjectName("tom_valor")
        b_menos, b_mais = botao("♭ −", "tom"), botao("♯ +", "tom")
        b_menos.clicked.connect(lambda: self._mudar_tom(-1))
        b_mais.clicked.connect(lambda: self._mudar_tom(+1))
        linha_tom.addWidget(b_menos)
        linha_tom.addWidget(self.lb_tom)
        linha_tom.addWidget(b_mais)
        linha_tom.addStretch(1)
        form.addRow(t("tom") + ":", linha_tom)
        # tirar a voz: com IA (arquivo separado, demora) ou com o filtro na hora (sem IA)
        self.video_id = video_id
        self.cb_voz = QComboBox()
        self.cb_voz.addItem("🎵 " + t("voz_com"), "")
        self.cb_voz.addItem("🎚 " + t("voz_filtro"), "filtro")
        self.cb_voz.addItem("🎤 " + t("voz_ia"), "ia")
        self.cb_voz.setStyleSheet("font-weight:bold; color:#8E3A80;")
        if item:
            modo = "ia" if item.sem_voz else "filtro" if item.filtro_voz else ""
        elif modo_voz is not None:
            modo = modo_voz
        else:
            modo = "ia" if fila.bib.usar_sem_voz(video_id) else "filtro" if fila.bib.usar_filtro_voz(video_id) else ""
        if not separacao.disponivel():
            self.cb_voz.model().item(2).setEnabled(False)
            if modo == "ia":
                modo = ""
        self.cb_voz.setCurrentIndex(max(0, self.cb_voz.findData(modo)))
        self.lb_sem_voz = QLabel()
        self.lb_sem_voz.setWordWrap(True)
        self.lb_sem_voz.setStyleSheet("color:#555; font-size:8pt;")
        self.cb_voz.currentIndexChanged.connect(self._dica_voz)
        self._dica_voz()
        cx = QVBoxLayout()
        cx.setSpacing(1)
        cx.addWidget(self.cb_voz)
        cx.addWidget(self.lb_sem_voz)
        form.addRow(t("voz") + ":", cx)
        self.sl_vol = None
        if item:
            self.sl_vol = QSlider(Qt.Horizontal)
            self.sl_vol.setRange(0, 150)
            self.sl_vol.setValue(item.volume)
            self.lb_vol = QLabel(f"{item.volume}%")
            self.sl_vol.valueChanged.connect(lambda x: self.lb_vol.setText(f"{x}%"))
            hv = QHBoxLayout()
            hv.addWidget(self.sl_vol, 1)
            hv.addWidget(self.lb_vol)
            form.addRow(t("volume") + ":", hv)
            self.cb_nome.setEditText(item.participante)
            self.tom = item.tom
            self.lb_tom.setText(fmt_tom(item.tom))
        else:
            if nome:
                self.cb_nome.setEditText(nome)
            self.tom = max(TOM_MIN, min(TOM_MAX, int(tom or 0)))
            self.lb_tom.setText(fmt_tom(self.tom))
        topo.addLayout(form, 1)
        v.addLayout(topo)
        self.aviso = QLabel()
        self.aviso.setObjectName("aviso")
        self.aviso.setWordWrap(True)
        self.aviso.hide()
        v.addWidget(self.aviso)
        self.lb_novo = QLabel("✚ " + t("pessoa_nova"))
        self.lb_novo.setStyleSheet("color:#2E7D32; font-weight:bold;")
        self.lb_novo.hide()
        v.addWidget(self.lb_novo)
        bb = QDialogButtonBox()
        self.ok = botao(t("adicionar") if not item else "OK", "verde")
        self.ok.setDefault(True)
        bb.addButton(self.ok, QDialogButtonBox.AcceptRole)
        bb.addButton(QDialogButtonBox.Cancel)
        bb.accepted.connect(self._aceitar)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.cb_nome.editTextChanged.connect(self._ver_aviso)
        self._ver_aviso(self.cb_nome.currentText())
        # Enter no nome já confirma (digitou o nome, Enter, pronto) — inclusive com a lista de sugestões aberta
        self.cb_nome.lineEdit().installEventFilter(self)
        comp.popup().installEventFilter(self)
        self.cb_nome.setFocus()
        self.cb_nome.lineEdit().selectAll()

    def eventFilter(self, obj, ev) -> bool:
        if ev.type() == QEvent.KeyPress and ev.key() in (Qt.Key_Return, Qt.Key_Enter)                 and not (ev.modifiers() & ~Qt.KeypadModifier):
            pop = self.cb_nome.completer().popup()
            if pop.isVisible():
                idx = pop.currentIndex()
                if idx.isValid():           # escolheu uma sugestão com as setas
                    self.cb_nome.setEditText(idx.data())
                pop.hide()
            self._aceitar()
            return True
        return super().eventFilter(obj, ev)

    def _dica_voz(self) -> None:
        modo = self.cb_voz.currentData()
        if modo == "filtro":
            txt = t("voz_filtro_dica")
        elif modo == "ia":
            if self.fila.bib.arquivo_sem_voz(self.video_id):
                txt = "✔ " + t("sem_voz_ja_tem")
            elif not separacao.modelo_pronto():
                txt = t("sem_voz_primeira", mb=separacao.MODELO_MB)
            else:
                txt = t("sem_voz_demora")
        elif not separacao.disponivel():
            txt = t("sem_voz_indisponivel")
        else:
            txt = ""
        self.lb_sem_voz.setText(txt)
        self.lb_sem_voz.setVisible(bool(txt))
        if self.isVisible():
            QTimer.singleShot(0, self.adjustSize)   # a dica muda de tamanho: o diálogo acompanha

    def _trocar(self) -> None:
        m, a = self.ed_titulo.text(), self.ed_artista.text()
        self.ed_titulo.setText(a)
        self.ed_artista.setText(m)

    def _mudar_tom(self, d: int) -> None:
        self.tom = max(TOM_MIN, min(TOM_MAX, self.tom + d))
        self.lb_tom.setText(fmt_tom(self.tom))

    def _ver_aviso(self, nome: str) -> None:
        self.lb_novo.setVisible(bool(nome.strip()) and not self.fila.pessoas.existe(nome))
        n = self.fila.quantas_de(nome) if nome.strip() else 0
        if self.item and self.item.participante.strip().casefold() == nome.strip().casefold():
            n -= 1
        if n > 0:
            self.aviso.setText("⚠ " + t("ja_tem", nome=nome.strip(), n=n))
            self.aviso.show()
        else:
            self.aviso.hide()

    def _aceitar(self) -> None:
        if not self.cb_nome.currentText().strip():
            self.aviso.setText("⚠ " + t("nome_vazio"))
            self.aviso.show()
            self.cb_nome.setFocus()
            return
        self.accept()

    def valores(self) -> dict:
        d = {"participante": self.fila.pessoas.nome_oficial(self.cb_nome.currentText()), "titulo": self.ed_titulo.text().strip(),
             "canal": self.ed_artista.text().strip(), "tom": self.tom, "sem_voz": self.cb_voz.currentData() == "ia",
             "filtro_voz": self.cb_voz.currentData() == "filtro"}
        if self.sl_vol is not None:
            d["volume"] = self.sl_vol.value()
        return d


# ---------------------------------------------------------------- aba Busca

class AbaBusca(QWidget):
    adicionar = Signal(str, str, str, int)   # video_id, titulo, canal, duracao
    _resultado = Signal(int, list, str)

    def __init__(self, bib: Biblioteca, minis: Miniaturas) -> None:
        super().__init__()
        self.bib, self.minis = bib, minis
        self._token = 0
        v = QVBoxLayout(self)
        h = QHBoxLayout()
        self.ed = QLineEdit()
        self.ed.setPlaceholderText(t("buscar_dica"))
        self.ed.setClearButtonEnabled(True)
        self.ed.returnPressed.connect(self.buscar)
        b = botao("🔍 " + t("buscar"))
        b.clicked.connect(self.buscar)
        h.addWidget(self.ed, 1)
        h.addWidget(b)
        v.addLayout(h)
        self.ck = QCheckBox(t("add_karaoke"))
        self.ck.setChecked(bool(config.get("busca_add_karaoke")))
        self.ck.toggled.connect(lambda x: config.set("busca_add_karaoke", x))
        v.addWidget(self.ck)
        self.lista = QListWidget()
        rolagem.aplicar(self.lista)
        self.lista.setIconSize(QSize(128, 72))
        self.lista.setSpacing(2)
        self.lista.setAlternatingRowColors(True)
        self.lista.itemDoubleClicked.connect(self._add_item)
        self.lista.currentItemChanged.connect(lambda *_: self.b_add.setEnabled(self._atual() is not None))
        v.addWidget(self.lista, 1)
        self.status = QLabel()
        v.addWidget(self.status)
        self.b_add = botao("➕ " + t("adicionar"), "verde")
        self.b_add.setEnabled(False)
        self.b_add.clicked.connect(lambda: self._add_item(self.lista.currentItem()))
        v.addWidget(self.b_add)
        self._resultado.connect(self._mostrar_youtube)
        minis.pronta.connect(self._mini_chegou)
        self._mostrar_biblioteca("")

    def _atual(self) -> dict | None:
        it = self.lista.currentItem()
        return it.data(Qt.UserRole) if it else None

    def _cabecalho(self, texto: str) -> None:
        it = QListWidgetItem(texto)
        it.setFlags(Qt.NoItemFlags)
        f = it.font()
        f.setBold(True)
        it.setFont(f)
        it.setForeground(QColor("#215DC6"))
        it.setBackground(QColor("#E3EBFB"))
        self.lista.addItem(it)

    def _linha(self, d: dict) -> None:
        partes = [d.get("canal") or "", fmt_tempo(d["duracao"]) if d.get("duracao") else "",
                  f"📁 {t('importada')}" if d.get("importado")
                  else f"✔ {t('ja_baixada')}" if self.bib.arquivo(d["video_id"]) else ""]
        it = QListWidgetItem(f"{d['titulo']}\n" + "  ·  ".join(x for x in partes if x))
        it.setData(Qt.UserRole, d)
        it.setToolTip(d.get("titulo_original") or d["titulo"])
        pm = self.minis.pedir(d["video_id"])
        if pm:
            it.setIcon(QIcon(pm))
        self.lista.addItem(it)

    def _mostrar_biblioteca(self, termo: str) -> None:
        self.lista.clear()
        locais = self.bib.buscar(termo) if termo or self.bib.itens else []
        if locais:
            self._cabecalho("💾 " + t("na_biblioteca"))
            for d in locais:
                self._linha(d)

    def buscar(self) -> None:
        termo = self.ed.text().strip()
        self._mostrar_biblioteca(termo)
        if not termo:
            return
        self._token += 1
        tok = self._token
        self.status.setText("⏳ " + t("buscando"))

        def rodar() -> None:
            try:
                res = ytdlp.buscar(termo)
                self._resultado.emit(tok, res, "")
            except Exception as e:  # noqa: BLE001
                self._resultado.emit(tok, [], str(e))
        threading.Thread(target=rodar, daemon=True).start()

    def _mostrar_youtube(self, tok: int, res: list, erro: str) -> None:
        if tok != self._token:
            return
        self.status.setText(("⚠ " + erro) if erro else ("" if res else t("nada_achado")))
        locais = {self.lista.item(i).data(Qt.UserRole)["video_id"]
                  for i in range(self.lista.count()) if self.lista.item(i).data(Qt.UserRole)}
        novos = [d for d in res if d["video_id"] not in locais]
        if novos:
            self._cabecalho("▶ " + t("no_youtube"))
            for d in novos:
                self._linha(d)
        if self.lista.currentRow() < 0:
            for i in range(self.lista.count()):
                if self.lista.item(i).data(Qt.UserRole):
                    self.lista.setCurrentRow(i)
                    break

    def _mini_chegou(self, vid: str, pm: QPixmap) -> None:
        for i in range(self.lista.count()):
            d = self.lista.item(i).data(Qt.UserRole)
            if d and d["video_id"] == vid:
                self.lista.item(i).setIcon(QIcon(pm))

    def _add_item(self, it: QListWidgetItem | None) -> None:
        d = it.data(Qt.UserRole) if it else None
        if d:
            self.adicionar.emit(d["video_id"], d["titulo"], d.get("canal", ""), int(d.get("duracao") or 0))

    def atualizar_marcas(self) -> None:
        for i in range(self.lista.count()):
            it = self.lista.item(i)
            d = it.data(Qt.UserRole)
            if d and self.bib.arquivo(d["video_id"]) and "✔" not in it.text():
                it.setText(it.text() + f"  ·  ✔ {t('ja_baixada')}")


# ---------------------------------------------------------------- aba YouTube

class AbaYouTube(QWidget):
    adicionar = Signal(str, str, str, int)
    DESCARREGAR_MS = 5 * 60 * 1000      # fora da aba por 5 min: a página é descarregada (memória, som)

    def __init__(self) -> None:
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        barra = QHBoxLayout()
        self.b_volta, self.b_frente, self.b_recarrega, self.b_inicio = (QToolButton() for _ in range(4))
        for b, txt in ((self.b_volta, "◀"), (self.b_frente, "▶"), (self.b_recarrega, "⟳"), (self.b_inicio, "🏠")):
            b.setText(txt)
            barra.addWidget(b)
        self.endereco = QLineEdit()
        self.endereco.setReadOnly(True)
        barra.addWidget(self.endereco, 1)
        self.b_som = QToolButton()
        self.b_som.setCheckable(True)
        self.b_som.setToolTip(t("som_navegador"))
        barra.addWidget(self.b_som)
        self.b_add = botao("➕ " + t("adicionar"), "verde")
        self.b_add.setEnabled(False)
        self.b_add.setToolTip(t("abrir_video"))
        barra.addWidget(self.b_add)
        v.addLayout(barra)
        self.perfil = QWebEngineProfile("furarte", self)
        self.perfil.setPersistentStoragePath(str(caminhos.pasta_web()))
        self.perfil.setCachePath(str(caminhos.pasta_web() / "cache"))
        self.view = QWebEngineView()
        self.page = QWebEnginePage(self.perfil, self.view)
        self.view.setPage(self.page)
        v.addWidget(self.view, 1)
        self.b_volta.clicked.connect(self.view.back)
        self.b_frente.clicked.connect(self.view.forward)
        self.b_recarrega.clicked.connect(self.view.reload)
        self.b_inicio.clicked.connect(lambda: self.view.setUrl(QUrl("https://www.youtube.com/")))
        self.view.urlChanged.connect(self._url_mudou)
        self.b_som.toggled.connect(self._som)
        self.b_som.setChecked(not config.get("navegador_mudo"))
        self._som(self.b_som.isChecked())
        self.b_add.clicked.connect(self._adicionar)
        self._carregado = False
        self._t_descarregar = QTimer(self)
        self._t_descarregar.setSingleShot(True)
        self._t_descarregar.timeout.connect(self._descarregar)
        QApplication.instance().aboutToQuit.connect(self._fechar_navegador)

    def _fechar_navegador(self) -> None:
        """A página tem que sumir antes do perfil; na ordem do Qt o perfil ia antes e o app caía ao fechar (Linux)."""
        import shiboken6
        if shiboken6.isValid(self.view):
            shiboken6.delete(self.view)    # leva a página junto

    def sair(self) -> None:
        """Saiu da aba: se ninguém voltar em 5 min, descarrega a página."""
        if self._carregado and not self._t_descarregar.isActive() and not self.descarregada():
            self._t_descarregar.start(self.DESCARREGAR_MS)

    def descarregada(self) -> bool:
        return self.page.lifecycleState() == QWebEnginePage.LifecycleState.Discarded

    def _descarregar(self) -> None:
        if self.page.isVisible():           # voltou pra aba bem na hora
            return
        self.page.setLifecycleState(QWebEnginePage.LifecycleState.Discarded)
        logging.getLogger("furarte").info("aba YouTube descarregada (5 min sem usar): %s",
                                          self.page.lifecycleState() == QWebEnginePage.LifecycleState.Discarded)

    def carregar(self) -> None:
        self._t_descarregar.stop()
        if self.descarregada():             # volta na mesma página de antes (ela recarrega sozinha)
            self.page.setLifecycleState(QWebEnginePage.LifecycleState.Active)
        if not self._carregado:
            self._carregado = True
            # se o app cair abrindo o navegador, na próxima ele abre sem placa de vídeo (app._navegador_seguro)
            marca = caminhos.pasta_dados() / "navegador_abrindo"
            try:
                marca.touch()
            except OSError:
                pass
            QTimer.singleShot(20000, lambda: marca.unlink(missing_ok=True))
            QApplication.instance().aboutToQuit.connect(lambda: marca.unlink(missing_ok=True))
            self.view.setUrl(QUrl("https://www.youtube.com/"))

    def _som(self, ligado: bool) -> None:
        self.page.setAudioMuted(not ligado)
        self.b_som.setText("🔊" if ligado else "🔇")
        config.set("navegador_mudo", not ligado)

    def _url_mudou(self, url: QUrl) -> None:
        self.endereco.setText(url.toString())
        self.b_add.setEnabled(ytdlp.extrair_id(url.toString()) is not None)

    def _adicionar(self) -> None:
        vid = ytdlp.extrair_id(self.view.url().toString())
        if not vid:
            return
        self.page.runJavaScript("document.querySelectorAll('video').forEach(v => v.pause());")
        titulo = self.page.title()
        for suf in (" - YouTube", " – YouTube"):
            if titulo.endswith(suf):
                titulo = titulo[: -len(suf)]
        if titulo.startswith("(") and ") " in titulo[:8]:   # "(3) Título" = notificações
            titulo = titulo.split(") ", 1)[1]
        self.adicionar.emit(vid, ytdlp.limpar_titulo(titulo), "", 0)


# ---------------------------------------------------------------- aba Biblioteca

class AbaBiblioteca(QWidget):
    adicionar = Signal(str, str, str, int)
    editada = Signal(str)            # video_id: nome/artista/letra mudaram no ✏ Editar…

    ORDENS = ("ordem_cantadas", "ordem_recentes", "ordem_az")

    def __init__(self, bib: Biblioteca, minis: Miniaturas, tocando_agora) -> None:
        super().__init__()
        self.bib, self.minis, self._tocando_agora = bib, minis, tocando_agora
        v = QVBoxLayout(self)
        h = QHBoxLayout()
        self.ed = QLineEdit()
        self.ed.setPlaceholderText("🔍 " + t("bib_buscar"))
        self.ed.setClearButtonEnabled(True)
        self.cb_ordem = QComboBox()
        for k in self.ORDENS:
            self.cb_ordem.addItem(t(k), k)
        h.addWidget(self.ed, 1)
        h.addWidget(self.cb_ordem)
        v.addLayout(h)
        self.lista = QListWidget()
        rolagem.aplicar(self.lista)
        self.lista.setIconSize(QSize(128, 72))
        self.lista.setSpacing(2)
        self.lista.setAlternatingRowColors(True)
        self.lista.itemDoubleClicked.connect(self._add)
        self.lista.currentItemChanged.connect(lambda *_: self._botoes())
        v.addWidget(self.lista, 1)
        self.vazia = QLabel(t("bib_vazia"))
        self.vazia.setAlignment(Qt.AlignCenter)
        self.vazia.setWordWrap(True)
        self.vazia.setStyleSheet("color:#4B3FA8; padding:30px;")
        v.addWidget(self.vazia, 1)
        self.info = QLabel()
        self.info.setStyleSheet("color:#555;")
        v.addWidget(self.info)
        hb = QHBoxLayout()
        self.b_remover = botao("🗑 " + t("bib_remover"))
        self.b_remover.clicked.connect(self._remover)
        self.b_add = botao("➕ " + t("adicionar"), "verde")
        self.b_add.clicked.connect(lambda: self._add(self.lista.currentItem()))
        self.b_editar = botao(t("editar_botao"), dica=t("editar_dica"))
        self.b_editar.clicked.connect(self._editar)
        self.b_letra = self.b_editar          # nome antigo (v1.1)
        hb.addWidget(self.b_remover)
        hb.addWidget(self.b_editar)
        hb.addStretch(1)
        hb.addWidget(self.b_add)
        v.addLayout(hb)
        self._timer = QTimer(self)          # espera parar de digitar
        self._timer.setSingleShot(True)
        self._timer.setInterval(150)
        self._timer.timeout.connect(self.atualizar)
        self.ed.textChanged.connect(lambda _t: self._timer.start())
        self.ed.returnPressed.connect(lambda: self.lista.count() == 1 and self._add(self.lista.item(0)))
        self.cb_ordem.currentIndexChanged.connect(lambda _i: self.atualizar())
        minis.pronta.connect(self._mini_chegou)
        self.atualizar()

    def atualizar(self) -> None:
        cur = self.lista.currentItem()
        atual = cur.data(Qt.UserRole)["video_id"] if cur else None
        itens = self.bib.buscar(self.ed.text(), limite=1_000_000)
        ordem = self.cb_ordem.currentData()
        if ordem == "ordem_recentes":
            itens.sort(key=lambda d: -(d.get("baixado_em") or 0))
        elif ordem == "ordem_az":
            itens.sort(key=lambda d: ytdlp.normalizar(d["titulo"]))
        self.lista.clear()
        for d in itens:
            partes = ["📁" if d.get("importado") else "",
                      d.get("canal") or "", fmt_tempo(d["duracao"]) if d.get("duracao") else "",
                      t("bib_vezes", n=d["vezes"]) if d.get("vezes") else "",
                      "🎤 " + t("sem_voz_badge") if d.get("sem_voz") else "",
                      t("import_karaoke") if d.get("karaoke") else "",
                      "📝" if d.get("letra") else ""]
            it = QListWidgetItem(f"{d['titulo']}\n" + "  ·  ".join(x for x in partes if x))
            it.setData(Qt.UserRole, d)
            it.setToolTip(d["titulo"])
            pm = self.minis.pedir(d["video_id"])
            if pm:
                it.setIcon(QIcon(pm))
            self.lista.addItem(it)
            if d["video_id"] == atual:
                self.lista.setCurrentItem(it)
        total = len(self.bib.itens)
        self.vazia.setVisible(total == 0)
        self.lista.setVisible(total > 0)
        if self.ed.text().strip():
            self.info.setText(t("bib_achadas", n=len(itens), total=total))
        else:
            self.info.setText(t("bib_info", n=total, tam=f"{self.bib.tamanho_bytes() / 1e9:.2f}"))
        self._botoes()

    def _botoes(self) -> None:
        it = self.lista.currentItem()
        tem = it is not None
        self.b_add.setEnabled(tem)
        self.b_remover.setEnabled(tem)
        self.b_editar.setEnabled(tem)

    def _editar(self) -> None:
        it = self.lista.currentItem()
        d = it.data(Qt.UserRole) if it else None
        if d and d["video_id"] in self.bib.itens:
            if caixas.executar(DialogoEditar(self, self.bib, d["video_id"])) == QDialog.Accepted:
                self.atualizar()
                self.editada.emit(d["video_id"])

    def _mini_chegou(self, vid: str, pm: QPixmap) -> None:
        for i in range(self.lista.count()):
            d = self.lista.item(i).data(Qt.UserRole)
            if d and d["video_id"] == vid:
                self.lista.item(i).setIcon(QIcon(pm))

    def _add(self, it: QListWidgetItem | None) -> None:
        d = it.data(Qt.UserRole) if it else None
        if d:
            self.adicionar.emit(d["video_id"], d["titulo"], d.get("canal") or "", int(d.get("duracao") or 0))

    def _remover(self) -> None:
        it = self.lista.currentItem()
        d = it.data(Qt.UserRole) if it else None
        if not d:
            return
        if d["video_id"] == self._tocando_agora():
            caixas.informar(self, t("bib_tocando"))
            return
        if caixas.perguntar(self, t("bib_remover_ok", m=d["titulo"])):
            self.bib.remover(d["video_id"])
            self.atualizar()


# ---------------------------------------------------------------- aba Pessoas

class AbaPessoas(QWidget):
    def __init__(self, fila: Fila) -> None:
        super().__init__()
        self.fila = fila
        self.pessoas = fila.pessoas
        v = QVBoxLayout(self)
        h = QHBoxLayout()
        self.ed = QLineEdit()
        self.ed.setPlaceholderText("🔍 " + t("pessoas_buscar"))
        self.ed.setClearButtonEnabled(True)
        self.ed.textChanged.connect(lambda _t: self.atualizar())
        h.addWidget(self.ed, 1)
        b_novo = botao("✚ " + t("pessoa_cadastrar"), "verde")
        b_novo.clicked.connect(self._cadastrar)
        h.addWidget(b_novo)
        v.addLayout(h)
        self.tab = QTableWidget(0, 4)
        rolagem.aplicar(self.tab)
        self.tab.setHorizontalHeaderLabels([t("pessoa_nome"), t("pessoa_cantou"), t("pessoa_ultima_vez"),
                                            t("pessoa_ultima_musica")])
        self.tab.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.tab.verticalHeader().setVisible(False)
        self.tab.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tab.setAlternatingRowColors(True)
        self.tab.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tab.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tab.cellDoubleClicked.connect(lambda *_: self._renomear())
        self.tab.itemSelectionChanged.connect(self._botoes)
        v.addWidget(self.tab, 1)
        self.info = QLabel()
        self.info.setStyleSheet("color:#555;")
        v.addWidget(self.info)
        hb = QHBoxLayout()
        self.b_apagar = botao("🗑 " + t("bib_remover"))
        self.b_apagar.clicked.connect(self._apagar)
        self.b_renomear = botao("✏ " + t("pessoa_renomear"))
        self.b_renomear.clicked.connect(self._renomear)
        hb.addWidget(self.b_apagar)
        hb.addStretch(1)
        hb.addWidget(self.b_renomear)
        v.addLayout(hb)
        self.pessoas.mudou.connect(self.atualizar)
        self.atualizar()

    def _selecionada(self) -> str | None:
        it = self.tab.item(self.tab.currentRow(), 0) if self.tab.selectedItems() else None
        return it.text() if it else None

    def atualizar(self) -> None:
        sel = self._selecionada()
        termo = chave(self.ed.text())
        lista = [p for p in self.pessoas.lista() if termo in chave(p["nome"])]
        self.tab.setRowCount(len(lista))
        for r, p in enumerate(lista):
            quando = time.strftime("%d/%m/%Y", time.localtime(p.get("ultima", 0))) if p.get("ultima") else ""
            for c, txt in enumerate((p["nome"], str(p.get("vezes", 0)), quando, p.get("ultima_musica", ""))):
                cel = QTableWidgetItem(txt)
                if c == 1:
                    cel.setTextAlignment(Qt.AlignCenter)
                self.tab.setItem(r, c, cel)
            if sel and chave(p["nome"]) == chave(sel):
                self.tab.selectRow(r)
        self.tab.resizeColumnsToContents()
        self.tab.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        total = len(self.pessoas.todas)
        self.info.setText(t("pessoas_info", n=total) if not termo else t("bib_achadas", n=len(lista), total=total))
        self._botoes()

    def _botoes(self) -> None:
        tem = self._selecionada() is not None
        self.b_apagar.setEnabled(tem)
        self.b_renomear.setEnabled(tem)

    def _cadastrar(self) -> None:
        nome, ok = caixas.pedir_texto(self, t("pessoa_cadastrar"), t("pessoa_nome") + ":", self.ed.text().strip())
        if ok and nome.strip():
            if self.pessoas.existe(nome):
                caixas.informar(self, t("pessoa_ja_existe", nome=self.pessoas.nome_oficial(nome)))
                return
            self.pessoas.cadastrar(nome)
            self.ed.clear()

    def _renomear(self) -> None:
        antigo = self._selecionada()
        if not antigo:
            return
        novo, ok = caixas.pedir_texto(self, t("pessoa_renomear"), t("pessoa_nome") + ":", antigo)
        if not ok or not novo.strip() or novo.strip() == antigo:
            return
        if self.pessoas.existe(novo) and chave(novo) != chave(antigo):
            if not caixas.perguntar(self, t("pessoa_juntar", a=antigo, b=self.pessoas.nome_oficial(novo))):
                return
        self.fila.renomear_pessoa(antigo, novo)

    def _apagar(self) -> None:
        nome = self._selecionada()
        if nome and caixas.perguntar(self, t("pessoa_apagar_ok", nome=nome)):
            self.pessoas.remover(nome)


# ---------------------------------------------------------------- aba Histórico

class AbaHistorico(QWidget):
    cantar_de_novo = Signal(dict)

    def __init__(self, fila: Fila) -> None:
        super().__init__()
        self.fila = fila
        v = QVBoxLayout(self)
        dica = QLabel("💡 " + t("hist_dica"))
        dica.setStyleSheet("color:#4B3FA8;")
        v.addWidget(dica)
        self.tab = QTableWidget(0, 4)
        rolagem.aplicar(self.tab)
        self.tab.setHorizontalHeaderLabels([t("hist_hora"), t("hist_quem"), t("hist_musica"), t("tom")])
        self.tab.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.tab.verticalHeader().setVisible(False)
        self.tab.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tab.setAlternatingRowColors(True)
        self.tab.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tab.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tab.cellDoubleClicked.connect(lambda r, _c: self._de_novo(r))
        v.addWidget(self.tab, 1)
        h = QHBoxLayout()
        self.b_de_novo = botao("🔁 " + t("cantar_de_novo"), "verde")
        self.b_de_novo.setEnabled(False)
        self.b_de_novo.clicked.connect(lambda: self._de_novo(self.tab.currentRow()))
        self.tab.itemSelectionChanged.connect(
            lambda: self.b_de_novo.setEnabled(bool(self.tab.selectedItems())))
        h.addWidget(self.b_de_novo)
        b_exp = botao("💾 " + t("exportar"))
        b_exp.clicked.connect(self._exportar)
        b_limpar = botao("🗑 " + t("limpar_hist"))
        b_limpar.clicked.connect(self._limpar)
        h.addStretch(1)
        h.addWidget(b_limpar)
        h.addWidget(b_exp)
        v.addLayout(h)
        fila.historico_mudou.connect(self.atualizar)
        self.atualizar()

    def atualizar(self) -> None:
        self.tab.setRowCount(len(self.fila.historico))
        for r, h in enumerate(self.fila.historico):
            for c, txt in enumerate((h["hora"], h["participante"], h["titulo"], fmt_tom(int(h.get("tom") or 0)))):
                self.tab.setItem(r, c, QTableWidgetItem(txt))
        self.tab.resizeColumnToContents(3)
        self.tab.scrollToBottom()

    def _de_novo(self, linha: int) -> None:
        if 0 <= linha < len(self.fila.historico) and self.fila.historico[linha].get("video_id"):
            self.cantar_de_novo.emit(dict(self.fila.historico[linha]))

    def _exportar(self) -> bool:
        nome = caixas.salvar_arquivo(self, t("exportar"), str(Path.home() / "setlist-furarte.txt"),
                                     t("exportar_filtro"))
        if nome:
            self.fila.exportar_historico(Path(nome))
        return bool(nome)

    def _limpar(self) -> None:
        if caixas.perguntar(self, t("limpar_hist_ok")):
            self.fila.limpar_historico()


# ---------------------------------------------------------------- linha da fila

class LinhaFila(QWidget):
    def __init__(self, janela: "JanelaPrincipal", item: Item, n: int) -> None:
        super().__init__()
        self.janela, self.item_id = janela, item.id
        g = QGridLayout(self)
        g.setContentsMargins(6, 4, 6, 4)
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(1)
        # alça ≡: arrastar a linha só por ela (no resto da linha o toque/clique não arrasta sem querer)
        self.alca = QLabel("≡")
        self.alca.setAlignment(Qt.AlignCenter)
        self.alca.setFixedWidth(26)
        self.alca.setCursor(Qt.OpenHandCursor)
        self.alca.setToolTip(t("alca_dica"))
        self.alca.setStyleSheet("font-size:20pt; font-weight:bold; color:#7A8BB0;")
        g.addWidget(self.alca, 0, 0, 2, 1)
        num = QLabel(str(n))
        num.setStyleSheet("font-size:15pt; font-weight:bold; color:#6B63C9; min-width:22px;")
        num.setAlignment(Qt.AlignCenter)
        g.addWidget(num, 0, 1, 2, 1)
        self.ao_altura = None          # a janela ajusta a altura da linha quando o título quebra
        self.lb_nome = RotuloLinhas(1)
        self.lb_nome.setStyleSheet("font-weight:bold; font-size:11pt; color:#D2642F; font-style:italic;")
        self.lb_musica = RotuloLinhas(2, lambda: self.ao_altura and self.ao_altura())
        self.lb_musica.setStyleSheet("color:#10307A;")
        g.addWidget(self.lb_nome, 0, 2)
        g.addWidget(self.lb_musica, 1, 2)
        self.barra = QProgressBar()
        self.barra.setFixedWidth(90)
        self.barra.setRange(0, 100)
        self.estado = QLabel()
        self.estado.setStyleSheet("font-size:8pt;")
        g.addWidget(self.barra, 0, 3)
        g.addWidget(self.estado, 1, 3)
        # tom só mostra (muda clicando ou em ⋮ → Editar); os botões da linha são subir/descer
        self.lb_tom = QToolButton()
        self.lb_tom.setAutoRaise(True)
        self.lb_tom.setCursor(Qt.PointingHandCursor)
        self.lb_tom.setToolTip(t("fila_tom_dica"))
        self.lb_tom.setStyleSheet("color:#8E3A80; font-weight:bold; min-width:44px;")
        self.lb_tom.clicked.connect(lambda: janela.editar_item(self.item_id))
        b_sobe = botao("▲", "", t("subir"))
        b_desce = botao("▼", "", t("descer"))
        for b in (b_sobe, b_desce):
            b.setFixedWidth(34)
        b_sobe.clicked.connect(lambda: janela.mover_item(self.item_id, -1))
        b_desce.clicked.connect(lambda: janela.mover_item(self.item_id, +1))
        g.addWidget(self.lb_tom, 0, 4, 2, 1)
        g.addWidget(b_sobe, 0, 5, 2, 1)
        g.addWidget(b_desce, 0, 6, 2, 1)
        menu = QToolButton()
        menu.setText("⋮")
        menu.setPopupMode(QToolButton.InstantPopup)
        m = QMenu(menu)
        m.addAction(t("editar"), lambda: janela.editar_item(self.item_id))
        self.ac_retry = m.addAction("↻ " + t("tentar_de_novo"), lambda: janela.fila.tentar_de_novo(self.item_id))
        m.addSeparator()
        m.addAction("✖ " + t("remover"), lambda: janela.fila.remover(self.item_id))
        menu.setMenu(m)
        g.addWidget(menu, 0, 7, 2, 1)
        g.setColumnStretch(2, 1)
        self.atualizar(item)

    def _na_alca(self, ev) -> bool:
        return self.alca.geometry().adjusted(-4, -6, 4, 6).contains(ev.position().toPoint())

    def mousePressEvent(self, ev) -> None:
        if self._na_alca(ev):
            ev.ignore()     # passa pra lista, que começa a arrastar
        else:
            ev.accept()     # segura aqui: não arrasta

    def mouseDoubleClickEvent(self, ev) -> None:
        ev.accept()
        self.janela.editar_item(self.item_id)

    def event(self, ev) -> bool:
        # o tamanho pedido mudou (título quebrou, fonte do estilo chegou): a janela confere a altura do item
        if ev.type() == QEvent.LayoutRequest and self.ao_altura:
            QTimer.singleShot(0, self.ao_altura)
        return super().event(ev)

    def atualizar(self, item: Item) -> None:
        self.lb_nome.definir(item.participante)
        self.lb_musica.definir("♪ " + item.rotulo)
        self.lb_tom.setText(fmt_tom(item.tom))
        self.barra.setValue(int(item.progresso * 100))
        self.barra.setVisible(item.estado in ("baixando", "separando"))
        self.ac_retry.setVisible(item.estado == "erro")
        self.estado.setToolTip("")
        if item.estado == "baixando":
            self.estado.setText(t("estado_baixando", p=int(item.progresso * 100)))
            self.estado.setStyleSheet("font-size:8pt; color:#555;")
        elif item.estado == "separando":
            self.estado.setText("🎤 " + t("estado_separando", p=int(item.progresso * 100)))
            self.estado.setStyleSheet("font-size:8pt; color:#8E3A80; font-weight:bold;")
            self.estado.setToolTip(t("estado_separando_dica"))
        elif item.estado == "pronto":
            self.estado.setText("✔ " + t("estado_pronto") + ("  🎤" if item.sem_voz else "  🎚" if item.filtro_voz else ""))
            self.estado.setStyleSheet("font-size:8pt; color:#2E8B2E; font-weight:bold;")
            if item.sem_voz or item.filtro_voz:
                self.estado.setToolTip(t("sem_voz_badge") + ("" if item.sem_voz else " (" + t("voz_filtro_curto") + ")"))
        else:
            self.estado.setText("⚠ " + t("estado_erro_ia" if item.erro.startswith("IA:") else "estado_erro"))
            self.estado.setStyleSheet("font-size:8pt; color:#B3261E; font-weight:bold;")
            self.estado.setToolTip(item.erro)


# ---------------------------------------------------------------- importar do computador

class DialogoImportar(QDialog):
    """Lista do que vai entrar na biblioteca: confere, corrige nome/artista e importa com barra."""
    _achou = Signal(int)
    _linha = Signal(int, object)
    _sondou_fim = Signal()
    _letra = Signal(int, int, object)     # linha, versão, texto ("" = não achou, None = sem internet)
    _prog = Signal(float, str)
    _fim = Signal(int, list, bool)        # importadas, erros, cancelou

    C_MUS, C_ART, C_TIPO, C_KARA, C_LETRA, C_CIMA, C_AVISO = range(7)

    def __init__(self, parent, bib: Biblioteca, entradas: list[Path]) -> None:
        super().__init__(parent)
        self.bib = bib
        self.importadas = 0
        self.linhas: list[dict] = []
        self._cancelar = threading.Event()
        self._conhecidos = bib.artistas()      # artistas da biblioteca: ajudam a achar o lado do artista no nome
        self._importando = False
        self._montando = False
        self._fila_letra: queue.Queue = queue.Queue()
        self._total = 0
        self.setWindowTitle(t("importar_titulo"))
        self.resize(1000, 560)
        v = QVBoxLayout(self)
        self.lb = QLabel("⏳ " + t("import_procurando"))
        self.lb.setWordWrap(True)
        v.addWidget(self.lb)
        self.tab = QTableWidget(0, 7)
        rolagem.aplicar(self.tab)
        self.tab.setHorizontalHeaderLabels([t("import_col_musica"), t("import_col_artista"), t("import_col_tipo"),
                                            t("import_col_karaoke"), t("import_col_letra"), t("import_col_por_cima"), t("import_col_aviso")])
        self.tab.verticalHeader().setVisible(False)
        self.tab.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tab.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed
                                 | QAbstractItemView.SelectedClicked)
        self.tab.setWordWrap(False)
        hh = self.tab.horizontalHeader()
        hh.setSectionResizeMode(self.C_MUS, QHeaderView.Stretch)
        hh.setSectionResizeMode(self.C_ART, QHeaderView.Interactive)
        self.tab.setColumnWidth(self.C_ART, 190)
        for c in (self.C_TIPO, self.C_KARA, self.C_LETRA, self.C_CIMA, self.C_AVISO):
            hh.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        self.tab.itemChanged.connect(self._mudou)
        v.addWidget(self.tab, 1)
        self.barra = QProgressBar()
        self.barra.setRange(0, 1000)
        self.barra.setVisible(False)
        v.addWidget(self.barra)
        hb = QHBoxLayout()
        self.b_marcar = botao(t("import_marcar"))
        self.b_marcar.clicked.connect(self._marcar_todas)
        hb.addWidget(self.b_marcar)
        hb.addStretch(1)
        self.bb = QDialogButtonBox(QDialogButtonBox.Cancel)
        self.b_ok = botao(t("import_botao", n=0), "verde")
        self.b_ok.setEnabled(False)
        self.bb.addButton(self.b_ok, QDialogButtonBox.AcceptRole)
        self.bb.accepted.connect(self._importar)
        self.bb.rejected.connect(self.reject)
        hb.addWidget(self.bb)
        v.addLayout(hb)
        self._achou.connect(self._ao_achar)
        self._linha.connect(self._nova_linha)
        self._sondou_fim.connect(self._ao_sondar_fim)
        self._letra.connect(self._ao_letra)
        self._prog.connect(self._ao_prog)
        self._fim.connect(self._ao_fim)
        self._nomes_bib = {ytdlp.normalizar(d.get("titulo", "")) for d in bib.itens.values()}
        threading.Thread(target=self._sondar, args=(entradas,), daemon=True).start()
        threading.Thread(target=self._buscar_letras, daemon=True).start()

    # ------------------------------------------------------------ conferir os arquivos (thread)
    def _sondar(self, entradas: list[Path]) -> None:
        arqs = importar.listar(entradas, self._cancelar.is_set)
        if self._cancelar.is_set():
            return
        self._achou.emit(len(arqs))
        for i, a in enumerate(arqs):
            if self._cancelar.is_set():
                return
            sonda = importar.sondar(a)
            try:
                vid = importar.id_arquivo(a)
            except OSError as e:
                vid, sonda.ok, sonda.erro = "", False, str(e)
            musica, artista = importar.adivinhar(a, sonda.tags, self._conhecidos)
            if self._cancelar.is_set():
                return
            self._linha.emit(i, {"arq": a, "sonda": sonda, "vid": vid, "musica": musica, "artista": artista,
                                 "karaoke": sonda.tipo == "video" and importar.eh_karaoke(a, sonda.tags)})
        self._sondou_fim.emit()

    def _buscar_letras(self) -> None:
        while True:
            job = self._fila_letra.get()
            if job is None or self._cancelar.is_set():
                return
            i, ver, musica, artista, dur = job
            if self.linhas[i]["ver"] != ver:      # o nome mudou de novo: vale o pedido mais novo
                continue
            try:
                res = letra.buscar(musica, artista, dur) or ""
            except Exception:  # noqa: BLE001  (sem internet, site fora…)
                res = None
            if self._cancelar.is_set():
                return
            self._letra.emit(i, ver, res)

    # ------------------------------------------------------------ montar a lista
    def _ao_achar(self, n: int) -> None:
        self._total = n
        self.lb.setText(t("import_nada") if n == 0 else "⏳ " + t("import_conferindo", n=0, total=n))

    @staticmethod
    def _celula(texto: str, editavel: bool = False) -> QTableWidgetItem:
        it = QTableWidgetItem(texto)
        fl = Qt.ItemIsEnabled | Qt.ItemIsSelectable
        if editavel:
            fl |= Qt.ItemIsEditable
        it.setFlags(fl)
        return it

    def _nova_linha(self, i: int, d: dict) -> None:
        s = d["sonda"]
        vids = {x["vid"] for x in self.linhas if x.get("ok")}
        aviso, marcar = "", s.ok
        if not s.ok:
            aviso = t({"sem_audio": "import_sem_audio", "sem_ffmpeg": "import_sem_ffmpeg"}.get(s.erro, "import_nao_midia"))
        elif d["vid"] in self.bib.itens:
            aviso, marcar = t("import_ja"), False
        elif d["vid"] in vids:
            aviso, marcar = t("import_repetida"), False
        elif ytdlp.normalizar(d["musica"]) in self._nomes_bib:
            aviso = t("import_nome_igual")
        d.update(ok=s.ok and not aviso.startswith("✖"), ver=0, letra=None, letra_ver=-1)
        self.linhas.append(d)
        self._montando = True
        r = self.tab.rowCount()
        self.tab.insertRow(r)
        mus = self._celula(d["musica"], d["ok"])
        if d["ok"]:
            mus.setFlags(mus.flags() | Qt.ItemIsUserCheckable)
            mus.setCheckState(Qt.Checked if marcar else Qt.Unchecked)
        mus.setToolTip(str(d["arq"]))
        self.tab.setItem(r, self.C_MUS, mus)
        self.tab.setItem(r, self.C_ART, self._celula(d["artista"], d["ok"]))
        tipo = ""
        if s.ok:
            tipo = (t("import_video") if s.tipo == "video" else t("import_audio")) + f" · {fmt_tempo(s.duracao)}"
        self.tab.setItem(r, self.C_TIPO, self._celula(tipo))
        kara = self._celula("")
        if d["ok"] and s.tipo == "video":        # vídeo que já é de karaokê: palpite pelo nome, dá pra desmarcar
            kara.setText(t("import_karaoke"))
            kara.setFlags(kara.flags() | Qt.ItemIsUserCheckable)
            kara.setCheckState(Qt.Checked if d.get("karaoke") else Qt.Unchecked)
            kara.setToolTip(t("import_karaoke_dica"))
        self.tab.setItem(r, self.C_KARA, kara)
        self.tab.setItem(r, self.C_LETRA, self._celula(""))
        cima = self._celula("")
        if d["ok"] and s.tipo == "video":
            cima.setFlags(cima.flags() | Qt.ItemIsUserCheckable)
            cima.setCheckState(Qt.Unchecked)
            cima.setToolTip(t("letra_por_cima_dica"))
        self.tab.setItem(r, self.C_CIMA, cima)
        self.tab.setItem(r, self.C_AVISO, self._celula(aviso))
        if d["ok"] and self._karaoke(r):
            self._aplicar_karaoke(r)
        if not d["ok"]:
            for c in range(7):
                self.tab.item(r, c).setForeground(QColor("#9A9A9A"))
        elif aviso:
            self.tab.item(r, self.C_AVISO).setForeground(QColor("#B25A00"))
        self._montando = False
        if d["ok"] and marcar:
            self._pedir_letra(r)
        if self._total:
            self.lb.setText("⏳ " + t("import_conferindo", n=r + 1, total=self._total))
        self._contar()

    def _ao_sondar_fim(self) -> None:
        if self._total:
            self.lb.setText(t("import_dica"))

    def _karaoke(self, r: int) -> bool:
        it = self.tab.item(r, self.C_KARA)
        return bool(it and it.flags() & Qt.ItemIsUserCheckable and it.checkState() == Qt.Checked)

    def _aplicar_karaoke(self, r: int) -> None:
        """Marcou/desmarcou "karaokê": a letra vem no vídeo (não busca, sem faixa por cima) ou volta a buscar."""
        cima = self.tab.item(r, self.C_CIMA)
        self._montando = True
        if self._karaoke(r):
            self.linhas[r]["ver"] += 1            # a busca que estava andando não vale mais
            self.tab.item(r, self.C_LETRA).setText(t("import_letra_no_video"))
            cima.setCheckState(Qt.Unchecked)
            cima.setFlags(cima.flags() & ~Qt.ItemIsEnabled)
        else:
            cima.setFlags(cima.flags() | Qt.ItemIsEnabled)
            self.tab.item(r, self.C_LETRA).setText("")
        self._montando = False
        if not self._karaoke(r) and self._marcada(r):
            self._pedir_letra(r)

    def _pedir_letra(self, r: int) -> None:
        d = self.linhas[r]
        if self._karaoke(r):
            return
        d["ver"] += 1
        d["pedido"] = (self.tab.item(r, self.C_MUS).text().strip(), self.tab.item(r, self.C_ART).text().strip())
        self._montando = True
        self.tab.item(r, self.C_LETRA).setText(t("import_letra_buscando"))
        self._montando = False
        self._fila_letra.put((r, d["ver"], *d["pedido"], d["sonda"].duracao))

    def _ao_letra(self, r: int, ver: int, res) -> None:
        d = self.linhas[r]
        if d["ver"] != ver:
            return
        d["letra"], d["letra_ver"] = res, ver
        txt = (t("import_letra_offline") if res is None else t("import_letra_nao") if not res
               else t("import_letra_sinc") if letra.sincronizada(res) else t("import_letra_texto"))
        self._montando = True
        self.tab.item(r, self.C_LETRA).setText(txt)
        self._montando = False

    def _mudou(self, it: QTableWidgetItem) -> None:
        if self._montando or self._importando:
            return
        r, c = it.row(), it.column()
        if r >= len(self.linhas) or not self.linhas[r]["ok"]:
            return
        if c == self.C_KARA:
            self._aplicar_karaoke(r)
        elif c in (self.C_MUS, self.C_ART):
            d = self.linhas[r]
            atual = (self.tab.item(r, self.C_MUS).text().strip(), self.tab.item(r, self.C_ART).text().strip())
            if self._marcada(r) and atual != d.get("pedido"):
                self._pedir_letra(r)
        self._contar()

    def _marcada(self, r: int) -> bool:
        it = self.tab.item(r, self.C_MUS)
        return bool(self.linhas[r]["ok"] and it and it.flags() & Qt.ItemIsUserCheckable
                    and it.checkState() == Qt.Checked)

    def _contar(self) -> None:
        n = sum(1 for r in range(self.tab.rowCount()) if self._marcada(r))
        self.b_ok.setText(t("import_botao", n=n))
        self.b_ok.setEnabled(n > 0 and not self._importando)
        for r in range(self.tab.rowCount()):        # marcou uma que ainda não tinha letra procurada
            d = self.linhas[r]
            if self._marcada(r) and d["ver"] == 0 and not self._karaoke(r):
                self._pedir_letra(r)

    def _marcar_todas(self) -> None:
        rs = [r for r in range(self.tab.rowCount()) if self.linhas[r]["ok"]]
        todas = all(self._marcada(r) for r in rs)
        self._montando = True
        for r in rs:
            self.tab.item(r, self.C_MUS).setCheckState(Qt.Unchecked if todas else Qt.Checked)
        self._montando = False
        self._contar()

    # ------------------------------------------------------------ importar
    def _importar(self) -> None:
        jobs = []
        for r in range(self.tab.rowCount()):
            if not self._marcada(r):
                continue
            d = self.linhas[r]
            cima = self.tab.item(r, self.C_CIMA)
            kara = self._karaoke(r)
            jobs.append({
                "arq": d["arq"], "vid": d["vid"], "sonda": d["sonda"],
                "musica": self.tab.item(r, self.C_MUS).text().strip() or d["arq"].stem,
                "artista": self.tab.item(r, self.C_ART).text().strip(),
                "letra": "" if kara else d["letra"] if d["letra_ver"] == d["ver"] and d["letra"] is not None else None,
                "por_cima": not kara and bool(cima.flags() & Qt.ItemIsUserCheckable and cima.checkState() == Qt.Checked),
                "karaoke": kara,
            })
        if not jobs:
            return
        self._importando = True
        self.tab.setEnabled(False)
        self.b_marcar.setEnabled(False)
        self.b_ok.setEnabled(False)
        self.barra.setVisible(True)
        self.barra.setValue(0)
        threading.Thread(target=self._rodar, args=(jobs,), daemon=True).start()

    def _rodar(self, jobs: list[dict]) -> None:
        feitas, erros, total = 0, [], len(jobs)
        for n, j in enumerate(jobs):
            if self._cancelar.is_set():
                break
            nome = j["musica"]
            base = n / total
            self._prog.emit(base, t("import_copiando", n=n + 1, total=total, m=nome))
            destino = self.bib.pasta / f"{j['vid']}{j['arq'].suffix.lower()}"
            thumb = self.bib.pasta / f"{j['vid']}.jpg"
            try:
                importar.copiar(j["arq"], destino, lambda f: self._prog.emit(base + 0.7 * f / total, ""),
                                self._cancelar.is_set)
                self._prog.emit(base + 0.75 / total, t("import_copiando", n=n + 1, total=total, m=nome)
                                + " · " + t("import_medindo"))
                ganho = ytdlp.medir_ganho(destino)
                tem_thumb = importar.extrair_miniatura(destino, j["sonda"], thumb)
                txt = j["letra"]
                if txt is None:
                    try:
                        txt = letra.buscar(j["musica"], j["artista"], j["sonda"].duracao) or ""
                    except Exception:  # noqa: BLE001
                        txt = ""
                self.bib.registrar_importado(j["vid"], destino, j["musica"], j["artista"],
                                             int(round(j["sonda"].duracao)), ganho, j["sonda"].tipo,
                                             j["arq"].name, thumb if tem_thumb else None, txt, j["por_cima"],
                                             j["karaoke"])
                feitas += 1
            except importar.Cancelado:
                break
            except Exception as e:  # noqa: BLE001
                erros.append(f"{j['arq'].name}: {e}")
                for p in (destino, thumb):
                    try:
                        if j["vid"] not in self.bib.itens:
                            p.unlink()
                    except OSError:
                        pass
        self._fim.emit(feitas, erros, self._cancelar.is_set())

    def _ao_prog(self, f: float, txt: str) -> None:
        self.barra.setValue(int(1000 * max(0.0, min(1.0, f))))
        if txt:
            self.lb.setText(txt)

    def _ao_fim(self, n: int, erros: list, cancelou: bool) -> None:
        self.importadas = n
        self._importando = False
        self._fila_letra.put(None)
        if cancelou:
            msg = t("import_cancelado", n=n)
        elif erros:
            msg = t("import_fim_erros", n=n, e=len(erros)) + "\n\n" + "\n".join(erros[:8])
        else:
            msg = t("import_fim", n=n)
        caixas.informar(self, msg, aviso=bool(erros))
        super().accept()

    def reject(self) -> None:
        self._cancelar.set()
        if self._importando:          # espera a cópia parar (apaga o pedaço copiado) e fecha sozinha
            self.lb.setText("⏳ …")
            self.bb.setEnabled(False)
            return
        self._fila_letra.put(None)
        super().reject()


class DialogoEditar(QDialog):
    """✏ Editar… da Biblioteca: nome e artista de qualquer música; nas importadas também a letra
    (buscar de novo, colar ou editar), a faixa por cima do vídeo e a marca de vídeo de karaokê."""
    _achou = Signal(int, object, str)

    def __init__(self, parent, bib: Biblioteca, video_id: str) -> None:
        super().__init__(parent)
        self.bib, self.vid = bib, video_id
        d = bib.itens.get(video_id, {})
        self.imp = bool(d.get("importado"))
        self._ver = 0
        self.setWindowTitle(f"{t('editar_titulo')} — {d.get('titulo', '')}")
        self.resize(620, 620 if self.imp else 220)
        v = QVBoxLayout(self)
        form = QFormLayout()
        self.ed_mus = QLineEdit(d.get("titulo", ""))
        self.ed_art = QLineEdit(d.get("canal", ""))
        form.addRow(t("import_col_musica") + ":", self.ed_mus)
        form.addRow(t("import_col_artista") + ":", self.ed_art)
        v.addLayout(form)
        self.ck_karaoke = QCheckBox(t("editar_karaoke"))
        self.ck_karaoke.setToolTip(t("editar_karaoke_dica"))
        self.ck_karaoke.setChecked(bib.karaoke(video_id))
        self.ck_karaoke.setVisible(self.imp and not bib.so_audio(video_id))
        v.addWidget(self.ck_karaoke)
        # a parte da letra (só nas importadas que não são vídeo de karaokê)
        self.caixa_letra = QWidget()
        vl = QVBoxLayout(self.caixa_letra)
        vl.setContentsMargins(0, 0, 0, 0)
        hb = QHBoxLayout()
        self.b_buscar = botao(t("letra_buscar"))
        self.b_buscar.clicked.connect(self._buscar)
        hb.addWidget(QLabel(f"<b>{t('letra_titulo')}</b>"))
        hb.addWidget(self.b_buscar)
        self.status = QLabel()
        self.status.setWordWrap(True)
        hb.addWidget(self.status, 1)
        vl.addLayout(hb)
        dica = QLabel(t("letra_dica"))
        dica.setWordWrap(True)
        dica.setStyleSheet("color:#555;")
        vl.addWidget(dica)
        self.texto = QPlainTextEdit(bib.letra(video_id))
        vl.addWidget(self.texto, 1)
        self.ck_cima = QCheckBox(t("letra_por_cima"))
        self.ck_cima.setToolTip(t("letra_por_cima_dica"))
        self.ck_cima.setChecked(bib.letra_por_cima(video_id))
        self.ck_cima.setVisible(not bib.so_audio(video_id))
        vl.addWidget(self.ck_cima)
        v.addWidget(self.caixa_letra, 1)
        self.lb_yt = QLabel(t("editar_so_nome"))
        self.lb_yt.setWordWrap(True)
        self.lb_yt.setStyleSheet("color:#555;")
        self.lb_yt.setVisible(not self.imp)
        v.addWidget(self.lb_yt)
        if not self.imp:
            v.addStretch(1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self._achou.connect(self._chegou)
        self.ck_karaoke.toggled.connect(lambda _c: self._ver_letra())
        self._ver_letra()
        if self._mostra_letra() and not self.texto.toPlainText().strip():
            QTimer.singleShot(0, self._buscar)

    def _mostra_letra(self) -> bool:
        return self.imp and not self.ck_karaoke.isChecked()

    def _ver_letra(self) -> None:
        self.caixa_letra.setVisible(self._mostra_letra())

    def _buscar(self) -> None:
        self._ver += 1
        ver, mus, art = self._ver, self.ed_mus.text().strip(), self.ed_art.text().strip()
        dur = float(self.bib.itens.get(self.vid, {}).get("duracao") or 0)
        self.status.setText("⏳ " + t("letra_buscando"))
        self.b_buscar.setEnabled(False)

        def rodar() -> None:
            try:
                self._achou.emit(ver, letra.buscar(mus, art, dur) or "", "")
            except Exception as e:  # noqa: BLE001
                self._achou.emit(ver, None, str(e)[:160])
        threading.Thread(target=rodar, daemon=True).start()

    def _chegou(self, ver: int, res, erro: str) -> None:
        if ver != self._ver:
            return
        self.b_buscar.setEnabled(True)
        if res is None:
            self.status.setText("⚠ " + t("letra_erro", e=erro))
        elif not res:
            self.status.setText(t("letra_nao_achou"))
        else:
            self.texto.setPlainText(res)
            self.status.setText(t("import_letra_sinc") if letra.sincronizada(res) else t("import_letra_texto"))

    def accept(self) -> None:
        d = self.bib.itens.get(self.vid, {})
        mus, art = self.ed_mus.text().strip(), self.ed_art.text().strip()
        if not mus:
            self.ed_mus.setFocus()
            return
        if mus != d.get("titulo") or art != d.get("canal", ""):
            self.bib.renomear(self.vid, mus, art)
        if self.imp:
            self.bib.definir_letra(self.vid, self.texto.toPlainText())
            if not self.bib.so_audio(self.vid):
                self.bib.definir_karaoke(self.vid, self.ck_karaoke.isChecked())
                self.bib.definir_letra_por_cima(self.vid, self.ck_cima.isChecked() and not self.ck_karaoke.isChecked())
        super().accept()


DialogoLetra = DialogoEditar      # nome antigo (v1.1)


# ---------------------------------------------------------------- configurações

class DialogoConfig(QDialog):
    def __init__(self, janela: "JanelaPrincipal") -> None:
        super().__init__(janela)
        self.janela = janela
        self.setWindowTitle(t("config"))
        self.setMinimumWidth(520)
        v = QVBoxLayout(self)
        f = QFormLayout()
        self.cb_idioma = QComboBox()
        for cod, nome in (("", t("auto")), ("pt", "Português"), ("en", "English")):
            self.cb_idioma.addItem(nome, cod)
        self.cb_idioma.setCurrentIndex(max(0, self.cb_idioma.findData(config.get("idioma"))))
        f.addRow(t("idioma") + ":", self.cb_idioma)
        self.cb_tela = QComboBox()
        self.cb_tela.addItem(t("auto"), "")
        for s in QApplication.screens():
            g = s.geometry()
            self.cb_tela.addItem(f"{s.name()}  ({g.width()}×{g.height()})", s.name())
        self.cb_tela.addItem(t("janela_teste"), "__janela__")
        self.cb_tela.setCurrentIndex(max(0, self.cb_tela.findData(config.get("tela_karaoke"))))
        f.addRow(t("tela_karaoke") + ":", self.cb_tela)
        self.cb_audio = QComboBox()
        for nome, desc in janela.tela2.lista_saidas_audio():
            self.cb_audio.addItem(desc, nome)
        self.cb_audio.setCurrentIndex(max(0, self.cb_audio.findData(config.get("audio_device"))))
        f.addRow(t("saida_audio") + ":", self.cb_audio)
        self.cb_qual = QComboBox()
        for h in (480, 720, 1080):
            self.cb_qual.addItem(f"{h}p", h)
        self.cb_qual.setCurrentIndex(max(0, self.cb_qual.findData(int(config.get("qualidade")))))
        f.addRow(t("qualidade") + ":", self.cb_qual)
        self.sp_cant = QSpinBox()
        self.sp_cant.setRange(0, 30)
        self.sp_cant.setValue(int(config.get("segundos_cantando")))
        f.addRow(t("seg_cantando") + ":", self.sp_cant)
        self.sp_prox = QSpinBox()
        self.sp_prox.setRange(0, 60)
        self.sp_prox.setValue(int(config.get("segundos_proximo")))
        f.addRow(t("seg_proximo") + ":", self.sp_prox)
        self.sp_painel = QSpinBox()
        self.sp_painel.setRange(0, 120)
        self.sp_painel.setValue(int(config.get("painel_inicio")))
        f.addRow(t("painel_inicio") + ":", self.sp_painel)
        self.cb_painel_qtd = QComboBox()
        for n in (3, 4, 5, 6):
            self.cb_painel_qtd.addItem(str(n), n)
        self.cb_painel_qtd.setCurrentIndex(max(0, self.cb_painel_qtd.findData(int(config.get("painel_qtd")))))
        f.addRow(t("painel_qtd") + ":", self.cb_painel_qtd)
        self.sp_atraso = QDoubleSpinBox()
        self.sp_atraso.setRange(-3.0, 3.0)
        self.sp_atraso.setSingleStep(0.05)
        self.sp_atraso.setDecimals(2)
        self.sp_atraso.setSuffix(" s")
        self.sp_atraso.setValue(float(config.get("atraso_equip") or 0.0))
        self.sp_atraso.setToolTip(t("atraso_equip_dica"))
        f.addRow(t("atraso_equip") + ":", self.sp_atraso)
        self.cb_rolagem = QComboBox()
        for k in rolagem.VELOCIDADES:
            self.cb_rolagem.addItem(t("rol_" + k), k)
        self.cb_rolagem.setCurrentIndex(max(0, self.cb_rolagem.findData(config.get("rolagem") or rolagem.PADRAO)))
        self.cb_rolagem.setToolTip(t("rolagem_dica"))
        f.addRow(t("rolagem") + ":", self.cb_rolagem)
        v.addLayout(f)
        self.ck_tada = QCheckBox(t("som_tada"))
        self.ck_tada.setChecked(bool(config.get("som_tada")))
        self.ck_marca = QCheckBox(t("marca_dagua"))
        self.ck_marca.setChecked(bool(config.get("marca_dagua")))
        self.ck_upd = QCheckBox(t("verificar_updates"))
        self.ck_upd.setChecked(bool(config.get("verificar_updates")))
        self.ck_gpu = QCheckBox(t("sem_gpu"))
        self.ck_gpu.setToolTip(t("sem_gpu_dica"))
        self.ck_gpu.setChecked(bool(config.get("navegador_sem_gpu")))
        self.ck_ia_gpu = QCheckBox(t("ia_gpu"))
        if separacao.gpu_disponivel():
            self.ck_ia_gpu.setToolTip(t("ia_gpu_dica"))
            self.ck_ia_gpu.setChecked(bool(config.get("ia_gpu")))
        else:
            self.ck_ia_gpu.setEnabled(False)
            self.ck_ia_gpu.setToolTip(t("ia_gpu_nao"))
        for c in (self.ck_tada, self.ck_marca, self.ck_upd, self.ck_gpu, self.ck_ia_gpu):
            v.addWidget(c)
        # a noite: limpar fila / nova noite (no quiosque ficam atrás do PIN das Configurações)
        hn = QHBoxLayout()
        self.b_limpar_fila = botao("🗑 " + t("limpar_fila"), dica=t("limpar_fila_dica"))
        self.b_limpar_fila.clicked.connect(self._limpar_fila)
        self.b_nova_noite = botao("🌙 " + t("nova_noite"), dica=t("nova_noite_dica"))
        self.b_nova_noite.clicked.connect(self._nova_noite)
        hn.addWidget(QLabel(f"<b>{t('noite')}</b>"))
        hn.addWidget(self.b_limpar_fila)
        hn.addWidget(self.b_nova_noite)
        hn.addStretch(1)
        v.addLayout(hn)
        lb_dn = QLabel(t("desfazer_dica"))
        lb_dn.setStyleSheet("color:#666; font-size:8pt;")
        v.addWidget(lb_dn)
        # quiosque
        self.ck_quiosque = QCheckBox(t("quiosque"))
        self.ck_quiosque.setToolTip(t("quiosque_dica"))
        self.ck_quiosque.setChecked(bool(config.get("quiosque")))
        v.addWidget(self.ck_quiosque)
        hp = QHBoxLayout()
        hp.setContentsMargins(22, 0, 0, 0)
        hp.addWidget(QLabel(t("pin") + ":"))
        self.lb_pin = QLabel()
        hp.addWidget(self.lb_pin)
        self.b_pin = botao(t("pin_definir"), dica=t("pin_dica"))
        self.b_pin.clicked.connect(self._definir_pin)
        self.b_pin_tirar = botao(t("pin_tirar"))
        self.b_pin_tirar.clicked.connect(self._tirar_pin)
        hp.addWidget(self.b_pin)
        hp.addWidget(self.b_pin_tirar)
        hp.addStretch(1)
        v.addLayout(hp)
        self._info_pin()
        # biblioteca
        gb = QFrame()
        gl = QVBoxLayout(gb)
        gl.setContentsMargins(0, 8, 0, 0)
        self.lb_bib = QLabel()
        self.lb_bib.setWordWrap(True)
        gl.addWidget(self.lb_bib)
        hb = QHBoxLayout()
        for txt, fn in ((t("abrir_pasta"), self._abrir), (t("mudar_pasta"), self._mudar), (t("limpar_bib"), self._limpar)):
            b = botao(txt)
            b.clicked.connect(fn)
            hb.addWidget(b)
            if fn == self._abrir:
                b.setEnabled(not caixas.quiosque())   # o gerenciador de arquivos ficaria preso por cima
        hb.addStretch(1)
        gl.addLayout(hb)
        hi = QHBoxLayout()          # importar do computador (no quiosque fica atrás do PIN, como tudo aqui)
        self.b_imp_arq = botao(t("importar_arquivos"), dica=t("importar_dica_botao"))
        self.b_imp_arq.clicked.connect(self._importar_arquivos)
        self.b_imp_pasta = botao(t("importar_pasta"), dica=t("importar_dica_botao"))
        self.b_imp_pasta.clicked.connect(self._importar_pasta)
        hi.addWidget(self.b_imp_arq)
        hi.addWidget(self.b_imp_pasta)
        hi.addStretch(1)
        gl.addLayout(hi)
        v.addWidget(QLabel(f"<b>{t('biblioteca')}</b>"))
        v.addWidget(gb)
        self._info_bib()
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self._salvar)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    def _limpar_fila(self) -> None:
        if self.janela.limpar_fila(self):
            self.b_limpar_fila.setText("✔ " + t("fila_limpa_curto"))
            self.b_limpar_fila.setEnabled(False)

    def _nova_noite(self) -> None:
        if self.janela.nova_noite(self):
            self.b_nova_noite.setText("✔ " + t("noite_nova_curto"))
            self.b_nova_noite.setEnabled(False)
            self.b_limpar_fila.setEnabled(False)

    def _info_pin(self) -> None:
        tem = caixas.tem_pin()
        self.lb_pin.setText(t("pin_com") if tem else t("pin_sem"))
        self.b_pin_tirar.setEnabled(tem)

    def _definir_pin(self) -> None:
        if caixas.definir_pin(self):
            caixas.informar(self, t("pin_salvo"))
        self._info_pin()

    def _tirar_pin(self) -> None:
        config.set("pin_hash", "")
        self._info_pin()
        caixas.informar(self, t("pin_tirado"))

    def _info_bib(self) -> None:
        b = self.janela.bib
        tam = b.tamanho_bytes() / 1e9
        self.lb_bib.setText(f"{b.pasta}\n{len(b.itens)} · {tam:.2f} GB")

    def _abrir(self) -> None:
        caixas.abrir_link(str(self.janela.bib.pasta))

    def _pasta_importar(self) -> str:
        d = config.get("pasta_importar") or ""
        return d if d and Path(d).is_dir() else str(Path.home())

    def _importar_arquivos(self) -> None:
        exts = " ".join(f"*{e} *{e.upper()}" for e in importar.EXTENSOES)
        fs = caixas.abrir_arquivos(self, t("importar_titulo"), self._pasta_importar(),
                                   f"{t('importar_filtro')} ({exts})")
        if fs:
            config.set("pasta_importar", str(Path(fs[0]).parent))
            self._importar([Path(f) for f in fs])

    def _importar_pasta(self) -> None:
        d = caixas.escolher_pasta(self, t("importar_titulo"), self._pasta_importar())
        if d:
            config.set("pasta_importar", d)
            self._importar([Path(d)])

    def _importar(self, entradas: list[Path]) -> None:
        dlg = DialogoImportar(self, self.janela.bib, entradas)
        caixas.executar(dlg)
        if dlg.importadas:
            self._info_bib()
            self.janela.biblioteca_mudou()

    def _mudar(self) -> None:
        d = caixas.escolher_pasta(self, t("mudar_pasta"), str(self.janela.bib.pasta))
        if d:
            self.janela.bib.mover_para(Path(d))
            config.set("pasta_biblioteca", d)
            self._info_bib()
            self.janela.aba_bib.atualizar()

    def _limpar(self) -> None:
        tam = f"{self.janela.bib.tamanho_bytes() / 1e9:.2f} GB"
        if caixas.perguntar(self, t("limpar_bib_ok", tam=tam)):
            self.janela.bib.limpar()
            self._info_bib()
            self.janela.aba_bib.atualizar()

    def _salvar(self) -> None:
        if self.cb_idioma.currentData() != config.get("idioma"):
            config.set("idioma", self.cb_idioma.currentData())
            caixas.informar(self, t("reiniciar_idioma"))
        tela_antes = config.get("tela_karaoke")
        config.set("tela_karaoke", self.cb_tela.currentData())
        if self.cb_audio.currentData() != config.get("audio_device"):
            self.janela.tela2.definir_saida_audio(self.cb_audio.currentData())
            self.janela.painel_sis.atualizar_agora()
        config.set("qualidade", self.cb_qual.currentData())
        config.set("segundos_cantando", self.sp_cant.value())
        config.set("segundos_proximo", self.sp_prox.value())
        config.set("painel_inicio", self.sp_painel.value())
        config.set("painel_qtd", int(self.cb_painel_qtd.currentData()))
        if abs(self.sp_atraso.value() - float(config.get("atraso_equip") or 0.0)) > 0.0001:
            config.set("atraso_equip", round(self.sp_atraso.value(), 2))
            if self.janela.fila.atual:
                self.janela.tela2.set_atraso(self.janela._atraso_total())
            self.janela._mostrar_atraso()
        config.set("rolagem", self.cb_rolagem.currentData())
        config.set("som_tada", self.ck_tada.isChecked())
        config.set("marca_dagua", self.ck_marca.isChecked())
        config.set("verificar_updates", self.ck_upd.isChecked())
        if self.ck_gpu.isChecked() != bool(config.get("navegador_sem_gpu")):
            config.set("navegador_sem_gpu", self.ck_gpu.isChecked())
            caixas.informar(self, t("sem_gpu_reiniciar"))
        if self.ck_ia_gpu.isEnabled():
            config.set("ia_gpu", self.ck_ia_gpu.isChecked())   # vale já na próxima música
        if tela_antes != self.cb_tela.currentData():
            self.janela.tela2.posicionar(self.janela.screen())
        ligou = self.ck_quiosque.isChecked() and not config.get("quiosque")
        if self.ck_quiosque.isChecked() != bool(config.get("quiosque")):
            config.set("quiosque", self.ck_quiosque.isChecked())
            self.janela.aplicar_quiosque()
        self.accept()
        if ligou:   # depois de fechar esta caixa (senão o aviso ficaria embaixo dela)
            QTimer.singleShot(0, lambda: caixas.informar(self.janela, t("quiosque_ligou")))


# ---------------------------------------------------------------- janela principal

class JanelaPrincipal(QMainWindow):
    _novidade = Signal(object)
    _upd_prog = Signal(int)
    _upd_fim = Signal(object, str)
    _entrou = Signal(list)                # músicas que chegaram pela pasta "entrada" (FurArte Separa)

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{NOME} by yoshirovr — v{VERSAO}")
        self.setWindowIcon(QIcon(caminhos.recurso("icone.png")))
        self.bib = Biblioteca()
        self.fila = Fila(self.bib)
        if not config.get("nomes_separados"):      # 1.3: separa artista e música das que já estavam baixadas
            for vid in self.bib.arrumar_nomes():
                d = self.bib.itens[vid]
                self.fila.renomear_musica(vid, d["titulo"], d.get("canal", ""))
            config.set("nomes_separados", True)
        self.minis = Miniaturas(self.bib)
        self.tela2 = Tela2()
        self.tela2.ao_tecla = self.tecla
        self.anunciado: str | None = None     # id do item cuja arte de "próximo" está na tela
        self._pulados: set[str] = set()       # quem esperava a IA quando o próximo foi chamado
        self._linhas: dict[str, tuple[QListWidgetItem, LinhaFila]] = {}
        self._focar: str | None = None       # linha que andou com ▲▼ (a lista rola só se ela sumir da vista)
        self._novidade_atual: atualizacao.Novidade | None = None
        self._sair_ok = False                 # já confirmou o Sair (o closeEvent deixa fechar)
        self._desf: tuple[list, list | None] | None = None   # o que o Limpar fila / Nova noite tirou
        self._desf_texto, self._desf_seg = "", 0
        self._timer_desf = QTimer(self)
        self._timer_desf.setInterval(1000)
        self._timer_desf.timeout.connect(self._tique_desfazer)
        caixas.registrar(self)
        self._montar()
        self.fila.mudou.connect(self._fila_mudou)
        self.fila.item_mudou.connect(self._item_mudou)
        self.tela2.terminou.connect(self._video_terminou)
        self.tela2.tempo.connect(self._tempo)
        self.tela2.estado_mudou.connect(self._atualizar_controles)
        self._novidade.connect(self._mostrar_novidade)
        self._upd_prog.connect(lambda p: self.lb_balao.setText(
            t("update_baixando", v=self._novidade_atual.versao if self._novidade_atual else "", p=p)))
        self._upd_fim.connect(self._update_baixado)
        self._fila_mudou()
        self._timer_previa = QTimer(self)
        self._timer_previa.timeout.connect(self._previa)
        self._timer_previa.start(333)
        # atalhos: o filtro fica só na janela nativa da tela principal (e não no app inteiro). Um filtro no app
        # inteiro recebe também os objetos internos do navegador (Chromium), e o PySide derrubava o app ao
        # olhar pra eles (Linux, PySide do sistema: segfault ao passar o mouse na página do YouTube)
        self._janela_atalhos = None
        geo = config.get("geometria")
        if geo:
            self.restoreGeometry(bytes.fromhex(geo))
        else:
            self.resize(1400, 860)
        QTimer.singleShot(200, self._depois_de_abrir)

    # ------------------------------------------------------------ montagem
    def _montar(self) -> None:
        central = QWidget()
        vc = QVBoxLayout(central)
        vc.setContentsMargins(0, 0, 0, 0)
        vc.setSpacing(0)
        self.cab = Cabecalho()
        b_conf = botao("⚙ " + t("config"))
        b_conf.clicked.connect(self.abrir_config)
        b_sobre = botao("? " + t("sobre"))
        b_sobre.clicked.connect(self._sobre)
        self.b_sair = botao(t("sair"), "panico", t("sair_dica"))
        self.b_sair.clicked.connect(self.sair)
        self.b_sair.setVisible(caixas.quiosque())
        self.painel_sis = PainelSistema()      # baterias, som e Wi-Fi do computador (só mostra)
        self.cab.botoes.addWidget(self.painel_sis)
        self.cab.vidro = self.painel_sis
        self.cab.botoes.addWidget(b_conf)
        self.cab.botoes.addWidget(b_sobre)
        self.cab.botoes.addWidget(self.b_sair)
        vc.addWidget(self.cab)

        # balão de atualização
        self.balao = QFrame()
        self.balao.setObjectName("balao")
        hb = QHBoxLayout(self.balao)
        hb.setContentsMargins(10, 6, 10, 6)
        self.lb_balao = QLabel()
        self.lb_balao.setStyleSheet("font-weight:bold;")
        self.b_upd = botao("⬇ " + t("update_agora"), "verde")
        self.b_upd.clicked.connect(self._atualizar_app)
        b_nov = botao(t("update_novidades"))
        b_nov.clicked.connect(lambda: self._novidade_atual and caixas.abrir_link(self._novidade_atual.pagina))
        self.b_nov = b_nov
        b_dep = botao(t("update_depois"))
        b_dep.clicked.connect(self.balao.hide)
        hb.addWidget(QLabel("ℹ"))
        hb.addWidget(self.lb_balao, 1)
        hb.addWidget(b_nov)
        hb.addWidget(b_dep)
        hb.addWidget(self.b_upd)
        self.balao.hide()
        wrap = QWidget()
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(8, 6, 8, 0)
        wl.addWidget(self.balao)
        # "Fila limpa · Desfazer" (Limpar fila / Nova noite nas Configurações)
        self.barra_desfazer = QFrame()
        self.barra_desfazer.setObjectName("balao")
        hd = QHBoxLayout(self.barra_desfazer)
        hd.setContentsMargins(10, 6, 10, 6)
        self.lb_desfazer = QLabel()
        self.lb_desfazer.setStyleSheet("font-weight:bold;")
        self.b_desfazer = botao("↶ " + t("desfazer"), "verde")
        self.b_desfazer.clicked.connect(self._desfazer_limpeza)
        b_dx = botao("✕")
        b_dx.clicked.connect(self._fim_desfazer)
        hd.addWidget(QLabel("🗑"))
        hd.addWidget(self.lb_desfazer, 1)
        hd.addWidget(self.b_desfazer)
        hd.addWidget(b_dx)
        self.barra_desfazer.hide()
        wl.addWidget(self.barra_desfazer)
        vc.addWidget(wrap)

        split = QSplitter(Qt.Horizontal)
        split.setHandleWidth(6)
        # esquerda: abas
        self.abas = QTabWidget()
        self.aba_busca = AbaBusca(self.bib, self.minis)
        self.aba_busca.adicionar.connect(self.pedir_adicionar)
        self.abas.addTab(self.aba_busca, "🔍 " + t("tab_busca"))
        self.aba_yt = None
        if TEM_WEB:
            self.aba_yt = AbaYouTube()
            self.aba_yt.adicionar.connect(self.pedir_adicionar)
            self.abas.addTab(self.aba_yt, "▶ " + t("tab_youtube"))
        self.aba_bib = AbaBiblioteca(self.bib, self.minis, self._video_tocando)
        self.aba_bib.adicionar.connect(self.pedir_adicionar)
        self.aba_bib.editada.connect(self._musica_editada)
        self.abas.addTab(self.aba_bib, "💾 " + t("tab_biblioteca"))
        self.aba_pessoas = AbaPessoas(self.fila)
        self.abas.addTab(self.aba_pessoas, "👥 " + t("tab_pessoas"))
        self.aba_hist = AbaHistorico(self.fila)
        self.aba_hist.cantar_de_novo.connect(self._cantar_de_novo)
        self.abas.addTab(self.aba_hist, "📜 " + t("tab_historico"))
        self.abas.currentChanged.connect(self._aba_mudou)
        if self.aba_yt is not None:
            # o navegador já entra na janela antes dela aparecer (e o YouTube já vai carregando): se ele só aparecesse
            # no clique da aba, o Qt recriava a janela inteira na hora (ela sumia e "reabria")
            self.abas.setCurrentWidget(self.aba_yt)
        esq = QWidget()
        le = QVBoxLayout(esq)
        le.setContentsMargins(8, 8, 2, 8)
        le.addWidget(self.abas)
        split.addWidget(esq)

        # direita: painel de tarefas XP
        painel = QFrame()
        painel.setObjectName("painel")
        lp = QVBoxLayout(painel)
        lp.setContentsMargins(10, 10, 10, 10)
        lp.setSpacing(10)
        cx_agora, va, _ = caixa_xp("🎤 " + t("agora"))
        topo = QHBoxLayout()
        self.lb_previa = QLabel()
        self.lb_previa.setObjectName("previa")
        self.lb_previa.setFixedSize(256, 144)
        self.lb_previa.setToolTip(t("previa"))
        topo.addWidget(self.lb_previa)
        info = QVBoxLayout()
        self.lb_cantor = QLabel(t("ninguem"))
        self.lb_cantor.setObjectName("cantor")
        self.lb_cantor.setWordWrap(True)
        self.lb_musica = QLabel("")
        self.lb_musica.setObjectName("musica_atual")
        self.lb_musica.setWordWrap(True)
        self.lb_aviso = QLabel("")
        self.lb_aviso.setObjectName("aviso")
        self.lb_aviso.setWordWrap(True)
        self.lb_aviso.hide()
        info.addWidget(self.lb_cantor)
        info.addWidget(self.lb_musica)
        info.addWidget(self.lb_aviso)
        info.addStretch(1)
        topo.addLayout(info, 1)
        va.addLayout(topo)
        ht = QHBoxLayout()
        self.lb_t = QLabel("0:00")
        self.sl_t = QSlider(Qt.Horizontal)
        self.sl_t.setRange(0, 1000)
        self.sl_t.sliderReleased.connect(lambda: self.tela2.buscar(self.sl_t.value() / 1000 * self.tela2.dur))
        self.lb_d = QLabel("0:00")
        ht.addWidget(self.lb_t)
        ht.addWidget(self.sl_t, 1)
        ht.addWidget(self.lb_d)
        va.addLayout(ht)
        hc = QHBoxLayout()
        self.b_principal = botao(t("chamar"), "verde")
        self.b_principal.setMinimumWidth(170)
        self.b_principal.clicked.connect(self.acao_principal)
        self.b_pular = botao("⏭ " + t("pular"), dica="N")
        self.b_pular.clicked.connect(self.pular)
        self.b_recomecar = botao("⟲ " + t("recomecar"))
        self.b_recomecar.clicked.connect(self.tela2.recomecar)
        self.b_voz = botao("🗣 " + t("voz_guia"), "voz", t("voz_guia_dica"))
        self.b_voz.setCheckable(True)
        self.b_voz.clicked.connect(self.tela2.set_voz_guia)
        hc.addWidget(self.b_principal, 1)
        hc.addWidget(self.b_pular)
        hc.addWidget(self.b_recomecar)
        hc.addWidget(self.b_voz)
        va.addLayout(hc)
        # começar sozinho depois de chamar o próximo (opcional)
        hauto = QHBoxLayout()
        lb_auto = QLabel("⏱ <b>" + t("comecar_sozinho") + "</b>")
        lb_auto.setToolTip(t("auto_dica"))
        self.cb_auto = QComboBox()
        self.cb_auto.setToolTip(t("auto_dica"))
        self.cb_auto.addItem(t("auto_off"), 0)
        for n in (5, 10, 15, 20, 30, 45, 60):
            self.cb_auto.addItem(t("auto_seg", n=n), n)
        self.cb_auto.setCurrentIndex(max(0, self.cb_auto.findData(int(config.get("comecar_sozinho") or 0))))
        self.cb_auto.currentIndexChanged.connect(self._mudou_auto)
        hauto.addWidget(lb_auto)
        hauto.addWidget(self.cb_auto)
        hauto.addStretch(1)
        # lista dos próximos do lado do vídeo, na TV (ligado = o tempo todo)
        self.b_painel = botao("📋 " + t("painel_botao"), dica=t("painel_botao_dica"))
        self.b_painel.setCheckable(True)
        self.b_painel.setChecked(self.tela2.painel_fixo)
        self.b_painel.clicked.connect(self._mudou_painel)
        hauto.addWidget(self.b_painel)
        va.addLayout(hauto)
        self._auto = QTimer(self)
        self._auto.setInterval(1000)
        self._auto.timeout.connect(self._tique_auto)
        self._auto_resta = 0
        htom = QHBoxLayout()
        htom.addWidget(QLabel(f"<b>{t('tom')}</b>"))
        # trava do tom da música tocando (libera aqui; trava de novo sozinha a cada música)
        self.b_trava = botao(t("tom_liberar"), "", t("tom_trava_dica"))
        self.b_trava.setCheckable(True)
        self.b_trava.toggled.connect(self._mudou_trava)
        fm = self.b_trava.fontMetrics()      # cabe o texto maior dos dois (travado/liberado)
        self.b_trava.setMinimumWidth(max(fm.horizontalAdvance(t("tom_liberar")),
                                         fm.horizontalAdvance(t("tom_liberado"))) + 34)
        self.b_tom_m = b_m = botao("♭ −", "tom", "↓")
        b_m.clicked.connect(lambda: self.mudar_tom_atual(-1))
        self.lb_tom = QLabel(fmt_tom(0))
        self.lb_tom.setObjectName("tom_valor")
        self.b_tom_p = b_p = botao("♯ +", "tom", "↑")
        b_p.clicked.connect(lambda: self.mudar_tom_atual(+1))
        htom.addWidget(self.b_trava)
        htom.addWidget(b_m)
        htom.addWidget(self.lb_tom)
        htom.addWidget(b_p)
        htom.addSpacing(12)
        htom.addWidget(QLabel(f"<b>{t('volume')}</b>"))
        self.sl_vol = QSlider(Qt.Horizontal)
        self.sl_vol.setRange(0, 150)
        self.sl_vol.setValue(100)
        self.sl_vol.valueChanged.connect(self._volume_atual)
        htom.addWidget(self.sl_vol, 1)
        va.addLayout(htom)
        # sincronia da música com a letra: equipamento (Configurações) + correção desta música (salva)
        hsinc = QHBoxLayout()
        hsinc.addWidget(QLabel(f"<b>{t('sincronia')}</b>"))
        self.b_letra_atr = botao(t("letra_atrasada"), "", t("letra_atrasada_dica"))
        self.b_letra_atr.clicked.connect(lambda: self.mudar_atraso(+0.05))
        self.b_letra_adi = botao(t("letra_adiantada"), "", t("letra_adiantada_dica"))
        self.b_letra_adi.clicked.connect(lambda: self.mudar_atraso(-0.05))
        self.lb_atraso = QLabel(fmt_seg(0))
        self.lb_atraso.setAlignment(Qt.AlignCenter)
        self.lb_atraso.setStyleSheet("font-weight:bold; color:#10307A; min-width:70px;")
        self.b_atraso_zero = botao("⟲", "", t("sincronia_zerar"))
        self.b_atraso_zero.setFixedWidth(34)
        self.b_atraso_zero.clicked.connect(lambda: self.mudar_atraso(None))
        hsinc.addWidget(self.b_letra_atr)
        hsinc.addWidget(self.lb_atraso)
        hsinc.addWidget(self.b_letra_adi)
        hsinc.addWidget(self.b_atraso_zero)
        hsinc.addStretch(1)
        va.addLayout(hsinc)
        self._atraso_musica = 0.0          # correção da música tocando (s)
        self._letra_app = False            # a música tocando usa a letra do app (importada)
        self._atraso_tmp: dict[str, float] = {}   # das que tocam da internet (não estão na biblioteca)
        self.b_panico = botao("🚨 " + t("panico"), "panico", t("panico_dica"))
        self.b_panico.setCheckable(True)
        self.b_panico.clicked.connect(self.panico)
        va.addWidget(self.b_panico)
        lp.addWidget(cx_agora)

        cx_fila, vf, self.lb_titulo_fila = caixa_xp("📋 " + t("fila"), "fila")
        self.lista = QListWidget()
        rolagem.aplicar(self.lista)
        self.lista.setObjectName("fila")
        self.lista.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.lista.setDragDropMode(QAbstractItemView.InternalMove)
        self.lista.setDefaultDropAction(Qt.MoveAction)
        self.lista.setSelectionMode(QAbstractItemView.SingleSelection)
        self.lista.model().rowsMoved.connect(self._arrastou)
        self.lista.itemDoubleClicked.connect(lambda it: self.editar_item(it.data(Qt.UserRole)))
        self.lb_vazia = QLabel(t("fila_vazia"))
        self.lb_vazia.setAlignment(Qt.AlignCenter)
        self.lb_vazia.setWordWrap(True)
        self.lb_vazia.setStyleSheet("color:#4B3FA8; padding:20px;")
        vf.addWidget(self.lb_vazia)
        vf.addWidget(self.lista, 1)
        lp.addWidget(cx_fila, 1)
        split.addWidget(painel)
        split.setStretchFactor(0, 5)
        split.setStretchFactor(1, 4)
        split.setSizes([760, 600])
        vc.addWidget(split, 1)
        self.setCentralWidget(central)
        self.statusBar().addWidget(QLabel(t("atalhos")))
        self.lb_status = QLabel()
        self.statusBar().addPermanentWidget(self.lb_status)

    def _ligar_atalhos(self) -> None:
        w = self.windowHandle()
        if w is not None and w is not self._janela_atalhos:
            w.installEventFilter(self)
            self._janela_atalhos = w

    def event(self, ev) -> bool:
        if ev.type() == QEvent.WinIdChange:      # a janela nativa foi recriada
            QTimer.singleShot(0, self._ligar_atalhos)
        return super().event(ev)

    def showEvent(self, ev) -> None:
        super().showEvent(ev)
        self._ligar_atalhos()
        if not getattr(self, "_ja_mostrou", False):
            self._ja_mostrou = True
            if self.aba_yt is not None:     # o navegador já foi desenhado uma vez: volta pra aba de busca
                QTimer.singleShot(0, lambda: self.abas.setCurrentWidget(self.aba_busca))

    def _depois_de_abrir(self) -> None:
        logging.getLogger("furarte").info("navegador YouTube: %s · mpv: %s · ffmpeg: %s · yt-dlp: %s · deno: %s",
                                          TEM_WEB, caminhos.achar_libmpv(), caminhos.achar_ffmpeg(),
                                          caminhos.achar_ytdlp(), caminhos.achar_deno())
        self.tela2.posicionar(self.screen())
        self.tela2.iniciar_mpv()
        self.tela2.mostrar_espera()
        self.activateWindow()
        self._atualizar_controles()
        if config.get("verificar_updates"):
            threading.Thread(target=self._verificar_update, daemon=True).start()
        threading.Thread(target=ytdlp.atualizar_ytdlp, daemon=True).start()
        # pasta "entrada": vídeos que o FurArte Separa manda ("Mandar pro Karaokê")
        self._entrando = False
        self._entrou.connect(self._ao_entrar)
        self._t_entrada = QTimer(self)
        self._t_entrada.setInterval(10_000)
        self._t_entrada.timeout.connect(self._olhar_entrada)
        self._t_entrada.start()
        self._olhar_entrada()

    def _olhar_entrada(self) -> None:
        if self._entrando or not entrada.pendentes():
            return
        self._entrando = True

        def rodar() -> None:
            try:
                feitas = entrada.processar(self.bib)
            except Exception:  # noqa: BLE001
                logging.getLogger("furarte").exception("pasta entrada")
                feitas = []
            self._entrou.emit(feitas)
        threading.Thread(target=rodar, daemon=True).start()

    def _ao_entrar(self, feitas: list) -> None:
        self._entrando = False
        if feitas:
            self.biblioteca_mudou()
            self.statusBar().showMessage("🎤 " + t("entrada_chegou", m=", ".join(feitas)), 8000)

    def _aba_mudou(self, i: int) -> None:
        if self.aba_yt is not None and self.abas.widget(i) is self.aba_yt:
            self.aba_yt.carregar()
            return
        if self.aba_yt is not None:
            self.aba_yt.sair()
        if self.abas.widget(i) is self.aba_bib:
            self.aba_bib.atualizar()

    # ------------------------------------------------------------ fila
    def pedir_adicionar(self, video_id: str, titulo: str, canal: str, duracao: int,
                        nome: str = "", tom: int = 0, modo_voz: str | None = None) -> None:
        d = self.bib.itens.get(video_id)
        if d:                       # já está na biblioteca: o nome de lá (já separado/corrigido)
            titulo, artista = d.get("titulo") or titulo, d.get("canal", "")
        else:                       # do YouTube: separa "Artista - Música" (o canal e a biblioteca ajudam)
            titulo, artista = nomes.separar(titulo, canal, self.bib.artistas())
        dlg = DialogoItem(self, self.fila, self.minis, video_id, titulo, nome=nome, tom=tom, modo_voz=modo_voz,
                          artista=artista)
        if caixas.executar(dlg) == QDialog.Accepted:
            v = dlg.valores()
            titulo = v["titulo"] or titulo
            self.fila.adicionar(Item(video_id=video_id, titulo=titulo, participante=v["participante"],
                                     canal=v["canal"], duracao=duracao, tom=v["tom"], sem_voz=v["sem_voz"],
                                     filtro_voz=v["filtro_voz"]))
            self._guardar_nome(video_id, titulo, v["canal"])

    def _guardar_nome(self, video_id: str, titulo: str, artista: str) -> None:
        """O nome/artista que quem adicionou corrigiu vale pra biblioteca e pra quem espera a mesma música."""
        d = self.bib.itens.get(video_id)
        if d and (d.get("titulo"), d.get("canal", "")) != (titulo, artista):
            self.bib.renomear(video_id, titulo, artista)
            self.aba_bib.atualizar()
            if not self.aba_busca.ed.text().strip():
                self.aba_busca._mostrar_biblioteca("")
        self.fila.renomear_musica(video_id, titulo, artista)

    def _cantar_de_novo(self, h: dict) -> None:
        info = self.bib.itens.get(h["video_id"], {})
        self.pedir_adicionar(h["video_id"], h["titulo"], info.get("canal") or "", int(info.get("duracao") or 0),
                             nome=h.get("participante") or "", tom=int(h.get("tom") or 0),
                             modo_voz="ia" if h.get("sem_voz") else "filtro" if h.get("filtro_voz") else "")

    def _video_tocando(self) -> str | None:
        return self.fila.atual.video_id if self.fila.atual else None

    def editar_item(self, item_id: str) -> None:
        it = self.fila.por_id(item_id)
        if not it:
            return
        dlg = DialogoItem(self, self.fila, self.minis, it.video_id, it.titulo, item=it)
        if caixas.executar(dlg) == QDialog.Accepted:
            v = dlg.valores()
            if not v["titulo"]:
                v["titulo"] = it.titulo
            self.fila.editar(item_id, **v)
            self.aba_bib.atualizar()
            if not self.aba_busca.ed.text().strip():
                self.aba_busca._mostrar_biblioteca("")
            if self.fila.atual and self.fila.atual.id == item_id:
                self.tela2.set_tom(it.tom)
                self.tela2.set_volume(it.volume)
            self._fila_mudou()

    def mudar_tom_item(self, item_id: str, d: int) -> None:
        it = self.fila.por_id(item_id)
        if it:
            self.fila.editar(item_id, tom=it.tom + d)

    def _ajustar_altura(self, item_id: str) -> None:
        par = self._linhas.get(item_id)      # a fila pode ter sido refeita antes (a linha velha já não existe)
        if par and par[0].sizeHint().height() != par[1].sizeHint().height():
            par[0].setSizeHint(QSize(1, par[1].sizeHint().height()))
            self.lista.doItemsLayout()       # a lista não refaz o layout sozinha quando muda a altura do item

    def mover_item(self, item_id: str, delta: int) -> None:
        """▲▼ da fila: a lista fica onde estava e só rola se a linha que andou sair da vista."""
        self._focar = item_id
        self.fila.mover(item_id, delta)

    def _restaurar_rolagem(self, pos: int, foco: str | None) -> None:
        self.lista.doItemsLayout()
        self.lista.verticalScrollBar().setValue(pos)
        par = self._linhas.get(foco or "")
        if par:
            self.lista.scrollToItem(par[0], QAbstractItemView.EnsureVisible)

    def _fila_mudou(self) -> None:
        # refazer as linhas não pode jogar a lista pro topo (a gente se perdia arrumando a ordem)
        pos = self.lista.verticalScrollBar().value()
        foco, self._focar = self._focar, None
        self.lista.blockSignals(True)
        self.lista.clear()
        self._linhas.clear()
        for n, it in enumerate(self.fila.itens, 1):
            li = QListWidgetItem()
            li.setData(Qt.UserRole, it.id)
            w = LinhaFila(self, it, n)
            # largura 1: a linha nunca passa da largura da lista (título longo quebra em vez de criar barra)
            w.ao_altura = lambda i=it.id: self._ajustar_altura(i)
            li.setSizeHint(QSize(1, w.sizeHint().height()))
            self.lista.addItem(li)
            self.lista.setItemWidget(li, w)
            self._linhas[it.id] = (li, w)
        self.lista.blockSignals(False)
        self._restaurar_rolagem(pos, foco)
        QTimer.singleShot(0, lambda: self._restaurar_rolagem(pos, foco))   # depois que as alturas das linhas assentam
        vazia = not self.fila.itens
        self.lb_vazia.setVisible(vazia)
        self.lista.setVisible(not vazia)
        self.lb_titulo_fila.setText(f"📋 {t('fila')} ({len(self.fila.itens)})")
        # o cartaz e a faixa "próximo" acompanham quem é o primeiro da fila agora
        prox = self.fila.proximo()
        self.tela2.definir_proximo(prox.participante if prox else "", prox.rotulo if prox else "")
        self._mandar_fila_tela()
        if self.anunciado and not self.tela2.tocando:
            if not prox:
                self.anunciado = None
                self.tela2.mostrar_espera()
            elif prox.id in self._pulados and self._anunciado_valido():
                pass        # já chamou o próximo pronto: quem esperava a IA canta depois dele
            elif prox.id != self.anunciado or (self.tela2.arte.nome, self.tela2.arte.musica, self.tela2.arte.artista) \
                    != (prox.participante, prox.titulo, prox.canal):
                self.anunciado = prox.id
                self.tela2.arte.mostrar_proximo(prox.participante, prox.titulo, prox.canal)
        self._atualizar_controles()

    def _item_mudou(self, item_id: str) -> None:
        it = self.fila.por_id(item_id)
        if it and item_id in self._linhas:
            self._linhas[item_id][1].atualizar(it)
        if it and self.fila.atual and it.id == self.fila.atual.id:
            self.lb_tom.setText(fmt_tom(it.tom))
        if it and it.estado == "pronto":
            self.aba_busca.atualizar_marcas()
            if self.abas.currentWidget() is self.aba_bib:
                self.aba_bib.atualizar()
        prox = self._item_anunciado()
        if prox and prox.id == item_id and self.anunciado == item_id:
            self.lb_tom.setText(fmt_tom(prox.tom))
            if (self.tela2.arte.nome, self.tela2.arte.musica, self.tela2.arte.artista) \
                    != (prox.participante, prox.titulo, prox.canal):
                self.tela2.arte.mostrar_proximo(prox.participante, prox.titulo, prox.canal)

    def _arrastou(self, *_a) -> None:
        ids = [self.lista.item(i).data(Qt.UserRole) for i in range(self.lista.count())]
        QTimer.singleShot(0, lambda: self.fila.reordenar(ids))   # reconstrói as linhas depois do drop

    # ------------------------------------------------------------ fluxo do karaokê
    def estado(self) -> str:
        if self.tela2.panico:
            return "panico"
        if self.tela2.tocando:
            return "pausado" if self.tela2.pausado else "tocando"
        if self.anunciado:
            return "anuncio"
        return "espera"

    def acao_principal(self) -> None:
        e = self.estado()
        if e == "espera" and self.fila.itens:
            self.anunciar()
        elif e == "anuncio":
            self.comecar()
        elif e == "tocando":
            self.tela2.pausar(True)
        elif e == "pausado":
            self.tela2.pausar(False)
        elif e == "panico":
            self.panico(False)

    def _anunciado_valido(self) -> bool:
        it = next((i for i in self.fila.itens if i.id == self.anunciado), None)
        return it is not None and not self.fila.esperando_voz(it)

    def _item_anunciado(self) -> Item | None:
        if self._anunciado_valido():
            return self.fila.por_id(self.anunciado)
        return self.fila.proximo()

    def anunciar(self) -> None:
        prox = self.fila.proximo()
        self._pulados = {i.id for i in self.fila.bloqueados()}
        if not prox:
            self.anunciado = None
            self.tela2.mostrar_espera()
        else:
            self.anunciado = prox.id
            self.tela2.mostrar_proximo(prox.participante, prox.titulo, prox.canal)
        self._iniciar_auto()
        self._atualizar_controles()

    # ------------------------------------------------------------ começar sozinho
    def _iniciar_auto(self) -> None:
        seg = int(config.get("comecar_sozinho") or 0)
        if seg > 0 and self.estado() == "anuncio":
            self._auto_resta = seg
            self._auto.start()
        else:
            self._parar_auto()
        self._mostrar_contagem()

    def _parar_auto(self) -> None:
        self._auto.stop()
        self._auto_resta = 0
        self._mostrar_contagem()

    def _mostrar_contagem(self) -> None:
        n = self._auto_resta if self._auto.isActive() else 0
        if self.tela2.arte.contagem != n:
            self.tela2.arte.contagem = n
            self.tela2.arte.update()
        if self.estado() == "anuncio":
            self.b_principal.setText("▶ " + (t("comecar_em", n=n) if n else t("comecar")))

    def _mandar_fila_tela(self) -> None:
        """Lista dos próximos pro painel do lado do vídeo (o próximo de verdade primeiro)."""
        prox = self.fila.proximo()
        ordem = ([prox] if prox else []) + [i for i in self.fila.itens if i is not prox]
        # horário previsto de cada um: o que falta da música de agora + as músicas antes + a troca entre cantores
        auto = int(config.get("comecar_sozinho") or 0)
        troca = auto + 20 if auto else TROCA_SEG
        lista, antes = [], 0
        for i in ordem:
            antes += troca
            lista.append((i.participante, i.rotulo, antes))
            dur = i.duracao or int(self.bib.itens.get(i.video_id, {}).get("duracao") or 0)
            antes += dur if dur > 0 else MUSICA_SEG
        self.tela2.definir_fila(lista, len(ordem))

    def _mudou_painel(self, ligar: bool) -> None:
        self.tela2.set_painel_fixo(ligar)
        self.b_painel.setChecked(self.tela2.painel_fixo)

    def _tique_auto(self) -> None:
        if self.estado() != "anuncio":     # alguém clicou Começar, apertou pânico etc.
            self._parar_auto()
            return
        self._auto_resta -= 1
        if self._auto_resta <= 0:
            self._parar_auto()
            self.comecar()
        else:
            self._mostrar_contagem()

    def _mudou_auto(self, _i: int) -> None:
        config.set("comecar_sozinho", int(self.cb_auto.currentData() or 0))
        if self.estado() == "anuncio":
            self._iniciar_auto()
        else:
            self._parar_auto()

    def comecar(self) -> None:
        self._parar_auto()
        it = self.fila.tirar_proximo(self.anunciado if self._anunciado_valido() else None)
        self.anunciado = None
        self._pulados = set()
        if not it:
            self._atualizar_controles()
            return
        arq = self.fila.arquivo_de(it)
        if arq:
            fonte, ganho = str(arq), self.bib.ganho(it.video_id)
            self.lb_aviso.hide()
        else:
            fonte, ganho = ytdlp.url_video(it.video_id), 0.0
            self.lb_aviso.setText("⚠ " + t("tocando_internet"))
            self.lb_aviso.show()
        sem_voz = self.fila.sem_voz_de(it) if (arq and it.sem_voz) else None
        # sem IA, ou pediu a IA mas ela não ficou pronta (tocando da internet, erro): tira a voz com o filtro
        filtro = it.filtro_voz or (it.sem_voz and not sem_voz)
        prox = self.fila.proximo()
        self.tela2.definir_proximo(prox.participante if prox else "", prox.rotulo if prox else "")
        self._mandar_fila_tela()
        self.b_trava.setChecked(False)          # cada música começa com o tom travado
        # importadas: só áudio = tela escura com a letra; vídeo com "letra por cima" = faixa embaixo.
        # Nelas os botões de sincronia mexem na letra (não na música).
        vid = it.video_id
        modo_letra = ("tela" if self.bib.so_audio(vid) and arq else
                      "faixa" if arq and self.bib.mostra_letra(vid) else "")
        self._letra_app = bool(modo_letra and self.bib.letra(vid))
        if self._letra_app:
            self._atraso_musica = self.bib.atraso_letra(vid)
        else:
            self._atraso_musica = self._atraso_tmp.get(vid, self.bib.atraso(vid))
        self.tela2.tocar(fonte, it.tom, it.volume, ganho, it.participante, it.titulo,
                         sem_voz=str(sem_voz) if sem_voz else None, ganho_sem_voz=self.bib.ganho_sem_voz(vid),
                         filtro_voz=filtro, atraso=self._atraso_total(),
                         letra=self.bib.letra(vid) if modo_letra else "", modo_letra=modo_letra,
                         atraso_letra=self._atraso_musica if self._letra_app else 0.0,
                         artista=it.canal)
        self.b_voz.setChecked(False)
        self.sl_vol.blockSignals(True)
        self.sl_vol.setValue(it.volume)
        self.sl_vol.blockSignals(False)
        self._atualizar_controles()

    def _video_terminou(self) -> None:
        self.fila.terminar_atual()
        self.lb_aviso.hide()
        self.anunciar()

    def pular(self) -> None:
        e = self.estado()
        if e in ("tocando", "pausado", "panico"):
            self.tela2.parar()
            self.b_panico.setChecked(False)
            self._video_terminou()
        elif e == "anuncio":   # pula quem foi chamado: vai pro fim da fila
            prox = self._item_anunciado()
            if prox and len(self.fila.itens) > 1:
                self.fila.mover(prox.id, len(self.fila.itens))
                self.anunciar()

    def panico(self, ligar: bool) -> None:
        self.b_panico.setChecked(ligar)
        if ligar:
            self._parar_auto()
        self.tela2.set_panico(ligar)
        if not ligar and not self.tela2.tocando:
            if self.anunciado:
                self.anunciar()
        self._atualizar_controles()

    def _mudou_trava(self, liberado: bool) -> None:
        self.b_trava.setText(t("tom_liberado") if liberado else t("tom_liberar"))
        self._atualizar_controles()

    def _atraso_total(self) -> float:
        """Atraso do áudio no mpv: o do equipamento + o da música (nas com letra do app a música não mexe)."""
        return float(config.get("atraso_equip") or 0.0) + (0.0 if self._letra_app else self._atraso_musica)

    def mudar_atraso(self, d: float | None) -> None:
        """Letra atrasada (+) / adiantada (−) / zerar (None): corrige a música tocando e guarda nela."""
        it = self.fila.atual
        if not it:
            return
        novo = 0.0 if d is None else max(-3.0, min(3.0, round(self._atraso_musica + d, 2)))
        self._atraso_musica = novo
        if self._letra_app:                 # letra desenhada pelo app: anda a letra, a música fica
            self.bib.definir_atraso_letra(it.video_id, novo)
            self.tela2.set_atraso_letra(novo)
            self._mostrar_atraso()
            return
        if not self.bib.definir_atraso(it.video_id, novo):
            self._atraso_tmp[it.video_id] = novo
        self.tela2.set_atraso(self._atraso_total())
        self._mostrar_atraso()

    def _mostrar_atraso(self) -> None:
        self.lb_atraso.setText(fmt_seg(self._atraso_musica))
        self.lb_atraso.setToolTip(t("sincronia_dica", e=fmt_seg(float(config.get("atraso_equip") or 0.0))))

    def mudar_tom_atual(self, d: int) -> None:
        if self.fila.atual and not self.b_trava.isChecked():
            self.statusBar().showMessage("🔒 " + t("tom_travado_msg"), 3500)
            return
        if self.fila.atual:
            it = self.fila.atual
            self.fila.editar(it.id, tom=it.tom + d)
            self.tela2.set_tom(it.tom)
            self.lb_tom.setText(fmt_tom(it.tom))
        elif self.anunciado and self.fila.proximo():
            self.mudar_tom_item(self.fila.proximo().id, d)
            self.lb_tom.setText(fmt_tom(self.fila.proximo().tom))

    def _volume_atual(self, v: int) -> None:
        if self.fila.atual:
            self.fila.editar(self.fila.atual.id, volume=v)
            self.tela2.set_volume(v)

    def _tempo(self, pos: float, dur: float) -> None:
        self.lb_t.setText(fmt_tempo(pos))
        self.lb_d.setText(fmt_tempo(dur))
        if dur > 0 and not self.sl_t.isSliderDown():
            self.sl_t.setValue(int(pos / dur * 1000))

    def _atualizar_controles(self) -> None:
        e = self.estado()
        b = self.b_principal
        if e == "espera" and self.fila.itens and not self.fila.proximo():
            b.setText("⏳ " + t("esperando_ia_botao"))      # todo mundo da fila esperando a IA
            b.setEnabled(False)
        elif e == "espera":
            b.setText("📣 " + t("chamar"))
            b.setEnabled(bool(self.fila.itens))
        elif e == "anuncio":
            n = self._auto_resta if self._auto.isActive() else 0
            b.setText("▶ " + (t("comecar_em", n=n) if n else t("comecar")))
            b.setEnabled(True)
        elif e == "tocando":
            b.setText("⏸ " + t("pausar"))
            b.setEnabled(True)
        elif e == "pausado":
            b.setText("▶ " + t("continuar"))
            b.setEnabled(True)
        else:
            b.setText("↩ " + t("voltar_video"))
            b.setEnabled(True)
        tocando = e in ("tocando", "pausado", "panico")
        self.b_pular.setEnabled(tocando or (e == "anuncio" and len(self.fila.itens) > 1))
        self.b_recomecar.setEnabled(tocando)
        self.b_voz.setEnabled(tocando and self.tela2.tem_sem_voz)
        self.b_voz.setChecked(self.tela2.voz_guia)
        if not tocando:
            bloq = self.fila.bloqueados()
            if bloq:
                self.lb_aviso.setText("🎤 " + t("aviso_ia", nomes=", ".join(i.participante for i in bloq)))
                self.lb_aviso.show()
            else:
                self.lb_aviso.hide()
        self.sl_t.setEnabled(tocando)
        self.sl_vol.setEnabled(self.fila.atual is not None)
        tocando_agora = self.fila.atual is not None
        self.b_trava.setEnabled(tocando_agora)
        pode_tom = (not tocando_agora or self.b_trava.isChecked()) and (tocando_agora or e == "anuncio")
        self.b_tom_m.setEnabled(pode_tom)
        self.b_tom_p.setEnabled(pode_tom)
        for b in (self.b_letra_atr, self.b_letra_adi, self.b_atraso_zero):
            b.setEnabled(tocando_agora)
        if not tocando_agora:
            self._atraso_musica = 0.0
            self._letra_app = False
        self._mostrar_atraso()
        self.b_panico.setChecked(e == "panico")
        if self.fila.atual and tocando:
            self.lb_cantor.setText(self.fila.atual.participante)
            self.lb_musica.setText("♪ " + self.fila.atual.titulo)
            self.lb_tom.setText(fmt_tom(self.fila.atual.tom))
        elif e == "anuncio" and self._item_anunciado():
            p = self._item_anunciado()
            self.lb_cantor.setText(t("anunciando", nome=p.participante))
            self.lb_musica.setText("♪ " + p.titulo)
            self.lb_tom.setText(fmt_tom(p.tom))
        else:
            self.lb_cantor.setText(t("ninguem"))
            self.lb_musica.setText("")
            self.lb_tom.setText(fmt_tom(0))
            self.lb_t.setText("0:00")
            self.lb_d.setText("0:00")
            self.sl_t.setValue(0)
        self._status()

    def _status(self) -> None:
        baixando = sum(1 for i in self.fila.itens if i.estado == "baixando")
        separando = sum(1 for i in self.fila.itens if i.estado == "separando")
        partes = ([f"⬇ {baixando}"] if baixando else []) + ([f"🎤 {separando}"] if separando else [])
        self.lb_status.setText("   ".join(partes))

    def _previa(self) -> None:
        if not self.isVisible():
            return
        img = self.tela2.previa(self.lb_previa.width())
        if img is not None and not img.isNull():
            self.lb_previa.setPixmap(QPixmap.fromImage(img).scaled(
                self.lb_previa.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self._status()

    # ------------------------------------------------------------ atalhos
    def eventFilter(self, obj, ev) -> bool:
        if obj is not self._janela_atalhos or ev.type() != QEvent.KeyPress:
            return False
        return self.tecla(ev)

    def tecla(self, ev) -> bool:
        """Atalhos do operador (janela principal e tela do karaokê). True = usou a tecla."""
        k = ev.key()
        if k == Qt.Key_F12:
            self.panico(not self.tela2.panico)
            return True
        if caixas.ativa():   # tem caixa aberta dentro da janela (quiosque): as teclas são dela
            return False
        # o foco na página do YouTube: as teclas são da página (e não pega o widget de dentro do navegador,
        # que é do Chromium e derruba o PySide; hasFocus segue o "focus proxy" sem passar ele pro Python)
        if self.aba_yt is not None and self.aba_yt.view.hasFocus():
            return False
        foco = QApplication.focusWidget()
        if isinstance(foco, (QLineEdit, QComboBox, QAbstractSpinBox)):
            return False
        if ev.modifiers() & (Qt.ControlModifier | Qt.AltModifier):
            return False
        if k == Qt.Key_Space:
            if self.b_principal.isEnabled():
                self.acao_principal()
            return True
        if k == Qt.Key_Up:
            self.mudar_tom_atual(+1)
            return True
        if k == Qt.Key_Down:
            self.mudar_tom_atual(-1)
            return True
        if k == Qt.Key_N:
            self.pular()
            return True
        if k == Qt.Key_P:
            self._mudou_painel(not self.tela2.painel_fixo)
            return True
        if k == Qt.Key_V:
            if self.b_voz.isEnabled():
                self.tela2.set_voz_guia(not self.tela2.voz_guia)
            return True
        return False

    # ------------------------------------------------------------ atualização do app
    def _verificar_update(self) -> None:
        try:
            nov = atualizacao.verificar()
        except Exception:  # noqa: BLE001 - sem internet / sem release ainda
            return
        if nov and nov.versao != config.get("pular_versao"):
            self._novidade.emit(nov)

    def _mostrar_novidade(self, nov: atualizacao.Novidade) -> None:
        self._novidade_atual = nov
        self.lb_balao.setText(t("update_tem", v=nov.versao))
        self.b_upd.setEnabled(True)
        self.balao.show()

    def _atualizar_app(self) -> None:
        nov = self._novidade_atual
        if not nov:
            return
        if atualizacao.modo() == "fonte":
            caixas.informar(self, t("update_fonte"))
            caixas.abrir_link(nov.pagina)
            return
        self.b_upd.setEnabled(False)

        def rodar() -> None:
            try:
                fn = atualizacao.aplicar(nov, lambda f: self._upd_prog.emit(int(f * 100)))
                self._upd_fim.emit(fn, "")
            except Exception as e:  # noqa: BLE001
                self._upd_fim.emit(None, str(e))
        threading.Thread(target=rodar, daemon=True).start()

    def _update_baixado(self, fn, erro: str) -> None:
        if erro or fn is None:
            self.lb_balao.setText(t("update_erro", e=erro))
            self.b_upd.setEnabled(True)
            return
        self.lb_balao.setText(t("update_ok"))
        self._fechar_de_vez()
        fn()
        QApplication.instance().exit(0)

    # ------------------------------------------------------------ fechar
    def _sobre(self) -> None:
        caixas.sobre(self, f"<h3>{NOME} by yoshirovr</h3><p>v{VERSAO}</p>"
                           f"<p>{t('sobre_novidades').replace(chr(10), '<br>')}</p>"
                           f"<p><a href='{SITE}'>{SITE}</a></p>"
                           "<p>GPL-3.0 · mpv · yt-dlp · FFmpeg · Qt</p>")

    # ------------------------------------------------------------ limpar fila / nova noite (com desfazer)
    def limpar_fila(self, parent=None) -> bool:
        parent = parent or self
        n = len(self.fila.itens)
        if not n:
            caixas.informar(parent, t("fila_ja_vazia"))
            return False
        if not caixas.perguntar(parent, t("limpar_fila_ok", n=n)):
            return False
        self._oferecer_desfazer(t("fila_limpa", n=n), self.fila.limpar(), None)
        return True

    def nova_noite(self, parent=None) -> bool:
        parent = parent or self
        n, h = len(self.fila.itens), len(self.fila.historico)
        botoes = ([t("nova_noite_exportar")] if h else []) + [t("nova_noite_sim")]
        i = caixas.escolher(parent, t("nova_noite_ok", n=n, h=h), botoes)
        if i < 0:
            return False
        if h and i == 0 and not self.aba_hist._exportar():
            return False
        self._oferecer_desfazer(t("noite_nova", n=n, h=h), self.fila.limpar(), self.fila.limpar_historico())
        return True

    def _oferecer_desfazer(self, texto: str, itens: list, hist: list | None) -> None:
        self._desf = (itens, hist)
        self._desf_texto, self._desf_seg = texto, 20
        self._mostrar_desfazer()
        self.barra_desfazer.show()
        self._timer_desf.start()

    def _mostrar_desfazer(self) -> None:
        self.lb_desfazer.setText(f"{self._desf_texto}  ·  {t('desfazer_em', s=self._desf_seg)}")

    def _tique_desfazer(self) -> None:
        # o tempo só corre com a janela livre (não conta enquanto as Configurações estão abertas)
        if caixas.ativa() or QApplication.activeModalWidget() is not None:
            return
        self._desf_seg -= 1
        if self._desf_seg <= 0:
            self._fim_desfazer()
        else:
            self._mostrar_desfazer()

    def _fim_desfazer(self) -> None:
        self._timer_desf.stop()
        self._desf = None
        self.barra_desfazer.hide()

    def _desfazer_limpeza(self) -> None:
        if self._desf:
            itens, hist = self._desf
            if itens:
                self.fila.restaurar(itens)
            if hist:
                self.fila.restaurar_historico(hist)
            self.statusBar().showMessage("↶ " + t("desfeito"), 3500)
        self._fim_desfazer()

    def abrir_config(self) -> None:
        if caixas.quiosque() and not caixas.pedir_pin(self):
            return
        caixas.executar(DialogoConfig(self))

    def _musica_editada(self, video_id: str) -> None:
        """✏ Editar… mudou uma música: quem está esperando na fila (e a TV) passa a usar o nome novo."""
        d = self.bib.itens.get(video_id)
        if d:
            self.fila.renomear_musica(video_id, d["titulo"], d.get("canal", ""))
        if not self.aba_busca.ed.text().strip():
            self.aba_busca._mostrar_biblioteca("")

    def biblioteca_mudou(self) -> None:
        """Entrou música nova (importada): atualiza a aba Biblioteca e a lista da Busca."""
        self.aba_bib.atualizar()
        if not self.aba_busca.ed.text().strip():
            self.aba_busca._mostrar_biblioteca("")

    def aplicar_quiosque(self) -> None:
        """Liga/desliga o modo quiosque na hora (tela cheia, botão Sair, sem links pra fora)."""
        q = caixas.quiosque()
        self.b_sair.setVisible(q)
        self.b_nov.setVisible(not q)
        if q:
            self.showFullScreen()
        elif self.isFullScreen():
            self.showNormal()

    def sair(self) -> None:
        """Botão ⏻ Sair (e Alt+F4 no quiosque): confirma e pede o PIN."""
        if caixas.ativa():
            return
        if not caixas.perguntar(self, t("sair_ok_quiosque" if caixas.quiosque() else "sair_ok")):
            return
        if caixas.quiosque() and not caixas.pedir_pin(self):
            return
        self._sair_ok = True
        self.close()

    def _fechar_de_vez(self) -> None:
        if not caixas.quiosque():   # no quiosque a janela é tela cheia: não guarda isso como tamanho
            config.set("geometria", bytes(self.saveGeometry()).hex())
        self.fila.salvar()
        self.painel_sis.parar()
        self.tela2._pode_fechar = True
        self.tela2.encerrar()
        self.tela2.close()

    def closeEvent(self, ev) -> None:
        if not self._sair_ok:
            if caixas.quiosque():   # Alt+F4 / fechar a janela: passa pelo mesmo Sair (confirma + PIN)
                ev.ignore()
                QTimer.singleShot(0, self.sair)
                return
            if self.tela2.tocando and not caixas.perguntar(self, t("sair_ok")):
                ev.ignore()
                return
        self._fechar_de_vez()
        ev.accept()
        QApplication.instance().exit(0)
