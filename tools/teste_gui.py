"""Teste do fluxo inteiro com a janela de verdade (tela 2 em modo janela).

python tools/teste_gui.py <pasta_saida> <video_id>
Adiciona 2 pessoas, espera baixar, chama, começa, muda o tom, pula pro fim, espera acabar
(vai pro próximo), pânico, e salva prints da janela do operador e da tela 2.
"""
import faulthandler
import os
import sys

faulthandler.dump_traceback_later(240, exit=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("FURARTE_DATA", os.path.join(os.environ["TEMP"], "furarte_teste_gui"))

from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from furarte_karaoke import caminhos, config, dependencias, estilo, textos  # noqa: E402

textos.definir_idioma("pt")
config.set("tela_karaoke", "__janela__")
config.set("verificar_updates", False)
saida, vid = sys.argv[1], sys.argv[2]
QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
app = QApplication(sys.argv)
app.setStyleSheet(estilo.folha())
app.setWindowIcon(QIcon(caminhos.recurso("icone.png")))

if dependencias.faltando():
    from furarte_karaoke.app import DialogoDependencias
    d = DialogoDependencias()
    QTimer.singleShot(1500, lambda: d.grab().save(os.path.join(saida, "g0_deps.png")))
    d.exec()
    print("deps:", d.erro or "ok", dependencias.faltando())

from furarte_karaoke.fila import Item  # noqa: E402
from furarte_karaoke.gui import JanelaPrincipal  # noqa: E402

j = JanelaPrincipal()
j.resize(1400, 860)
j.show()
log = []


def foto(nome):
    j.grab().save(os.path.join(saida, nome + "_op.png"))
    img = j.tela2.previa(960)
    if img is not None:
        img.save(os.path.join(saida, nome + "_t2.png"))


def passo(n=[0]):
    n[0] += 1
    e = j.estado()
    print(f"t={n[0]} estado={e} fila={[(i.participante, i.estado, round(i.progresso, 2)) for i in j.fila.itens]}"
          f" atual={j.fila.atual and j.fila.atual.participante} pos={j.tela2.pos:.1f}/{j.tela2.dur:.1f}", flush=True)
    s = n[0]
    if s == 1:
        j.fila.adicionar(Item(video_id=vid, titulo="Música de teste", participante="Bjorn Rex", tom=1))
        j.fila.adicionar(Item(video_id=vid, titulo="Outra música", participante="Peki"))
        j.fila.adicionar(Item(video_id=vid, titulo="Terceira", participante="bjorn rex"))
        j.aba_busca.ed.setText("evidencias")
        j.aba_busca.buscar()
    elif s == 5:
        foto("g1_fila")
        j.acao_principal()          # chamar próximo
    elif s == 7:
        foto("g2_anuncio")
        j.acao_principal()          # começar
    elif s == 10:
        j.b_trava.setChecked(True)  # libera o tom (trava desde a v0.1.8)
        j.mudar_tom_atual(+1)
        foto("g3_tocando")
    elif s == 12:
        j.tela2.buscar(j.tela2.dur - 3)
    elif s == 13:
        foto("g3b_proximo_faixa")
    elif s == 18:
        foto("g4_depois_do_fim")   # deve estar anunciando o Peki sozinho
        print("ESTADO DEPOIS DO FIM:", j.estado())
        j.acao_principal()
    elif s == 20:
        j.panico(True)
        foto("g5_panico")
    elif s == 22:
        j.panico(False)
    elif s == 24:
        j.pular()
        foto("g6_pulou")
        j.abas.setCurrentIndex(2)
        QTimer.singleShot(300, lambda: j.grab().save(os.path.join(saida, "g7_hist_op.png")))
    elif s == 27:
        print("HIST", [(h["participante"], h["titulo"]) for h in j.fila.historico])
        j._fechar_de_vez()
        app.quit()
        return
    QTimer.singleShot(1000, passo)


QTimer.singleShot(1500, passo)
app.exec()
print("fim ok")
