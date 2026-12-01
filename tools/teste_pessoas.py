"""Teste do cadastro de pessoas (aba Pessoas + menu suspenso do diálogo).

python tools/teste_pessoas.py <pasta_saida>
"""
import faulthandler
import os
import sys

faulthandler.dump_traceback_later(120, exit=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("FURARTE_DATA", os.path.join(os.environ["TEMP"], "furarte_teste_gui"))

from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from furarte_karaoke import config, estilo, gui, textos  # noqa: E402
from furarte_karaoke.fila import Item  # noqa: E402

textos.definir_idioma("pt")
config.set("tela_karaoke", "__janela__")
config.set("verificar_updates", False)
saida = sys.argv[1]
QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
app = QApplication(sys.argv)
app.setStyleSheet(estilo.folha())

j = gui.JanelaPrincipal()
j.resize(1400, 860)
j.show()
vid = next(iter(j.bib.itens))
P = j.fila.pessoas
print("importadas do histórico:", [(p["nome"], p["vezes"]) for p in P.lista()])
dlg = None


def passo(n=[0]):
    global dlg
    n[0] += 1
    s = n[0]
    if s == 1:
        j.fila.adicionar(Item(video_id=vid, titulo="Teste", participante="  peki   "))
        j.fila.adicionar(Item(video_id=vid, titulo="Teste 2", participante="Luna Fox"))
        print("fila:", [i.participante for i in j.fila.itens])
        print("cadastro:", [p["nome"] for p in P.lista()])
        j.abas.setCurrentWidget(j.aba_pessoas)
    elif s == 2:
        j.grab().save(os.path.join(saida, "p1_aba.png"))
        dlg = gui.DialogoItem(j, j.fila, j.minis, vid, "Música de teste")
        dlg.show()
        dlg.cb_nome.setEditText("Zé Novo")
    elif s == 3:
        dlg.grab().save(os.path.join(saida, "p2_novo.png"))
        dlg.cb_nome.setEditText("")
        dlg.cb_nome.showPopup()
    elif s == 4:
        pop = dlg.cb_nome.view().window()
        dlg.grab().save(os.path.join(saida, "p3_dlg.png"))
        pop.grab().save(os.path.join(saida, "p3_menu.png"))
        print("menu:", [dlg.cb_nome.itemText(i) for i in range(dlg.cb_nome.count())])
        dlg.cb_nome.hidePopup()
        dlg.cb_nome.setEditText("luna fox")
        print("valores (digitou minúsculo):", dlg.valores()["participante"], "| pessoa nova?", dlg.lb_novo.isVisible())
        dlg.close()
        j.fila.renomear_pessoa("Luna Fox", "Luna")
        print("depois de renomear:", [i.participante for i in j.fila.itens], [p["nome"] for p in P.lista()])
        j.fila.tirar_proximo()
        print("peki cantou:", P.todas["peki"])
    elif s == 5:
        j.grab().save(os.path.join(saida, "p4_aba.png"))
        j.tela2._pode_fechar = True
        app.quit()
        return
    QTimer.singleShot(1000, passo)


QTimer.singleShot(2500, passo)
app.exec()
print("fim")
