"""Teste da v0.1.9: modo quiosque (tela cheia, caixas dentro da janela, Sair com confirmação e PIN, Configurações
com PIN, Alt+F4 passa pelo Sair) e a alça ≡ da fila.

python tools/teste_quiosque.py <pasta_saida> <video_id>
"""
import faulthandler
import os
import sys

faulthandler.dump_traceback_later(150, exit=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("FURARTE_DATA", os.path.join(os.environ.get("TEMP", "/tmp"), "furarte_teste_gui"))
if sys.platform.startswith("linux"):   # igual ao teste_atalhos: xcb e o navegador sem placa de vídeo (CI como root)
    import furarte_karaoke.app  # noqa: E402,F401
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = ("--disable-gpu --disable-gpu-compositing"
                                                + (" --no-sandbox" if os.geteuid() == 0 else ""))
    os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PySide6.QtCore import QEvent, QPointF, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QKeyEvent, QMouseEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from furarte_karaoke import caixas, config, estilo, textos  # noqa: E402

textos.definir_idioma("pt")
config.set("tela_karaoke", "__janela__")
config.set("verificar_updates", False)
config.set("comecar_sozinho", 0)
config.set("quiosque", False)
config.set("pin_hash", "")
saida, vid = sys.argv[1], sys.argv[2]
QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
app = QApplication(sys.argv)
app.setStyleSheet(estilo.folha())

from furarte_karaoke.fila import Item  # noqa: E402
from furarte_karaoke.gui import DialogoConfig, DialogoItem, JanelaPrincipal  # noqa: E402

j = JanelaPrincipal()
j.resize(1300, 800)
j.show()
falhas = []


def conferir(cond, msg):
    print(("ok   " if cond else "FALHA ") + msg, flush=True)
    if not cond:
        falhas.append(msg)


def foto(nome):
    j.grab().save(os.path.join(saida, nome))


def embutida(dlg, tipo, nome):
    conferir(isinstance(dlg, tipo), f"{nome}: abriu a caixa certa ({type(dlg).__name__})")
    if dlg is not None:
        conferir(not dlg.isWindow() and dlg.window() is j, f"{nome}: caixa dentro da janela principal (não é janela)")


def clique_mouse(w, pos, tipo=QEvent.MouseButtonPress):
    return QMouseEvent(tipo, QPointF(pos), QPointF(w.mapToGlobal(pos)), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)


# ------------------------------------------------------------ passos (cada um agenda o próximo antes de rodar,
# porque vários abrem uma caixa e ficam parados no laço dela)
def p_inicio():
    for it in list(j.fila.itens):
        j.fila.remover(it.id)
    for nome in ("Bjorn Rex", "Paulo", "Peki"):
        j.fila.adicionar(Item(video_id=vid, titulo="Música de " + nome, participante=nome, tom=0))
    conferir(not j.b_sair.isVisible(), "fora do quiosque não tem botão Sair")
    conferir(not j.isFullScreen(), "fora do quiosque a janela é normal")


def p_liga():
    config.set("quiosque", True)
    j.aplicar_quiosque()


def p_alca():
    conferir(j.isFullScreen(), "quiosque: tela cheia")
    conferir(j.b_sair.isVisible(), "quiosque: botão ⏻ Sair no alto")
    conferir(not j.b_nov.isVisible(), "quiosque: sem o botão que abre o navegador (novidades)")
    foto("q1_quiosque.png")
    _li, w = j._linhas[j.fila.itens[1].id]
    ev = clique_mouse(w, w.alca.geometry().center())
    w.mousePressEvent(ev)
    conferir(not ev.isAccepted(), "clique na alça ≡ passa pra lista (arrastar)")
    ev = clique_mouse(w, w.lb_musica.geometry().center())
    w.mousePressEvent(ev)
    conferir(ev.isAccepted(), "clique no resto da linha não arrasta")
    j.lista.setCurrentRow(-1)
    QTest.mouseClick(w.alca, Qt.LeftButton)
    conferir(j.lista.currentRow() == 1, f"a alça chega na lista (linha {j.lista.currentRow()})")
    _li2, w2 = j._linhas[j.fila.itens[2].id]
    QTest.mouseClick(w2.lb_nome, Qt.LeftButton)
    conferir(j.lista.currentRow() == 1, "clicar no nome não pega a linha pra arrastar")


def p_duplo():
    _li, w = j._linhas[j.fila.itens[0].id]
    w.mouseDoubleClickEvent(clique_mouse(w, w.lb_nome.geometry().center(), QEvent.MouseButtonDblClick))  # abre e espera


def p_duplo_caixa():
    d = caixas.atual()
    embutida(d, DialogoItem, "duplo clique na linha → editar")
    ev = QKeyEvent(QEvent.KeyPress, Qt.Key_Space, Qt.NoModifier, " ")
    estado = j.estado()
    conferir(j.tecla(ev) is False and j.estado() == estado, "com caixa aberta o Espaço não chama/começa música")
    foto("q2_editar.png")
    d.reject()


def p_sair_nao():
    j.sair()


def p_sair_nao_caixa():
    d = caixas.atual()
    embutida(d, QMessageBox, "Sair")
    conferir(d is not None and "cage" in d.text(), "Sair explica o que acontece no quiosque")
    foto("q3_sair.png")
    d.button(QMessageBox.No).click()


def p_definir_pin():
    conferir(j.isVisible() and not j._sair_ok, "Não → continua aberto")
    caixas.definir_pin(j)


def p_pin1():
    d = caixas.atual()
    embutida(d, caixas.DialogoPin, "novo PIN")
    for c in "12":
        QTest.mouseClick([b for b in d.findChildren(caixas.QPushButton) if b.text() == c][0], Qt.LeftButton)
    conferir(d.ed.text() == "12", f"teclado na tela digita ({d.ed.text()!r})")
    d.ok()
    conferir(caixas.atual() is d and d.lb_erro.isVisible(), "PIN curto: avisa e continua na caixa")
    foto("q4_pin.png")
    d.ed.setText("1234")
    d.ok()


def p_pin2():
    d = caixas.atual()
    embutida(d, caixas.DialogoPin, "repetir PIN")
    d.ed.setText("1234")
    d.ok()


def p_config():
    conferir(caixas.tem_pin(), "PIN salvo")
    j.abrir_config()


def p_config_pin():
    d = caixas.atual()
    embutida(d, caixas.DialogoPin, "PIN pras Configurações")
    d.ed.setText("9999")
    d.ok()
    conferir(caixas.atual() is d and d.lb_erro.isVisible(), "PIN errado: avisa e não abre")
    d.ed.setText("1234")
    d.ok()


def p_config_caixa():
    d = caixas.atual()
    embutida(d, DialogoConfig, "Configurações (com o PIN certo)")
    if isinstance(d, DialogoConfig):
        conferir(d.ck_quiosque.isChecked(), "Configurações mostram o quiosque ligado")
        conferir(d.lb_pin.text().startswith("PIN definido"), "Configurações mostram o PIN definido")
        conferir(d.height() <= j.height(), f"Configurações cabem na tela ({d.height()} ≤ {j.height()})")
    foto("q5_config.png")
    d.reject()


def p_altf4():
    j.close()               # Alt+F4 / fechar a janela: no quiosque passa pelo Sair


def p_altf4_caixa():
    conferir(j.isVisible(), "fechar a janela não fecha direto")
    d = caixas.atual()
    embutida(d, QMessageBox, "Alt+F4 → Sair")
    d.button(QMessageBox.Yes).click()


def p_altf4_pin():
    d = caixas.atual()
    embutida(d, caixas.DialogoPin, "Sair pede o PIN")
    d.reject()


def p_sair_de_vez():
    conferir(j.isVisible() and not j._sair_ok, "cancelar o PIN → continua aberto")
    j.sair()


def p_sair_sim():
    caixas.atual().button(QMessageBox.Yes).click()


def p_sair_pin():
    d = caixas.atual()
    d.ed.setText("1234")
    d.ok()                  # fecha o app


passos = [p_inicio, p_liga, p_alca, p_duplo, p_duplo_caixa, p_sair_nao, p_sair_nao_caixa, p_definir_pin, p_pin1,
          p_pin2, p_config, p_config_pin, p_config_caixa, p_altf4, p_altf4_caixa, p_altf4_pin, p_sair_de_vez,
          p_sair_sim, p_sair_pin]


def proximo():
    if not passos:
        return
    p = passos.pop(0)
    QTimer.singleShot(700, proximo)
    try:
        p()
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        falhas.append(f"{p.__name__}: {e}")
        passos.clear()
        app.exit(3)


QTimer.singleShot(2500, proximo)
rc = app.exec()
conferir(j._sair_ok and not j.isVisible(), "PIN certo → fechou")
conferir(not passos, f"todos os passos rodaram (faltou {[p.__name__ for p in passos]})")
config.set("quiosque", False)
config.set("pin_hash", "")
print("FALHAS:", falhas if falhas else "nenhuma", flush=True)
os._exit(1 if falhas else 0)
