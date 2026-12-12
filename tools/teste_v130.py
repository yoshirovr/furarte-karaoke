"""Teste da v1.3: artista e música separados nos vídeos do YouTube (canal e biblioteca ajudam a achar o lado,
parênteses saem), campo Artista com ⇄ na hora de adicionar (a correção vale pra biblioteca e pra fila), arrumar
uma vez as músicas antigas, artista na fila e na TV, e a aba YouTube descarregada depois de um tempo fora.

python tools/teste_v130.py <pasta_saida> [qualquer coisa]
"""
import faulthandler
import os
import shutil
import subprocess
import sys
import tempfile

faulthandler.dump_traceback_later(240, exit=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("FURARTE_DATA", os.path.join(os.environ.get("TEMP", "/tmp"), "furarte_teste_gui"))
if sys.platform.startswith("linux"):
    import furarte_karaoke.app  # noqa: E402,F401
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = ("--disable-gpu --disable-gpu-compositing"
                                                + (" --no-sandbox" if os.geteuid() == 0 else ""))
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    os.environ.setdefault("FURARTE_AO", "null")

from pathlib import Path  # noqa: E402

from PySide6.QtCore import Qt, QTimer, QUrl  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from furarte_karaoke import caminhos, config, estilo, importar, nomes, textos  # noqa: E402

textos.definir_idioma("pt")
config.set("tela_karaoke", "__janela__")
config.set("verificar_updates", False)
config.set("comecar_sozinho", 0)
config.set("quiosque", False)
config.set("pin_hash", "")
config.set("nomes_separados", False)          # o app vai arrumar as antigas ao abrir
saida = sys.argv[1]
os.makedirs(saida, exist_ok=True)
falhas = []
estado = {}


def conferir(cond, msg):
    print(("ok   " if cond else "FALHA ") + msg, flush=True)
    if not cond:
        falhas.append(msg)


# ------------------------------------------------------------ separar (sem janela)
K = nomes.compacto
CASOS = [
    (("Tim Maia - Gostava Tanto de Você (Karaokê Version)", "Karaokê Brasil", set()), ("Gostava Tanto de Você", "Tim Maia")),
    (("Bohemian Rhapsody - Queen | Karaoke Version | KaraFun", "KaraFun Karaoke", set()), ("Bohemian Rhapsody", "Queen")),
    (("Gostava Tanto de Você - Tim Maia (Karaokê)", "Canal X", {K("Tim Maia")}), ("Gostava Tanto de Você", "Tim Maia")),
    (("Evidências", "Chitãozinho & Xororó - Topic", set()), ("Evidências", "Chitãozinho & Xororó")),
    (("Evidências (Ao Vivo)", "Canal Karaokê", set()), ("Evidências", "")),
    (("KARAOKÊ - Legião Urbana - Tempo Perdido", "Karaoke Show", set()), ("Tempo Perdido", "Legião Urbana")),
    (("Ed Sheeran - Perfect (Karaoke Version)", "Sing King", set()), ("Perfect", "Ed Sheeran")),
    (("Perfect - Ed Sheeran", "EdSheeranVEVO", set()), ("Perfect", "Ed Sheeran")),
    (("Djavan - Oceano [Playback]", "", set()), ("Oceano", "Djavan")),
    (("Anunciação - Alceu Valença (Ao Vivo) [HD]", "", set()), ("Alceu Valença", "Anunciação")),   # sem pista: 1º = artista
]
for ent, esp in CASOS:
    r = nomes.separar(*ent)
    conferir(r == esp, f"separar {ent[0]!r} / {ent[1]!r} → {r}")
conferir(importar.adivinhar(Path("Gostava Tanto de Você - Tim Maia (Ao Vivo).mp4"), {}, {K("Tim Maia")})
         == ("Gostava Tanto de Você", "Tim Maia"), "importar: a biblioteca acha o lado do artista no nome do arquivo")
conferir(importar.adivinhar(Path("x.mp3"), {"title": "Oceano (Remastered 2011)", "artist": "Djavan"})
         == ("Oceano", "Djavan"), "importar: tira o que está entre parênteses do título das tags")

# ------------------------------------------------------------ biblioteca "de antes" (1.2): título inteiro + canal
FF = str(caminhos.achar_ffmpeg())
MIDIA = tempfile.mkdtemp(prefix="furarte_midia_")
VIDEO = os.path.join(MIDIA, "v.mp4")
subprocess.run([FF, "-y", "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=25:duration=6",
                "-f", "lavfi", "-i", "sine=f=440:duration=6", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                VIDEO], check=True, timeout=60)

QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
app = QApplication(sys.argv)
app.setStyleSheet(estilo.folha())

from furarte_karaoke.biblioteca import Biblioteca  # noqa: E402
from furarte_karaoke.fila import Fila, Item  # noqa: E402

ANTIGAS = {
    "tstv130a001": ("Tim Maia - Gostava Tanto de Você (Ao Vivo)", "Karaokê Brasil"),
    "tstv130a002": ("Evidências", "Sing King Karaoke"),
    "tstv130a003": ("Minha Música", "Fulano Editado"),          # editada à mão na 1.2: fica
}
b0 = Biblioteca()
for v in [v for v in b0.itens if v.startswith("tstv1")]:      # sobra de outro teste
    b0.remover(v)
for vid, (tit, can) in ANTIGAS.items():
    arq = b0.pasta / f"{vid}.mp4"
    shutil.copy(VIDEO, arq)
    b0.registrar(vid, arq, tit, can, 6)
f0 = Fila(b0)
for it in list(f0.itens):
    f0.remover(it.id)
f0.adicionar(Item(video_id="tstv130a001", titulo=ANTIGAS["tstv130a001"][0], participante="Paulo",
                  canal=ANTIGAS["tstv130a001"][1]))
f0.salvar()
del f0, b0

from furarte_karaoke.gui import DialogoItem, JanelaPrincipal  # noqa: E402

j = JanelaPrincipal()
j.resize(1300, 800)
j.show()
j.fila._garantir_download = lambda item: None        # vídeo "do YouTube" de mentira: não baixa nada


def foto(nome, w=None):
    (w or j).grab().save(os.path.join(saida, nome))


def caixa():
    from furarte_karaoke import caixas
    return caixas.atual() or QApplication.activeModalWidget()


# ------------------------------------------------------------ passos
def p_migrou():
    from furarte_karaoke import sistema
    j.painel_sis.parar()
    j.painel_sis._mostrar(sistema.Estado(baterias=[sistema.Bateria("BAT0", 80, "carregando")],
                                         som=sistema.Som("Fone", 92, False), wifi=sistema.WiFi(True, "Casa", 70)))
    j.cab.layout().activate()
    QApplication.processEvents()
    j.cab._timer.stop()                 # céu parado pra comparar com e sem o vidro
    img = j.cab.grab().toImage()
    j.cab.vidro = None
    sem = j.cab.grab().toImage()
    j.cab.vidro = j.painel_sis
    j.cab._timer.start(80)
    g = j.painel_sis.geometry()
    k = img.devicePixelRatio()
    pt = (int((g.left() - 2) * k), int(g.center().y() * k))   # dentro do vidro, antes do 1º ícone
    a, b = img.pixelColor(*pt), sem.pixelColor(*pt)
    conferir(a != b and a.lightness() <= b.lightness(), f"vidro fosco atrás dos ícones ({a.name()} x sem vidro {b.name()}, {g.getRect()})")
    img.save(os.path.join(saida, "m0_cabecalho.png"))
    bi = j.bib.itens
    conferir((bi["tstv130a001"]["titulo"], bi["tstv130a001"]["canal"]) == ("Gostava Tanto de Você", "Tim Maia"),
             f"antiga 'Artista - Música' separada ({bi['tstv130a001']['titulo']!r} / {bi['tstv130a001']['canal']!r})")
    conferir((bi["tstv130a002"]["titulo"], bi["tstv130a002"]["canal"]) == ("Evidências", ""),
             "antiga sem '-': o canal de karaokê sai do lugar do artista")
    conferir((bi["tstv130a003"]["titulo"], bi["tstv130a003"]["canal"]) == ("Minha Música", "Fulano Editado"),
             "editada à mão: fica como estava")
    conferir(config.get("nomes_separados") is True, "arruma só uma vez (marcado nas configurações)")
    it = next(i for i in j.fila.itens if i.video_id == "tstv130a001")
    conferir((it.titulo, it.canal) == ("Gostava Tanto de Você", "Tim Maia"), "quem já esperava na fila também")
    w = j._linhas[it.id][1]
    conferir(w.lb_musica._texto == "♪ Gostava Tanto de Você — Tim Maia", f"fila mostra o artista ({w.lb_musica._texto!r})")
    # adicionar um vídeo do YouTube que não está na biblioteca: a biblioteca (Tim Maia) acha o lado do artista
    j.pedir_adicionar("tstv130yt01", "Não Quero Dinheiro - Tim Maia (Karaokê)", "Karaokê Brasil", 200)


def p_add_dialogo():
    d = caixa()
    conferir(isinstance(d, DialogoItem), "abre o Adicionar")
    conferir((d.ed_titulo.text(), d.ed_artista.text()) == ("Não Quero Dinheiro", "Tim Maia"),
             f"já vem separado ({d.ed_titulo.text()!r} / {d.ed_artista.text()!r})")
    d.b_trocar.click()
    conferir((d.ed_titulo.text(), d.ed_artista.text()) == ("Tim Maia", "Não Quero Dinheiro"), "⇄ troca os dois")
    d.b_trocar.click()
    comp = d.ed_artista.completer().model()
    nomes_comp = [comp.index(r, 0).data() for r in range(comp.rowCount())]
    conferir("Tim Maia" in nomes_comp and "Sing King Karaoke" not in nomes_comp,
             f"Artista completa com os da biblioteca, sem canal de karaokê ({nomes_comp})")
    d.cb_nome.setEditText("Paulo")
    foto("m1_adicionar.png", d)
    d.ok.click()


def p_add_ok():
    it = next((i for i in j.fila.itens if i.video_id == "tstv130yt01"), None)
    conferir(it is not None and (it.titulo, it.canal) == ("Não Quero Dinheiro", "Tim Maia"),
             "entrou na fila com música e artista separados")
    # música da biblioteca sem artista: quem adiciona corrige, e vale pra biblioteca e pra quem já espera
    j.fila.adicionar(Item(video_id="tstv130a002", titulo="Evidências", participante="Bia"))
    j.pedir_adicionar("tstv130a002", "qualquer coisa", "Canal", 6)


def p_corrigir():
    d = caixa()
    conferir((d.ed_titulo.text(), d.ed_artista.text()) == ("Evidências", ""), "da biblioteca: usa o nome de lá")
    d.ed_artista.setText("Chitãozinho & Xororó")
    d.cb_nome.setEditText("Peki")
    d.ok.click()


def p_corrigir2():
    conferir(j.bib.itens["tstv130a002"]["canal"] == "Chitãozinho & Xororó", "artista digitado foi pra biblioteca")
    evid = [i for i in j.fila.itens if i.video_id == "tstv130a002"]
    conferir(len(evid) == 2 and all(i.canal == "Chitãozinho & Xororó" for i in evid),
             "quem já esperava a mesma música também ganhou o artista")
    # ⋮ Editar da fila: mudar o artista também vale pra biblioteca
    estado["bia"] = evid[0].id
    j.editar_item(evid[0].id)


def p_editar_fila():
    d = caixa()
    conferir(d.ed_artista.text() == "Chitãozinho & Xororó", "Editar da fila mostra o artista")
    d.ed_artista.setText("Chitãozinho e Xororó")
    d.ok.click()


def p_editar_fila2():
    conferir(j.bib.itens["tstv130a002"]["canal"] == "Chitãozinho e Xororó", "Editar da fila muda o artista na biblioteca")
    conferir(all(i.canal == "Chitãozinho e Xororó" for i in j.fila.itens if i.video_id == "tstv130a002"),
             "e em todo mundo que espera a mesma música")
    foto("m2_fila.png")
    # TV: tela "Próximo"
    j.anunciar()
    prox = j.fila.proximo()
    a = j.tela2.arte
    conferir(a.modo == "proximo" and (a.nome, a.musica, a.artista) == (prox.participante, prox.titulo, prox.canal),
             f"tela Próximo com o artista ({a.musica!r} / {a.artista!r})")
    conferir(j.tela2.prox_musica == prox.rotulo and " — " in j.tela2.prox_musica,
             f"aviso de próximo com música — artista ({j.tela2.prox_musica!r})")
    conferir(all(" — " in m for _n, m, *_ in j.tela2.fila_tela[:1]), f"painel Próximos com o artista ({j.tela2.fila_tela[:2]})")


def p_tv_foto():
    j.tela2.arte.grab().save(os.path.join(saida, "m3_proximo.png"))
    # outro artista: a tela acompanha
    prox = j.fila.proximo()
    j.fila.editar(prox.id, canal="Artista Trocado")
    j._fila_mudou()
    conferir(j.tela2.arte.artista == "Artista Trocado", "mudou o artista: a tela Próximo acompanha")


def p_yt():
    y = j.aba_yt
    if y is None:
        print("ok   (sem navegador nesta máquina: pula o teste do YouTube)")
        passos[:] = [p_fim]
        return
    y.DESCARREGAR_MS = 1500
    y._carregado = True               # não abre o YouTube de verdade: uma página local
    y.view.setUrl(QUrl("data:text/html,<h1>pagina%20de%20teste</h1>"))
    j.abas.setCurrentWidget(y)


def p_yt_sai():
    y = j.aba_yt
    estado["url"] = y.view.url().toString()
    j.abas.setCurrentWidget(j.aba_busca)
    conferir(y._t_descarregar.isActive(), "saiu da aba YouTube: conta o tempo pra descarregar")


def p_yt_conf():
    y = j.aba_yt
    conferir(y.descarregada(), f"ninguém voltou: aba YouTube descarregada ({y.page.lifecycleState()})")
    j.abas.setCurrentWidget(y)


def p_yt_voltou():
    y = j.aba_yt
    from PySide6.QtWebEngineCore import QWebEnginePage
    conferir(y.page.lifecycleState() == QWebEnginePage.LifecycleState.Active, "voltou: a página volta a funcionar")
    conferir(y.view.url().toString() == estado["url"], f"na mesma página de antes ({y.view.url().toString()[:40]})")
    # voltou antes do tempo: não descarrega
    j.abas.setCurrentWidget(j.aba_busca)
    j.abas.setCurrentWidget(y)
    conferir(not y._t_descarregar.isActive(), "voltou antes do tempo: não descarrega")
    j.abas.setCurrentWidget(j.aba_busca)


def p_espera():
    pass


def p_fim():
    for vid in [v for v in j.bib.itens if v.startswith("tstv1")]:
        j.bib.remover(vid)
    for it in list(j.fila.itens):
        j.fila.remover(it.id)
    j._sair_ok = True
    app.exit(0)


passos = [p_migrou, p_add_dialogo, p_add_ok, p_corrigir, p_corrigir2, p_editar_fila, p_editar_fila2, p_tv_foto,
          p_yt, p_espera, p_espera, p_yt_sai, p_espera, p_espera, p_espera, p_yt_conf, p_espera, p_espera, p_yt_voltou,
          p_fim]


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
print(f"V130 SAIU COM {n}", flush=True)
os._exit(n)
