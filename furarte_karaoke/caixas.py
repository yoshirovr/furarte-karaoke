"""Diálogos do app. No modo quiosque eles abrem DENTRO da janela principal (caixa no centro, fundo escurecido):
num quiosque (cage) toda janela nova vira tela cheia, então um diálogo de verdade ocuparia a tela toda.

Fora do quiosque tudo continua como janela normal do sistema.
"""
from __future__ import annotations

import hashlib
import webbrowser
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QEvent, QEventLoop, QObject, QRegularExpression, QSize, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QRegularExpressionValidator
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QFrame, QGridLayout, QInputDialog, QLabel,
                               QLineEdit, QMessageBox, QPushButton, QVBoxLayout, QWidget)

from . import NOME, config
from .textos import t

_janela: QWidget | None = None
_camadas: list["Camada"] = []


def registrar(janela: QWidget) -> None:
    """A janela principal (onde as caixas aparecem no quiosque)."""
    global _janela
    _janela = janela


def quiosque() -> bool:
    return bool(config.get("quiosque"))


def ativa() -> bool:
    """Tem alguma caixa aberta dentro da janela (os atalhos do operador ficam quietos)."""
    return bool(_camadas)


def atual() -> QDialog | None:
    """O diálogo da caixa de cima (pros testes)."""
    return _camadas[-1].dlg if _camadas else None


class _Redimensiona(QObject):
    def __init__(self, camada: "Camada") -> None:
        super().__init__(camada)
        self.camada = camada

    def eventFilter(self, obj, ev) -> bool:   # filtro só na janela principal (nunca no app inteiro)
        if ev.type() == QEvent.Resize:
            self.camada.setGeometry(obj.rect())
        return False


class Camada(QWidget):
    """Fundo escuro por cima da janela inteira, com a caixa do diálogo no centro."""

    def __init__(self, janela: QWidget, dlg: QDialog) -> None:
        super().__init__(janela)
        self.dlg = dlg
        self.setGeometry(janela.rect())
        g = QGridLayout(self)
        moldura = QFrame()
        moldura.setObjectName("moldura_caixa")
        moldura.setStyleSheet("#moldura_caixa { background:#ECE9D8; border:2px solid #0A246A; border-radius:8px; }")
        v = QVBoxLayout(moldura)
        v.setContentsMargins(0, 0, 0, 8)
        v.setSpacing(4)
        titulo = QLabel(dlg.windowTitle() or NOME)
        titulo.setStyleSheet("background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #0A246A, stop:1 #3A6EA5);"
                             "color:white; font-weight:bold; padding:6px 10px;"
                             "border-top-left-radius:6px; border-top-right-radius:6px;")
        v.addWidget(titulo)
        if dlg.testAttribute(Qt.WA_Resized):   # quem pediu um tamanho (lista de importar, seletor…): vale aqui
            # dentro do layout o resize() some; vira o mínimo, sem passar da janela
            dlg.setMinimumSize(dlg.size().boundedTo(janela.size() - QSize(60, 90)))
        dlg.setParent(moldura, Qt.Widget)
        v.addWidget(dlg)
        g.addWidget(moldura, 1, 1)
        g.setRowStretch(0, 1)
        g.setRowStretch(2, 1)
        g.setColumnStretch(0, 1)
        g.setColumnStretch(2, 1)
        janela.installEventFilter(_Redimensiona(self))

    def paintEvent(self, _ev) -> None:
        QPainter(self).fillRect(self.rect(), QColor(0, 0, 0, 150))

    def mousePressEvent(self, ev) -> None:   # clique fora da caixa não passa pra janela de trás
        ev.accept()


def executar(dlg: QDialog) -> int:
    """dlg.exec(), mas dentro da janela principal no quiosque."""
    if not (quiosque() and _janela is not None and _janela.isVisible()):
        return dlg.exec()
    camada = Camada(_janela, dlg)
    _camadas.append(camada)
    laco = QEventLoop()
    dlg.finished.connect(laco.quit)
    camada.show()
    camada.raise_()
    dlg.show()
    dlg.setFocus(Qt.OtherFocusReason)
    dlg.focusNextChild()
    try:
        laco.exec()
    finally:
        _camadas.remove(camada)
        camada.hide()
        dlg.hide()
        dlg.setParent(None)       # quem chamou ainda lê o diálogo (valores, botão clicado) depois daqui
        camada.deleteLater()
    return dlg.result()


# ------------------------------------------------------------ atalhos pros diálogos de sempre
def _caixa(parent, icone, titulo: str, texto: str, botoes) -> QMessageBox:
    cx = QMessageBox(icone, titulo, texto, botoes, parent)
    cx.setTextFormat(Qt.AutoText)
    return cx


def perguntar(parent, texto: str, titulo: str = NOME) -> bool:
    cx = _caixa(parent, QMessageBox.Question, titulo, texto, QMessageBox.Yes | QMessageBox.No)
    cx.setDefaultButton(QMessageBox.No)
    executar(cx)
    return cx.clickedButton() is cx.button(QMessageBox.Yes)


def escolher(parent, texto: str, botoes: list[str], titulo: str = NOME) -> int:
    """Pergunta com botões próprios (+ Cancelar). Devolve o índice do botão ou -1."""
    cx = _caixa(parent, QMessageBox.Question, titulo, texto, QMessageBox.NoButton)
    bs = [cx.addButton(b, QMessageBox.AcceptRole) for b in botoes]
    cx.addButton(QMessageBox.Cancel)
    cx.setDefaultButton(cx.button(QMessageBox.Cancel))
    executar(cx)
    c = cx.clickedButton()
    return next((n for n, b in enumerate(bs) if b is c), -1)


def informar(parent, texto: str, titulo: str = NOME, aviso: bool = False) -> None:
    cx = _caixa(parent, QMessageBox.Warning if aviso else QMessageBox.Information, titulo, texto, QMessageBox.Ok)
    executar(cx)


def sobre(parent, html: str) -> None:
    cx = _caixa(parent, QMessageBox.Information, NOME, html, QMessageBox.Ok)
    cx.setIconPixmap(parent.windowIcon().pixmap(64, 64))
    if quiosque():   # no quiosque não abre o navegador do sistema (ficaria preso em tela cheia por cima)
        cx.setTextInteractionFlags(Qt.NoTextInteraction)
    executar(cx)


def pedir_texto(parent, titulo: str, rotulo: str, texto: str = "") -> tuple[str, bool]:
    dlg = QInputDialog(parent)
    dlg.setWindowTitle(titulo)
    dlg.setLabelText(rotulo)
    dlg.setTextEchoMode(QLineEdit.Normal)
    dlg.setTextValue(texto)
    ok = executar(dlg) == QDialog.Accepted
    return dlg.textValue(), ok


def salvar_arquivo(parent, titulo: str, caminho: str, filtro: str) -> str:
    if not quiosque():
        return QFileDialog.getSaveFileName(parent, titulo, caminho, filtro)[0]
    dlg = QFileDialog(parent, titulo, caminho, filtro)
    dlg.setOption(QFileDialog.DontUseNativeDialog, True)   # a do sistema seria outra janela (tela cheia)
    dlg.setAcceptMode(QFileDialog.AcceptSave)
    dlg.selectFile(Path(caminho).name)
    dlg.resize(760, 460)
    if executar(dlg) == QDialog.Accepted and dlg.selectedFiles():
        return dlg.selectedFiles()[0]
    return ""


def abrir_arquivos(parent, titulo: str, inicial: str, filtro: str) -> list[str]:
    if not quiosque():
        return QFileDialog.getOpenFileNames(parent, titulo, inicial, filtro)[0]
    dlg = QFileDialog(parent, titulo, inicial, filtro)
    dlg.setOption(QFileDialog.DontUseNativeDialog, True)
    dlg.setFileMode(QFileDialog.ExistingFiles)
    dlg.resize(760, 460)
    if executar(dlg) == QDialog.Accepted:
        return dlg.selectedFiles()
    return []


def escolher_pasta(parent, titulo: str, inicial: str) -> str:
    if not quiosque():
        return QFileDialog.getExistingDirectory(parent, titulo, inicial)
    dlg = QFileDialog(parent, titulo, inicial)
    dlg.setOption(QFileDialog.DontUseNativeDialog, True)
    dlg.setFileMode(QFileDialog.Directory)
    dlg.setOption(QFileDialog.ShowDirsOnly, True)
    dlg.resize(760, 460)
    if executar(dlg) == QDialog.Accepted and dlg.selectedFiles():
        return dlg.selectedFiles()[0]
    return ""


def abrir_link(url: str) -> bool:
    """Abre no navegador/gerenciador de arquivos do sistema, menos no quiosque."""
    if quiosque():
        return False
    if url.startswith(("http://", "https://")):
        return webbrowser.open(url)
    return QDesktopServices.openUrl(QUrl.fromLocalFile(url))


# ------------------------------------------------------------ PIN do quiosque
def _hash_pin(pin: str) -> str:
    return hashlib.sha256(("furarte:" + pin).encode("utf-8")).hexdigest()


def tem_pin() -> bool:
    return bool(config.get("pin_hash"))


class DialogoPin(QDialog):
    """Campo de PIN com teclado numérico na tela (o quiosque pode não ter teclado à mão).
    conferir(pin) devolve "" se está certo ou o texto do erro (a caixa continua aberta)."""

    def __init__(self, parent, rotulo: str, conferir: Callable[[str], str]) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("pin"))
        self.conferir = conferir
        v = QVBoxLayout(self)
        lb = QLabel(rotulo)
        lb.setAlignment(Qt.AlignCenter)
        lb.setStyleSheet("font-weight:bold; font-size:12pt;")
        v.addWidget(lb)
        self.ed = QLineEdit()
        self.ed.setEchoMode(QLineEdit.Password)
        self.ed.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{0,8}"), self.ed))
        self.ed.setAlignment(Qt.AlignCenter)
        self.ed.setStyleSheet("font-size:20pt; letter-spacing:6px; padding:4px;")
        self.ed.returnPressed.connect(self.ok)
        v.addWidget(self.ed)
        self.lb_erro = QLabel()
        self.lb_erro.setAlignment(Qt.AlignCenter)
        self.lb_erro.setStyleSheet("color:#B3261E; font-weight:bold;")
        self.lb_erro.hide()
        v.addWidget(self.lb_erro)
        g = QGridLayout()
        teclas = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "⌫", "0", "OK"]
        for i, tx in enumerate(teclas):
            b = QPushButton(tx)
            b.setFixedSize(72, 54)
            b.setFocusPolicy(Qt.NoFocus)
            b.setStyleSheet("font-size:16pt; font-weight:bold;")
            b.setCursor(Qt.PointingHandCursor)
            if tx == "OK":
                b.setProperty("tipo", "verde")
                b.clicked.connect(self.ok)
            elif tx == "⌫":
                b.clicked.connect(self.ed.backspace)
            else:
                b.clicked.connect(lambda _=False, d=tx: self.ed.insert(d))
            g.addWidget(b, i // 3, i % 3)
        v.addLayout(g)
        bb = QDialogButtonBox(QDialogButtonBox.Cancel)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.ed.setFocus()

    def showEvent(self, ev) -> None:
        super().showEvent(ev)
        self.ed.setFocus()

    def ok(self) -> None:
        erro = self.conferir(self.ed.text())
        if erro:
            self.lb_erro.setText(erro)
            self.lb_erro.show()
            self.ed.clear()
            self.ed.setFocus()
            return
        self.accept()

    def pin(self) -> str:
        return self.ed.text()


def pedir_pin(parent) -> bool:
    """True se não tem PIN ou se digitaram o certo."""
    if not tem_pin():
        return True
    dlg = DialogoPin(parent, t("pin_digite"),
                     lambda p: "" if _hash_pin(p) == config.get("pin_hash") else t("pin_errado"))
    return executar(dlg) == QDialog.Accepted


def definir_pin(parent) -> bool:
    d1 = DialogoPin(parent, t("pin_novo"), lambda p: "" if 4 <= len(p) <= 8 else t("pin_curto"))
    if executar(d1) != QDialog.Accepted:
        return False
    pin = d1.pin()
    d2 = DialogoPin(parent, t("pin_repita"), lambda p: "" if p == pin else t("pin_diferente"))
    if executar(d2) != QDialog.Accepted:
        return False
    config.set("pin_hash", _hash_pin(pin))
    return True
