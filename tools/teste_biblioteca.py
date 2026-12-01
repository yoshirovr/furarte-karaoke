"""Teste da aba Biblioteca e do "Cantar de novo" do histórico (usa a biblioteca do teste_gui).

python tools/teste_biblioteca.py <pasta_saida>
"""
import faulthandler
import os
import sys

faulthandler.dump_traceback_later(120, exit=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("FURARTE_DATA", os.path.join(os.environ["TEMP"], "furarte_teste_gui"))

from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from furarte_karaoke import config, estilo, gui, textos  # noqa: E402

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
vid = next(iter(j.bib.itens), None)
print("biblioteca:", len(j.bib.itens), vid)
j.fila.historico[:] = [
    {"hora": "21:03", "participante": "Bjorn Rex", "titulo": j.bib.itens[vid]["titulo"], "video_id": vid, "tom": 2},
    {"hora": "21:09", "participante": "Peki", "titulo": "Outra música", "video_id": vid, "tom": -1}]
j.fila.historico_mudou.emit()

orig_exec = QDialog.exec
dialogos = []


def exec_falso(self):
    if isinstance(self, gui.DialogoItem):
        self.show()
        app.processEvents()
        self.grab().save(os.path.join(saida, f"b_dialogo{len(dialogos)}.png"))
        dialogos.append(self.valores())
        self.cb_nome.setEditText("Peki")      # editou quem canta
        return QDialog.Accepted
    return orig_exec(self)


gui.DialogoItem.exec = exec_falso


def passo(n=[0]):
    n[0] += 1
    s = n[0]
    if s == 1:
        j.abas.setCurrentWidget(j.aba_bib)
    elif s == 3:
        j.grab().save(os.path.join(saida, "b1_biblioteca.png"))
        print("lista:", j.aba_bib.lista.count(), "|", j.aba_bib.info.text())
        j.aba_bib.ed.setText("xyz nada")
    elif s == 4:
        print("busca vazia:", j.aba_bib.lista.count(), "|", j.aba_bib.info.text())
        palavra = j.bib.itens[vid]["titulo"].split()[0]
        j.aba_bib.ed.setText(palavra.lower())
    elif s == 5:
        print("busca palavra:", j.aba_bib.lista.count(), "|", j.aba_bib.info.text())
        j.aba_bib.cb_ordem.setCurrentIndex(2)
        j.aba_bib.lista.setCurrentRow(0)
        j.aba_bib.b_add.click()
        print("fila depois do add da biblioteca:", [(i.participante, i.titulo, i.tom) for i in j.fila.itens])
    elif s == 6:
        j.abas.setCurrentWidget(j.aba_hist)
    elif s == 7:
        j.grab().save(os.path.join(saida, "b2_historico.png"))
        j.aba_hist.tab.cellDoubleClicked.emit(0, 1)
        print("dialogo recebeu:", dialogos[-1])
        print("fila:", [(i.participante, i.titulo, i.tom) for i in j.fila.itens])
    elif s == 8:
        j.grab().save(os.path.join(saida, "b3_fila.png"))
        j.tela2._pode_fechar = True
        app.quit()
        return
    QTimer.singleShot(1200, passo)


QTimer.singleShot(2500, passo)
app.exec()
print("fim")
