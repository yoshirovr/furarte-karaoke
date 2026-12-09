"""Teste da v1.1: importar músicas do computador (pasta com subpastas, atrás do PIN no quiosque), lista pra
conferir/corrigir, cópia com barra, 📁 na busca, letra (colar/editar), tela escura da letra nas músicas só de
áudio, faixa da letra por cima do vídeo e os botões de sincronia mexendo na letra.

python tools/teste_v110.py <pasta_saida> [qualquer coisa]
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
if sys.platform.startswith("linux"):   # igual ao teste_atalhos: xcb e o navegador sem placa de vídeo (CI como root)
    import furarte_karaoke.app  # noqa: E402,F401
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = ("--disable-gpu --disable-gpu-compositing"
                                                + (" --no-sandbox" if os.geteuid() == 0 else ""))
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    os.environ.setdefault("FURARTE_AO", "null")   # CI sem placa de som: o mpv acabaria o só-áudio na hora

from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox  # noqa: E402

from furarte_karaoke import caixas, caminhos, config, estilo, importar, textos  # noqa: E402
from furarte_karaoke.textos import t  # noqa: E402

textos.definir_idioma("pt")
config.set("tela_karaoke", "__janela__")
config.set("verificar_updates", False)
config.set("comecar_sozinho", 0)
config.set("quiosque", False)
config.set("pin_hash", "")
config.set("atraso_equip", 0.0)
saida = sys.argv[1]
os.makedirs(saida, exist_ok=True)

# ------------------------------------------------------------ arquivos de teste (feitos com o ffmpeg)
FF = str(caminhos.achar_ffmpeg())
MIDIA = tempfile.mkdtemp(prefix="furarte_midia_")
os.makedirs(os.path.join(MIDIA, "sub", "sub2"))


def ff(*args):
    subprocess.run([FF, "-y", "-nostdin", "-loglevel", "error", *args], check=True, timeout=60)


ff("-f", "lavfi", "-i", "testsrc=size=640x360:rate=25:duration=14", "-f", "lavfi", "-i", "sine=f=440:duration=14",
   "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", os.path.join(MIDIA, "Queen - Bohemian Rhapsody (Official Video).mp4"))
capa = os.path.join(MIDIA, "capa.png")
ff("-f", "lavfi", "-i", "testsrc2=size=160x160", "-frames:v", "1", capa)
ff("-f", "lavfi", "-i", "sine=f=330:duration=10", "-i", capa, "-map", "0", "-map", "1", "-c:a", "libmp3lame",
   "-c:v", "mjpeg", "-disposition:v", "attached_pic", "-metadata", "title=Evidências",
   "-metadata", "artist=Chitãozinho & Xororó", os.path.join(MIDIA, "sub", "01 faixa.mp3"))
os.remove(capa)
ff("-f", "lavfi", "-i", "sine=f=550:duration=30", os.path.join(MIDIA, "sub", "sub2", "Garota de Ipanema.flac"))
with open(os.path.join(MIDIA, "sub", "virus.mp4"), "w") as f:
    f.write("MZ isto nao e video")
with open(os.path.join(MIDIA, "leiame.txt"), "w") as f:
    f.write("não é mídia")

QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
app = QApplication(sys.argv)
app.setStyleSheet(estilo.folha())

from furarte_karaoke.fila import Item  # noqa: E402
from furarte_karaoke.gui import DialogoConfig, DialogoImportar, DialogoLetra, JanelaPrincipal  # noqa: E402
from furarte_karaoke.player import OV_LETRA  # noqa: E402

j = JanelaPrincipal()
j.resize(1300, 800)
j.show()
for v in [v for v in j.bib.itens if importar.importado(v)]:   # sobra de outro teste
    j.bib.remover(v)
falhas = []
estado = {}
LRC = "[00:00.50]Olha que coisa mais linda\n[00:03.00]Mais cheia de graça\n[00:06.00]É ela, menina\n[00:09.00]Que vem e que passa"


def conferir(cond, msg):
    print(("ok   " if cond else "FALHA ") + msg, flush=True)
    if not cond:
        falhas.append(msg)


def foto(nome, w=None):
    (w or j).grab().save(os.path.join(saida, nome))


def importadas():
    return {v: d for v, d in j.bib.itens.items() if importar.importado(v)}


def linha(dlg, trecho):
    for r, d in enumerate(dlg.linhas):
        if trecho in d["arq"].name:
            return r
    return -1


# ------------------------------------------------------------ passos (cada um agenda o próximo antes de rodar)
def p_inicio():
    config.set("pin_hash", caixas._hash_pin("1234"))
    config.set("quiosque", True)
    j.aplicar_quiosque()
    j.abrir_config()                       # pede o PIN


def p_pin():
    d = caixas.atual()
    conferir(isinstance(d, caixas.DialogoPin), "Configurações (e o Importar) atrás do PIN no quiosque")
    d.ed.setText("1234")
    d.ok()


def p_cfg():
    d = caixas.atual()
    conferir(isinstance(d, DialogoConfig), "PIN certo → Configurações")
    estado["cfg"] = d
    conferir(d.b_imp_arq.isVisible() and d.b_imp_pasta.isVisible(), "botões Importar arquivos / Importar pasta")
    foto("i1_config.png")
    d.b_imp_pasta.click()                  # escolher pasta (dentro da janela no quiosque)


def p_pasta():
    d = caixas.atual()
    conferir(isinstance(d, QFileDialog), "Importar pasta abre o seletor dentro da janela")
    d.setDirectory(MIDIA)                  # pasta atual, sem nome digitado = escolhe ela
    d.accept()


def p_espera():
    d = caixas.atual()
    if isinstance(d, QFileDialog):
        print("   (seletor ainda aberto:", d.directory().absolutePath(), d.selectedFiles(), d.isVisible(), ")", flush=True)


def p_lista():
    d = caixas.atual()
    conferir(isinstance(d, DialogoImportar), "abre a lista do que vai entrar")
    estado["imp"] = d
    conferir(len(d.linhas) == 4, f"4 arquivos de mídia achados nas subpastas, sem o .txt ({len(d.linhas)})")
    r_v, r_m, r_f, r_x = (linha(d, x) for x in ("Queen", "faixa.mp3", "Ipanema", "virus"))
    tab = d.tab
    conferir(tab.item(r_v, 0).text() == "Bohemian Rhapsody" and tab.item(r_v, 1).text() == "Queen",
             "vídeo: 'Artista - Música (Official Video)' vira música + artista")
    conferir("vídeo" in tab.item(r_v, d.C_TIPO).text(), "vídeo marcado como vídeo")
    conferir(tab.item(r_m, 0).text() == "Evidências" and tab.item(r_m, 1).text() == "Chitãozinho & Xororó",
             "mp3: nome e artista das tags")
    conferir("áudio" in tab.item(r_m, d.C_TIPO).text() and tab.item(r_f, 0).text() == "Garota de Ipanema",
             "flac: nome do arquivo, áudio")
    conferir(not d.linhas[r_x]["ok"] and not (tab.item(r_x, 0).flags() & Qt.ItemIsUserCheckable)
             and "não é vídeo" in tab.item(r_x, d.C_AVISO).text(), "arquivo falso .mp4 fica de fora (não é mídia)")
    conferir(bool(tab.item(r_v, d.C_CIMA).flags() & Qt.ItemIsUserCheckable)
             and not (tab.item(r_m, d.C_CIMA).flags() & Qt.ItemIsUserCheckable), "'Letra por cima' só nos vídeos")
    conferir(d.b_ok.isEnabled() and "(3)" in d.b_ok.text(), f"botão Importar (3) ({d.b_ok.text()})")
    tab.item(r_f, 0).setText("Garota de Ipanema (teste)")      # corrige o nome
    tab.item(r_v, d.C_CIMA).setCheckState(Qt.Checked)                 # letra por cima no vídeo
    estado["linhas"] = (r_v, r_m, r_f)
    foto("i2_lista.png", d)
    print("   letras:", [tab.item(r, d.C_LETRA).text() for r in range(tab.rowCount())], flush=True)


def p_importar():
    d = estado["imp"]
    d.b_ok.click()


def p_fim_import():
    cx = caixas.atual()
    if not isinstance(cx, QMessageBox):    # ainda copiando / medindo o volume
        passos.insert(0, p_fim_import)
        return
    conferir("3 música(s) importada(s)" in cx.text(), f"aviso do fim ({cx.text()!r})")
    foto("i3_fim.png")
    cx.button(QMessageBox.Ok).click()


def p_conferir_bib():
    imp = importadas()
    conferir(len(imp) == 3, f"3 músicas na biblioteca ({len(imp)})")
    por_nome = {d["titulo"]: (v, d) for v, d in imp.items()}
    v_vid, d_vid = por_nome.get("Bohemian Rhapsody", (None, {}))
    v_mp3, d_mp3 = por_nome.get("Evidências", (None, {}))
    v_flac, d_flac = por_nome.get("Garota de Ipanema (teste)", (None, {}))
    conferir(bool(v_flac), "nome corrigido na lista vale")
    conferir(d_vid.get("tipo") == "video" and d_mp3.get("tipo") == "audio" and d_flac.get("tipo") == "audio", "tipos")
    conferir(d_vid.get("letra_por_cima") is True and not d_mp3.get("letra_por_cima"), "letra por cima só no vídeo marcado")
    conferir(all(j.bib.arquivo(v) for v in imp), "arquivos copiados pra pasta da biblioteca")
    conferir(j.bib.arquivo(v_vid).suffix == ".mp4" and j.bib.arquivo(v_flac).suffix == ".flac", "mantém a extensão")
    conferir(bool(j.bib.arquivo_thumb(v_vid)) and bool(j.bib.arquivo_thumb(v_mp3)) and not j.bib.arquivo_thumb(v_flac),
             "miniatura: quadro do vídeo e capa do mp3 (flac sem capa)")
    conferir(os.path.isfile(os.path.join(MIDIA, "sub", "01 faixa.mp3")), "original continua no lugar (cópia)")
    conferir(j.bib.tamanho_bytes() > 0, "tamanho da biblioteca conta os importados")
    estado.update(v_vid=v_vid, v_mp3=v_mp3, v_flac=v_flac)
    estado["cfg"].b_imp_pasta.click()      # de novo a mesma pasta: tudo "já está na biblioteca"


def p_pasta2():
    d = caixas.atual()
    d.setDirectory(MIDIA)                  # pasta atual, sem nome digitado = escolhe ela
    d.accept()


def p_lista2():
    d = caixas.atual()
    conferir(isinstance(d, DialogoImportar), "segunda importação abre a lista")
    ja = [r for r in range(d.tab.rowCount()) if "já está" in d.tab.item(r, d.C_AVISO).text()]
    conferir(len(ja) == 3 and not d.b_ok.isEnabled(), f"mesmos arquivos vêm desmarcados: já na biblioteca ({len(ja)})")
    foto("i4_ja_importadas.png", d)
    d.reject()


def p_fecha_cfg():
    estado["cfg"].reject()


def p_busca():
    j.aba_busca.ed.setText("garota")
    j.aba_busca._mostrar_biblioteca("garota")
    textos_lista = [j.aba_busca.lista.item(i).text() for i in range(j.aba_busca.lista.count())]
    conferir(any("📁" in x and "Garota" in x for x in textos_lista), f"busca mostra a importada com 📁 ({textos_lista})")
    j.aba_busca.ed.setText("")
    j.aba_busca._mostrar_biblioteca("")
    foto("i5_busca.png")


def p_letra_dlg():
    ab = j.aba_bib
    ab.atualizar()
    for i in range(ab.lista.count()):
        if ab.lista.item(i).data(Qt.UserRole)["video_id"] == estado["v_flac"]:
            ab.lista.setCurrentRow(i)
    conferir(ab.b_letra.isEnabled(), "botão Letra liga nas importadas")
    ab.b_letra.click()


def p_letra_cola():
    d = caixas.atual()
    conferir(isinstance(d, DialogoLetra), "abre a janela da letra")
    conferir(not d.ck_cima.isVisible(), "só áudio: sem a opção 'por cima do vídeo'")
    d._ver += 1                            # ignora a busca automática que ela começou
    d.texto.setPlainText(LRC)
    foto("i6_letra.png", d)
    d.accept()


def p_tocar_audio():
    conferir(j.bib.letra(estado["v_flac"]).startswith("[00:00.50]"), "letra colada fica salva na música")
    j.bib.definir_letra(estado["v_vid"], LRC)
    for it in list(j.fila.itens):
        j.fila.remover(it.id)
    j.fila.adicionar(Item(video_id=estado["v_flac"], titulo="Garota de Ipanema (teste)", participante="Paulo", tom=0))
    j.fila.adicionar(Item(video_id=estado["v_vid"], titulo="Bohemian Rhapsody", participante="Peki", tom=0))
    j.comecar()


def p_tela_letra():
    t2 = j.tela2
    conferir(t2.modo_letra == "tela" and t2.pilha.currentWidget() is t2.tela_letra,
             "só áudio: tela escura da letra na TV")
    conferir(t2.letra is not None and t2.letra.sincronizada, "letra sincronizada carregada")


def p_tela_letra2():
    t2 = j.tela2
    conferir(t2.tempo_letra() > 1.0, f"a letra anda com a música ({t2.tempo_letra():.2f} s)")
    foto("i7_tv_audio.png", t2)
    img = t2.previa(480)
    conferir(img is not None and img.width() == 480, "prévia do operador mostra a tela da letra")
    eq = t2.atraso
    j.mudar_atraso(+0.05)
    j.mudar_atraso(+0.05)
    conferir(abs(j.bib.atraso_letra(estado["v_flac"]) - 0.1) < 1e-6 and abs(t2.atraso_letra - 0.1) < 1e-6,
             "Letra atrasada: anda a letra (+0,10 s salvo na música)")
    conferir(t2.atraso == eq and j.bib.atraso(estado["v_flac"]) == 0.0, "…e o áudio não muda")
    j.pular()


def p_anuncio():
    j.comecar()                            # vídeo com letra por cima


def p_faixa():
    t2 = j.tela2
    conferir(t2.modo_letra == "faixa" and t2.pilha.currentWidget() is t2.video, "vídeo com 'letra por cima'")


def p_faixa2():
    t2 = j.tela2
    conferir(OV_LETRA in t2._ovs, "faixa da letra por cima do vídeo (overlay)")
    img = t2.previa(640)
    if img is not None:
        img.save(os.path.join(saida, "i8_tv_video.png"))
    j.pular()


def p_remover():
    v = estado["v_vid"]
    arq, mini = j.bib.arquivo(v), j.bib.arquivo_thumb(v)
    j.bib.remover(v)
    conferir(not arq.exists() and not mini.exists(), "remover apaga o vídeo e a miniatura")


def p_fim():
    j._sair_ok = True
    app.exit(0)


passos = [p_inicio, p_pin, p_cfg, p_pasta, p_espera, p_espera, p_espera, p_lista, p_importar, p_espera,
          p_fim_import, p_conferir_bib, p_pasta2, p_espera, p_espera, p_lista2, p_fecha_cfg, p_busca, p_letra_dlg,
          p_letra_cola, p_tocar_audio, p_espera, p_tela_letra, p_espera, p_tela_letra2, p_espera, p_anuncio,
          p_espera, p_faixa, p_espera, p_faixa2, p_espera, p_remover, p_fim]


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
conferir(not passos, f"todos os passos rodaram (faltou {[p.__name__ for p in passos]})")
config.set("quiosque", False)
config.set("pin_hash", "")
for it in list(j.fila.itens):
    j.fila.remover(it.id)
for v in [v for v in j.bib.itens if importar.importado(v)]:
    j.bib.remover(v)
shutil.rmtree(MIDIA, ignore_errors=True)
print("FALHAS:", falhas if falhas else "nenhuma", flush=True)
print("V110 SAIU COM", 1 if falhas else 0, flush=True)
os._exit(1 if falhas else 0)
