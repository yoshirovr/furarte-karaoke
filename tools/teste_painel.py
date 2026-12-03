"""Teste do painel dos próximos do lado do vídeo (entra/sai animado, o vídeo encolhe).

python tools/teste_painel.py <pasta_saida> <video_id>
Usa a biblioteca do teste_gui (o vídeo já baixado). Toca o vídeo na tela 2 em modo janela, confere o painel
automático no começo da música, liga o fixo, desliga, e salva prints (inclusive no meio da animação).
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
config.set("painel_fixo", False)
config.set("painel_inicio", 4)
saida, vid = sys.argv[1], sys.argv[2]
QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
app = QApplication(sys.argv)
app.setStyleSheet(estilo.folha())

from furarte_karaoke.gui import JanelaPrincipal  # noqa: E402

j = JanelaPrincipal()
j.resize(1300, 800)
j.show()
t2 = j.tela2
falhas = []


def conferir(cond, msg):
    print(("ok   " if cond else "FALHA ") + msg, flush=True)
    if not cond:
        falhas.append(msg)


def foto(nome):
    img = t2.previa(960)
    if img is not None:
        img.save(os.path.join(saida, f"painel_{nome}.png"))


def margem():
    try:
        return float(t2.mpv["video-margin-ratio-right"])
    except Exception:  # noqa: BLE001
        return -1.0


roteiro = []


def em(seg, f):
    roteiro.append((seg, f))


def comecar():
    arq = j.fila.bib.arquivo(vid)
    if not arq:
        print("FALHA vídeo de teste não está na biblioteca (rode o teste_gui antes)", flush=True)
        app.exit(2)
        return
    t2.resize(1280, 720)
    t2.definir_fila([("Bjorn Rex", "Evidências - Chitãozinho e Xororó"), ("Luna", "Bohemian Rhapsody"),
                     ("Peki", "Garota de Ipanema"), ("Mordekai", "")], 6)
    t2.tocar(str(arq), 0, 80, 0.0, "Yoshiro", "Música de teste")
    for seg, f in roteiro:
        QTimer.singleShot(int(seg * 1000), f)


em(0.3, lambda: conferir(t2._painel_p == 0.0, "no comecinho o painel está fora"))
em(1.0, lambda: foto("1_entrando"))
em(2.2, lambda: (foto("2_dentro"), conferir(t2._painel_p == 1.0, "painel automático entrou no começo"),
                 conferir(margem() > 0.15, f"vídeo encolheu (margem {margem():.3f})")))
em(6.5, lambda: (foto("3_saiu"), conferir(t2._painel_p == 0.0, "painel automático saiu depois de 4 s"),
                 conferir(abs(margem()) < 0.001, f"vídeo voltou ao tamanho (margem {margem():.3f})")))
em(7.0, lambda: j._mudou_painel(True))
em(7.35, lambda: foto("4_meio_animacao"))
em(8.5, lambda: (foto("5_fixo"), conferir(t2._painel_p == 1.0 and j.b_painel.isChecked(), "botão liga o fixo"),
                 conferir(bool(config.get("painel_fixo")), "fixo fica salvo")))
em(9.0, lambda: t2.definir_fila([], 0))
em(9.5, lambda: foto("6_fila_vazia"))
em(10.0, lambda: j._mudou_painel(False))
em(11.2, lambda: (foto("7_desligado"), conferir(t2._painel_p == 0.0, "desligar tira o painel")))
em(11.5, lambda: (t2.parar(), print("FALHAS:", falhas if falhas else "nenhuma", flush=True),
                  app.exit(1 if falhas else 0)))

QTimer.singleShot(3000, comecar)
sys.exit(app.exec())
