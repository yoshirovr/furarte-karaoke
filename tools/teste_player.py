"""Abre a tela 2 em janela, toca um vídeo com tom +2 e salva prévias (arte e vídeo)."""
import os, sys, time, faulthandler
faulthandler.dump_traceback_later(20, exit=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("FURARTE_DATA", os.path.join(os.environ["TEMP"], "furarte_teste"))
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from furarte_karaoke import config, textos
textos.definir_idioma("pt")
config.set("tela_karaoke", "__janela__")
from furarte_karaoke.player import Tela2
app = QApplication(sys.argv)
saida = sys.argv[1]; video = sys.argv[2]
t2 = Tela2(); t2.posicionar(); t2.resize(1280, 720)
t2.mostrar_proximo("Bjorn Rex", "Evidências — Chitãozinho & Xororó")
passos = []
def s1():
    t2.previa(960).save(os.path.join(saida, "p1_proximo.png"))
    t2.definir_proximo("Peki", "Garota de Ipanema")
    t2.tocar(video, 2, 100, -3.0, "Bjorn Rex", "Evidências — Chitãozinho & Xororó")
def s2():
    print("pos", t2.pos, "dur", t2.dur, "af", t2.mpv.af)
    t2.set_tom(3)
def s3():
    img = t2.previa(960); print("previa video", None if img is None else img.size())
    if img: img.save(os.path.join(saida, "p2_video.png"))
    t2.buscar(t2.dur - 15)
def s4():
    img = t2.previa(960)
    if img: img.save(os.path.join(saida, "p3_fim.png"))
    t2.set_panico(True)
def s5():
    t2.previa(960).save(os.path.join(saida, "p4_panico.png")); t2._pode_fechar = True; t2.encerrar(); app.quit()
for i, f in enumerate([s1, s2, s3, s4, s5]):
    QTimer.singleShot(1500 + i * 2500, f)
t2.terminou.connect(lambda: print("TERMINOU"))
app.exec()
