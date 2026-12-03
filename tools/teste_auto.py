"""Teste da v0.1.5: Enter no nome confirma, começar sozinho (contagem) e tirar a voz sem IA (filtro).

python tools/teste_auto.py <pasta_saida>
"""
import faulthandler
import os
import sys
import time

faulthandler.dump_traceback_later(300, exit=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("FURARTE_DATA", os.path.join(os.environ["TEMP"], "furarte_teste_gui"))

from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from furarte_karaoke import config, estilo, gui, textos  # noqa: E402

textos.definir_idioma("pt")
config.set("tela_karaoke", "__janela__")
config.set("verificar_updates", False)
config.set("som_tada", False)
config.set("comecar_sozinho", 0)
saida = sys.argv[1]
QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
app = QApplication(sys.argv)
app.setStyleSheet(estilo.folha())

j = gui.JanelaPrincipal()
j.resize(1400, 860)
j.show()
vid = next(iter(j.bib.itens))
for it in list(j.fila.itens):
    j.fila.remover(it.id)
j.fila.terminar_atual()
j.fila.pessoas.cadastrar("Luna")
passos = []
t0 = time.time()


def log(*a):
    print(f"[{time.time() - t0:6.1f}s]", *a, flush=True)


def foto(nome, w=None):
    (w or j).grab().save(os.path.join(saida, nome))
    log("foto", nome)


def passo(f):
    passos.append(f)
    return f


def no_dialogo(acao):
    """Abre o diálogo de adicionar (modal) e faz `acao(dlg)` lá dentro."""
    def dentro():
        dlg = QApplication.activeModalWidget()
        try:
            acao(dlg)
        except Exception:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            dlg.reject()
    QTimer.singleShot(400, dentro)
    j.pedir_adicionar(vid, "Música de teste", "", 60)


@passo
def p1():
    def digitar(dlg):
        QTest.keyClicks(dlg.cb_nome.lineEdit(), "Ze Enter")
        foto("1_dialogo.png", dlg)
        QTest.keyClick(dlg.cb_nome.lineEdit(), Qt.Key_Return)
        if dlg.isVisible():
            log("ERRO: Enter não fechou o diálogo")
            dlg.reject()
    no_dialogo(digitar)
    log("fila:", [i.participante for i in j.fila.itens])
    assert [i.participante for i in j.fila.itens] == ["Ze Enter"]
    return 300


@passo
def p2():
    def sugestao(dlg):
        QTest.keyClicks(dlg.cb_nome.lineEdit(), "lu")
        pop = dlg.cb_nome.completer().popup()
        log("sugestões abertas:", pop.isVisible())
        foto("2_sugestao.png", dlg)
        QTest.keyClick(pop if pop.isVisible() else dlg.cb_nome.lineEdit(), Qt.Key_Down)
        QTest.keyClick(pop if pop.isVisible() else dlg.cb_nome.lineEdit(), Qt.Key_Return)
        if dlg.isVisible():
            log("ERRO: Enter com sugestão não fechou o diálogo")
            dlg.reject()
    no_dialogo(sugestao)
    log("fila:", [i.participante for i in j.fila.itens])
    assert j.fila.itens[-1].participante == "Luna"
    return 300


@passo
def p3():
    def filtro(dlg):
        dlg.cb_voz.setCurrentIndex(dlg.cb_voz.findData("filtro"))
        QTest.keyClicks(dlg.cb_nome.lineEdit(), "Peki")
        QTest.qWait(150)
        foto("3_dialogo_filtro.png", dlg)
        QTest.keyClick(dlg.cb_nome.lineEdit(), Qt.Key_Enter)
    no_dialogo(filtro)
    it = j.fila.itens[-1]
    log("Peki:", it.participante, "filtro", it.filtro_voz, "ia", it.sem_voz, "| lembra:", j.bib.usar_filtro_voz(vid))
    assert it.participante == "Peki" and it.filtro_voz and not it.sem_voz
    # o Peki vai primeiro (pra testar o filtro tocando)
    j.fila.mover(it.id, -10)
    j.cb_auto.setCurrentIndex(j.cb_auto.findData(5))
    j.acao_principal()           # chama o próximo: tem que começar a contagem
    log("estado", j.estado(), "| botão:", j.b_principal.text(), "| contagem na tela 2:", j.tela2.arte.contagem)
    assert j.estado() == "anuncio" and j.tela2.arte.contagem == 5 and "(5)" in j.b_principal.text()
    return 2200


@passo
def p4():
    log("botão:", j.b_principal.text(), "| tela 2:", j.tela2.arte.contagem)
    foto("4_contagem.png")
    j.tela2.grab().save(os.path.join(saida, "4_tela2.png"))
    assert j.estado() == "anuncio" and 2 <= j.tela2.arte.contagem <= 4
    return 4000


@passo
def p5():
    log("estado", j.estado(), "| cantando:", j.fila.atual and j.fila.atual.participante,
        "| af:", [f["label"] for f in j.tela2.mpv.af], "| voz guia habilitada:", j.b_voz.isEnabled())
    assert j.estado() == "tocando" and j.fila.atual.participante == "Peki"
    assert [f["label"] for f in j.tela2.mpv.af] == ["rb", "sv"] and j.b_voz.isEnabled()
    foto("5_tocando_filtro.png")
    j.b_voz.click()
    return 800


@passo
def p6():
    log("voz guia:", j.tela2.voz_guia, "| af:", [f["label"] for f in j.tela2.mpv.af])
    assert j.tela2.voz_guia and [f["label"] for f in j.tela2.mpv.af] == ["rb"]
    j.b_trava.setChecked(True)     # libera o tom (trava desde a v0.1.8)
    j.mudar_tom_atual(+2)
    j.b_voz.click()
    return 800


@passo
def p7():
    af = j.tela2.mpv.af
    log("voz guia:", j.tela2.voz_guia, "| af:", [(f["label"], f["params"].get("pitch-scale", "")) for f in af])
    assert not j.tela2.voz_guia and [f["label"] for f in af] == ["rb", "sv"]
    j.pular()                    # acabou: chama o próximo e a contagem recomeça
    log("anunciado:", j.fila.por_id(j.anunciado).participante, "| contagem", j.tela2.arte.contagem)
    assert j.tela2.arte.contagem == 5
    return 1500


@passo
def p8():
    j.panico(True)               # pânico no meio da contagem: para tudo
    log("pânico: contagem", j.tela2.arte.contagem, "| timer ativo", j._auto.isActive())
    assert j.tela2.arte.contagem == 0 and not j._auto.isActive()
    j.panico(False)              # volta: chama de novo e conta de novo
    log("voltou: contagem", j.tela2.arte.contagem)
    assert j.tela2.arte.contagem == 5
    j.cb_auto.setCurrentIndex(0)  # desligou no meio: para
    log("desligou: contagem", j.tela2.arte.contagem, "| botão", j.b_principal.text())
    assert j.tela2.arte.contagem == 0 and j.b_principal.text() == "▶ " + textos.t("comecar")
    return 6000


@passo
def p9():
    log("6 s depois sem contagem: estado", j.estado())
    assert j.estado() == "anuncio"
    log("OK — tudo certo")
    return None


i = 0


def rodar():
    global i
    try:
        r = passos[i]()
    except Exception:
        import traceback
        traceback.print_exc()
        app.exit(1)
        return
    if r is None:
        j._fechar_de_vez() if hasattr(j, "_fechar_de_vez") else None
        app.exit(0)
        return
    if r > 0:
        i += 1
    QTimer.singleShot(abs(r), rodar)


QTimer.singleShot(1500, rodar)
sys.exit(app.exec())
