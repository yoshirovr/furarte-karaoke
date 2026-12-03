"""Teste dos atalhos de teclado (F12, Espaço, N…) sem o filtro de eventos do app inteiro.

python tools/teste_atalhos.py
Manda teclas pra janela principal e pra tela do karaokê, confere que o pânico liga/desliga, que digitar num
campo de texto não dispara atalho e que, com o foco na página do YouTube, as teclas ficam com a página.
Também passa o mouse por cima da página (era o que derrubava o app no Linux com o filtro antigo).
"""
import faulthandler
import os
import sys

faulthandler.dump_traceback_later(120, exit=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("FURARTE_DATA", os.path.join(os.environ.get("TEMP", "/tmp"), "furarte_teste_atalhos"))

import logging  # noqa: E402

logging.basicConfig(level=logging.INFO, format="log: %(message)s")
if sys.platform.startswith("linux"):
    import furarte_karaoke.app  # noqa: E402,F401  (as variáveis de ambiente do app: xcb etc.)
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--disable-gpu --disable-gpu-compositing" +         (" --no-sandbox" if os.geteuid() == 0 else "")
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
SO_MOUSE = os.environ.get("FURARTE_SO_MOUSE") == "1"   # pra rodar numa versão antiga: só passa o mouse na página

from PySide6.QtCore import QPoint, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QCursor  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from furarte_karaoke import config, estilo, textos  # noqa: E402

textos.definir_idioma("pt")
config.set("tela_karaoke", "__janela__")
config.set("verificar_updates", False)
QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
app = QApplication(sys.argv)
app.setStyleSheet(estilo.folha())

from furarte_karaoke.gui import JanelaPrincipal  # noqa: E402

j = JanelaPrincipal()
j.resize(1300, 800)
j.show()
pulos = []
j.pular = lambda: pulos.append(1)
print("navegador:", j.aba_yt is not None, flush=True)
falhas = []


def conferir(cond, msg):
    print(("ok   " if cond else "FALHA ") + msg, flush=True)
    if not cond:
        falhas.append(msg)


def teste():
    if SO_MOUSE:
        j.abas.setCurrentWidget(j.aba_yt)
        QTimer.singleShot(1500, teste_web)
        return
    w = j.windowHandle()
    conferir(j._janela_atalhos is w, "filtro está na janela nativa da principal")
    j.activateWindow()
    j.b_principal.setFocus()
    QTest.keyClick(w, Qt.Key_F12)
    conferir(j.tela2.panico, "F12 liga o pânico")
    QTest.keyClick(w, Qt.Key_F12)
    conferir(not j.tela2.panico, "F12 desliga o pânico")
    QTest.keyClick(w, Qt.Key_N)
    conferir(len(pulos) == 1, "N pula")
    from PySide6.QtWidgets import QLineEdit
    campos = [c for c in j.aba_busca.findChildren(QLineEdit) if c.isVisible()]
    if campos:
        campos[0].setFocus()
        QTest.keyClick(w, Qt.Key_N)
        conferir(len(pulos) == 1 and "n" in campos[0].text().lower(), "N num campo de texto vira letra")
        campos[0].clear()
    # tela do karaokê com o foco
    QTest.keyClick(j.tela2, Qt.Key_F12)
    conferir(j.tela2.panico, "F12 na tela do karaokê liga o pânico")
    QTest.keyClick(j.tela2, Qt.Key_F12)
    conferir(not j.tela2.panico, "F12 na tela do karaokê desliga")
    if j.aba_yt is not None:
        j.abas.setCurrentWidget(j.aba_yt)
        QTimer.singleShot(1500, teste_web)
    else:
        print("sem navegador: pulando a parte do YouTube", flush=True)
        fim()


def teste_web():
    w = j.windowHandle()
    v = j.aba_yt.view
    # passa o mouse por cima da página várias vezes (hover nos itens internos do Chromium)
    c = v.mapToGlobal(v.rect().center())
    for dx in range(-200, 201, 40):
        QCursor.setPos(c + QPoint(dx, dx // 2))
        QTest.mouseMove(v, v.rect().center() + QPoint(dx, dx // 3))
        app.processEvents()
    if SO_MOUSE:
        print("passou o mouse na página sem cair", flush=True)
        fim()
        return
    v.setFocus()
    app.processEvents()
    QTest.keyClick(w, Qt.Key_N)
    conferir(len(pulos) == 1, "com o foco na página, N fica com a página")
    QTest.keyClick(w, Qt.Key_F12)
    conferir(j.tela2.panico, "F12 funciona mesmo com o foco na página")
    QTest.keyClick(w, Qt.Key_F12)
    fim()


def fim():
    print("FALHAS:", falhas if falhas else "nenhuma", flush=True)
    app.exit(1 if falhas else 0)


QTimer.singleShot(2500, teste)
sys.exit(app.exec())
