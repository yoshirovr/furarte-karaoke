"""Teste da v1.4: a fila não volta pro topo quando muda a ordem (▲▼, arrastar, mudar tom) e o painel Próximos
da TV mostra o relógio e o horário previsto de cada um.

python tools/teste_v140.py <pasta_saida> [qualquer coisa]
"""
import faulthandler
import os
import sys
import time

faulthandler.dump_traceback_later(240, exit=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("FURARTE_DATA", os.path.join(os.environ.get("TEMP", "/tmp"), "furarte_teste_gui"))
if sys.platform.startswith("linux"):
    import furarte_karaoke.app  # noqa: E402,F401
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = ("--disable-gpu --disable-gpu-compositing"
                                                + (" --no-sandbox" if os.geteuid() == 0 else ""))
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    os.environ.setdefault("FURARTE_AO", "null")

from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from furarte_karaoke import arte, config, estilo, textos  # noqa: E402

textos.definir_idioma("pt")
config.set("tela_karaoke", "__janela__")
config.set("verificar_updates", False)
config.set("comecar_sozinho", 0)
config.set("quiosque", False)
config.set("pin_hash", "")
config.set("nomes_separados", True)
saida = sys.argv[1]
os.makedirs(saida, exist_ok=True)
falhas = []
estado = {}


def conferir(cond, msg):
    print(("ok   " if cond else "FALHA ") + msg, flush=True)
    if not cond:
        falhas.append(msg)


QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
app = QApplication(sys.argv)
app.setStyleSheet(estilo.folha())

from furarte_karaoke.fila import Item  # noqa: E402
from furarte_karaoke.gui import MUSICA_SEG, TROCA_SEG, JanelaPrincipal  # noqa: E402

j = JanelaPrincipal()
j.resize(1300, 800)
j.show()
j.fila._garantir_download = lambda item: None        # vídeos de mentira: não baixa nada
for it in list(j.fila.itens):
    j.fila.remover(it.id)
NOMES = ["Paulo", "Bia", "Luna", "Peki", "Bjorn", "Teixeira", "Mayu", "Rex", "Nova", "Many", "Kurama", "Shiro",
         "Pata", "Fur"]
for n, nome in enumerate(NOMES):
    j.fila.adicionar(Item(video_id=f"tstv140{n:04d}", titulo=f"Música {n}", participante=nome, canal="Artista",
                          duracao=200 if n != 2 else 0, estado="pronto"))


def sb():
    return j.lista.verticalScrollBar()


def linha_visivel(item_id):
    li = j._linhas[item_id][0]
    r = j.lista.visualItemRect(li)
    return j.lista.viewport().rect().intersects(r)


# ------------------------------------------------------------ passos
def p_rolar():
    conferir(sb().maximum() > 0, f"fila grande o bastante pra rolar (máx {sb().maximum()})")
    sb().setValue(sb().maximum() // 2)
    estado["pos"] = sb().value()


def p_mover():
    pos = estado["pos"]
    conferir(sb().value() == pos, "rolagem parada no meio")
    # a primeira linha que aparece inteira desce uma posição com ▼
    vis = [it for it in j.fila.itens if linha_visivel(it.id)]
    alvo = vis[1]
    estado["alvo"] = alvo.id
    j.mover_item(alvo.id, +1)


def p_mover2():
    conferir(abs(sb().value() - estado["pos"]) <= 2, f"▼ não voltou a lista pro topo ({sb().value()} x {estado['pos']})")
    conferir(linha_visivel(estado["alvo"]), "a linha que andou continua à vista")
    # ▲▼ até sair da vista: a lista acompanha
    ultimo = [it for it in j.fila.itens if linha_visivel(it.id)][-1]
    estado["alvo"] = ultimo.id
    for _ in range(3):
        j.mover_item(ultimo.id, +1)


def p_mover3():
    conferir(linha_visivel(estado["alvo"]), "desceu até sair da vista: a lista rola junto")
    estado["pos"] = sb().value()
    # arrastar (a ordem vem da lista) e mudar o tom também refazem a fila: a rolagem fica
    ids = [it.id for it in j.fila.itens]
    ids[3], ids[4] = ids[4], ids[3]
    j.fila.reordenar(ids)


def p_arrastar2():
    conferir(abs(sb().value() - estado["pos"]) <= 2, f"arrastar não voltou a lista pro topo ({sb().value()})")
    it = j.fila.itens[-1]
    j.fila.editar(it.id, tom=2)
    j.fila.remover(j.fila.itens[0].id)


def p_tom2():
    conferir(sb().value() > 0, f"mudar tom/tirar alguém não voltou a lista pro topo ({sb().value()})")
    j.grab().save(os.path.join(saida, "f1_fila.png"))
    # painel Próximos: segundos até a vez de cada um
    ft = j.tela2.fila_tela
    conferir(len(ft) == len(j.fila.itens) and all(len(x) == 3 for x in ft), "painel recebe nome, música e tempo")
    esperado, antes = [], 0
    for it in [j.fila.proximo()] + [i for i in j.fila.itens if i is not j.fila.proximo()]:
        antes += TROCA_SEG
        esperado.append(antes)
        antes += it.duracao or MUSICA_SEG
    conferir([x[2] for x in ft] == esperado, f"tempo até a vez = trocas + músicas antes ({[x[2] for x in ft][:4]})")
    config.set("comecar_sozinho", 10)
    j._mandar_fila_tela()
    conferir(j.tela2.fila_tela[0][2] == 30, "com Começar sozinho a troca fica mais curta (10 s + 20)")
    config.set("comecar_sozinho", 0)
    j._mandar_fila_tela()
    # o desenho: relógio em cima + "às HH:MM" em cada um
    agora = time.time()
    lista = [(n, m, time.strftime("%H:%M", time.localtime(agora + s))) for n, m, s in j.tela2.fila_tela[:6]]
    img = arte.painel_fila(lista, len(j.tela2.fila_tela), 1920, 1080, time.strftime("%H:%M"))
    img.save(os.path.join(saida, "f2_painel.png"))
    conferir(img.height() == 1080, "painel com relógio desenhado")
    # sem horário (lista antiga de 2 campos) continua funcionando
    arte.painel_fila([("A", "B")], 1, 1280, 720)
    conferir(textos.t("painel_hora", h="21:40") == "às 21:40", "texto do horário")


def p_fim():
    for it in list(j.fila.itens):
        j.fila.remover(it.id)
    j._sair_ok = True
    app.exit(0)


passos = [p_rolar, p_mover, p_mover2, p_mover3, p_arrastar2, p_tom2, p_fim]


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
print("FALHAS:", falhas or "nenhuma", flush=True)
n = 1 if falhas and rc == 0 else rc
print(f"V140 SAIU COM {n}", flush=True)
os._exit(n)
