"""Teste da v0.1.8: trava do tom, sincronia da letra, fila com ▲▼ e títulos longos, ganho no mpv antigo.

python tools/teste_v018.py <pasta_saida> <video_id>
Usa a biblioteca do teste_gui (o vídeo já baixado).
"""
import faulthandler
import os
import sys

faulthandler.dump_traceback_later(120, exit=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("FURARTE_DATA", os.path.join(os.environ.get("TEMP", "/tmp"), "furarte_teste_gui"))

from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from furarte_karaoke import config, estilo, textos  # noqa: E402

textos.definir_idioma("pt")
config.set("tela_karaoke", "__janela__")
config.set("verificar_updates", False)
config.set("comecar_sozinho", 0)
config.set("atraso_equip", 0.1)
saida, vid = sys.argv[1], sys.argv[2]
QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
app = QApplication(sys.argv)
app.setStyleSheet(estilo.folha())

from furarte_karaoke.fila import Item  # noqa: E402
from furarte_karaoke.gui import JanelaPrincipal  # noqa: E402
from furarte_karaoke.player import cadeia_audio  # noqa: E402

j = JanelaPrincipal()
j.resize(1300, 800)
j.show()
t2 = j.tela2
falhas = []


def conferir(cond, msg):
    print(("ok   " if cond else "FALHA ") + msg, flush=True)
    if not cond:
        falhas.append(msg)


def mpv_get(nome):
    try:
        return t2.mpv[nome]
    except Exception:  # noqa: BLE001
        return None


LONGO = "Os Paralamas do Sucesso - Esqueça o que te disseram sobre o amor (vai ser diferente) [Karaokê Oficial HD]"


def passo1():
    if not j.bib.arquivo(vid):
        print("FALHA vídeo de teste não está na biblioteca (rode o teste_gui antes)", flush=True)
        app.exit(2)
        return
    j.bib.definir_atraso(vid, 0.0)
    for it in list(j.fila.itens):
        j.fila.remover(it.id)
    j.fila.adicionar(Item(video_id=vid, titulo="Música curta", participante="Bjorn Rex", tom=0))
    j.fila.adicionar(Item(video_id=vid, titulo=LONGO, participante="Paulo com um nome bem comprido também", tom=-2))
    j.fila.adicionar(Item(video_id=vid, titulo="Terceira", participante="Peki", tom=1))
    QTimer.singleShot(800, passo2)


def passo2():
    j.grab().save(os.path.join(saida, "v018_1_fila.png"))
    sb = j.lista.horizontalScrollBar()
    conferir(sb.maximum() == 0, f"fila sem barra de rolagem de lado (max {sb.maximum()})")
    li, w = j._linhas[j.fila.itens[1].id]
    conferir(w.lb_musica.linhas == 2, f"título longo quebrou em 2 linhas ({w.lb_musica.linhas})")
    conferir(w.lb_musica.text().endswith("…") or len(w.lb_musica.text()) < len(LONGO) + 2,
             "título longo termina com … quando não cabe")
    conferir(li.sizeHint().height() >= w.sizeHint().height() - 1, "linha ficou alta o bastante pro título")
    conferir(w.width() <= j.lista.viewport().width() + 1, f"linha cabe na lista ({w.width()} ≤ {j.lista.viewport().width()})")
    # ▲▼: desce o primeiro
    primeiro = j.fila.itens[0].id
    j.fila.mover(primeiro, +1)
    conferir(j.fila.itens[1].id == primeiro, "▼ desce na fila")
    j.fila.mover(primeiro, -1)
    # começa a música
    j.acao_principal()                      # chama o próximo
    QTimer.singleShot(600, passo3)


def passo3():
    if j.estado() == "anuncio":
        j.acao_principal()                  # começa
    QTimer.singleShot(2500, passo4)


def passo4():
    conferir(j.fila.atual is not None and t2.tocando, "música começou")
    li, w = j._linhas[j.fila.itens[0].id]
    conferir(w.lb_musica.linhas == 2 and j.lista.visualItemRect(li).height() >= w.sizeHint().height() - 1,
             f"depois de refazer a fila o título longo continua com 2 linhas inteiras "
             f"(linhas {w.lb_musica.linhas}, altura {j.lista.visualItemRect(li).height()}, hint {w.sizeHint().height()}, item {li.sizeHint().height()})")
    conferir(not j.b_trava.isChecked(), "tom começa travado")
    conferir(not j.b_tom_p.isEnabled(), "♯ desabilitado com o tom travado")
    tom0 = t2.tom_atual
    j.mudar_tom_atual(+1)
    conferir(t2.tom_atual == tom0, "↑ com o tom travado não muda")
    j.b_trava.setChecked(True)
    conferir(j.b_tom_p.isEnabled(), "♯ volta ao liberar")
    j.mudar_tom_atual(+1)
    conferir(t2.tom_atual == tom0 + 1, "↑ com o tom liberado muda")
    # sincronia: equipamento 0,10 + música
    conferir(abs((mpv_get("audio-delay") or 0) - 0.1) < 0.001, f"audio-delay começa no do equipamento ({mpv_get('audio-delay')})")
    j.mudar_atraso(+0.05)
    j.mudar_atraso(+0.05)
    j.mudar_atraso(+0.05)
    conferir(abs((mpv_get("audio-delay") or 0) - 0.25) < 0.001, f"letra atrasada ×3 → 0,25 ({mpv_get('audio-delay')})")
    conferir(j.lb_atraso.text() == "+0,15 s", f"mostra a correção da música ({j.lb_atraso.text()})")
    conferir(abs(j.bib.atraso(vid) - 0.15) < 0.001, "correção salva na biblioteca")
    j.mudar_atraso(-0.05)
    conferir(abs(j.bib.atraso(vid) - 0.10) < 0.001, "letra adiantada volta 0,05")
    def foto_agora():
        li, w = j._linhas[j.fila.itens[0].id]
        conferir(j.lista.visualItemRect(li).height() >= w.sizeHint().height() - 1,
                 f"linha do título longo inteira na tela ({j.lista.visualItemRect(li).height()})")
        j.grab().save(os.path.join(saida, "v018_2_agora.png"))
    QTimer.singleShot(300, foto_agora)
    # ganho pelo filtro (como no mpv 0.37 do AppImage)
    t2._ganho_ok = False
    t2._set_ganho(-4.5)
    af = str(mpv_get("af"))
    conferir("vg" in af and "volume" in af, f"ganho como filtro de áudio quando não há volume-gain ({af[:160]})")
    conferir("volume=-4.50dB" in cadeia_audio(0, True, -4.5), "cadeia com filtro de voz + ganho")
    QTimer.singleShot(1500, passo5)


def passo5():
    conferir(t2.tocando and t2.pos > 1.0, f"continua tocando com o ganho no filtro (pos {t2.pos:.1f})")
    j.pular()
    QTimer.singleShot(800, passo6)


def passo6():
    if j.estado() == "anuncio":
        j.acao_principal()
    QTimer.singleShot(2000, passo7)


def passo7():
    conferir(not j.b_trava.isChecked(), "a trava volta sozinha na música nova")
    conferir(abs((mpv_get("audio-delay") or 0) - 0.2) < 0.001,
             f"mesma música (vídeo) lembra a correção: 0,10 + 0,10 ({mpv_get('audio-delay')})")
    j.mudar_atraso(None)
    conferir(abs(j.bib.atraso(vid)) < 0.001, "⟲ zera a correção")
    t2.parar()
    config.set("atraso_equip", 0.0)
    print("FALHAS:", falhas if falhas else "nenhuma", flush=True)
    j._fechar_de_vez()
    app.exit(1 if falhas else 0)


QTimer.singleShot(2500, passo1)
sys.exit(app.exec())
