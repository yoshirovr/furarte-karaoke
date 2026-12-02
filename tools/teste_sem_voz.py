"""Teste da remoção de voz: fila esperando a IA, pula pro próximo pronto, toca o instrumental e a voz guia.

python tools/teste_sem_voz.py <pasta_saida>
"""
import faulthandler
import os
import sys
import time

faulthandler.dump_traceback_later(1500, exit=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("FURARTE_DATA", os.path.join(os.environ["TEMP"], "furarte_teste_gui"))

from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from furarte_karaoke import config, estilo, gui, textos  # noqa: E402
from furarte_karaoke.fila import Item  # noqa: E402

textos.definir_idioma("pt")
config.set("tela_karaoke", "__janela__")
config.set("verificar_updates", False)
config.set("som_tada", False)
saida = sys.argv[1]
QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
app = QApplication(sys.argv)
app.setStyleSheet(estilo.folha())

j = gui.JanelaPrincipal()
j.resize(1400, 860)
j.show()
vid = next(iter(j.bib.itens))
p = j.bib.arquivo_sem_voz(vid)
if p:
    p.unlink()
j.bib.itens[vid].pop("sem_voz", None)
for it in list(j.fila.itens):
    j.fila.remover(it.id)
j.fila.terminar_atual()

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


@passo
def p1():
    j.fila.adicionar(Item(video_id=vid, titulo="Evidências (sem voz)", participante="Luna", sem_voz=True))
    j.fila.adicionar(Item(video_id=vid, titulo="Evidências (original)", participante="Bjorn", sem_voz=False))
    a, b = j.fila.itens
    log("estados", a.estado, b.estado, "| próximo:", j.fila.proximo().participante,
        "| bloqueados:", [i.participante for i in j.fila.bloqueados()])
    assert j.fila.proximo() is b and a.estado == "separando" and b.estado == "pronto"
    return 2500


@passo
def p2():
    foto("1_fila_separando.png")
    dlg = gui.DialogoItem(j, j.fila, j.minis, vid, "Evidências", nome="Luna")
    dlg.show()
    QTimer.singleShot(400, lambda: (foto("2_dialogo.png", dlg), dlg.close()))
    return 800


@passo
def p3():
    j.acao_principal()           # chama: tem que ser o Bjorn (Luna esperando a IA)
    log("anunciado:", j.fila.por_id(j.anunciado).participante, "| estado", j.estado())
    assert j.fila.por_id(j.anunciado).participante == "Bjorn"
    foto("3_anuncio_pulou.png")
    return 1000


@passo
def p4():
    a = j.fila.itens[0]
    if a.estado == "separando":
        log(f"separando {a.progresso * 100:.0f}%")
        return -5000             # repete este passo
    log("Luna ficou:", a.estado, a.erro, "| arquivo:", j.bib.arquivo_sem_voz(vid))
    assert a.estado == "pronto" and j.bib.arquivo_sem_voz(vid)
    log("anunciado continua:", j.fila.por_id(j.anunciado).participante, "| próximo da fila agora:",
        j.fila.proximo().participante)
    assert j.fila.por_id(j.anunciado).participante == "Bjorn"
    foto("4_luna_pronta.png")
    j.acao_principal()           # começa o Bjorn
    log("tocando:", j.fila.atual.participante, "sem voz?", j.tela2.tem_sem_voz)
    assert j.fila.atual.participante == "Bjorn" and not j.tela2.tem_sem_voz
    return 3000


@passo
def p5():
    j.pular()                    # acaba o Bjorn → chama a Luna
    log("anunciado:", j.fila.por_id(j.anunciado).participante)
    j.acao_principal()
    return 3000


@passo
def p6():
    faixas = [(f["id"], f.get("external"), f.get("selected")) for f in j.tela2.mpv.track_list if f["type"] == "audio"]
    log("Luna tocando; faixas de áudio:", faixas, "| aid", j.tela2.mpv.aid, "| gain", j.tela2.mpv["volume-gain"],
        "| botão voz guia ligado?", j.b_voz.isEnabled())
    assert j.tela2.tem_sem_voz and j.b_voz.isEnabled()
    foto("5_tocando_sem_voz.png")
    j.b_voz.click()
    return 800


@passo
def p7():
    log("voz guia:", j.tela2.voz_guia, "| aid", j.tela2.mpv.aid, "| gain", j.tela2.mpv["volume-gain"],
        "| botão marcado", j.b_voz.isChecked())
    assert j.tela2.voz_guia and j.tela2.mpv.aid == 1
    foto("6_voz_guia.png")
    j.b_voz.click()
    return 500


@passo
def p8():
    log("voz guia:", j.tela2.voz_guia, "| aid", j.tela2.mpv.aid)
    assert not j.tela2.voz_guia
    log("histórico:", [(h["participante"], h.get("sem_voz")) for h in j.fila.historico[-2:]])
    j.aba_bib.atualizar()
    j.abas.setCurrentWidget(j.aba_bib)
    return 600


@passo
def p9():
    foto("7_biblioteca.png")
    j.pular()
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
