"""Teste da v1.2: vídeos de karaokê na importação (🎤, sem letra, desmarcável), ✏ Editar… pra todas as músicas
(renomeia quem está esperando na fila, o histórico não), rolagem por pixel na velocidade das Configurações e o
estado do computador no cabeçalho (baterias, som pelo pactl, Wi-Fi) com /sys, pactl e nmcli falsos.

python tools/teste_v120.py <pasta_saida> [qualquer coisa]
"""
import faulthandler
import json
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

from PySide6.QtCore import QPoint, QPointF, QSize, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402
from PySide6.QtWidgets import QAbstractItemView, QApplication, QFileDialog, QListWidget, QListWidgetItem, QMessageBox  # noqa: E402

from furarte_karaoke import caminhos, config, estilo, importar, rolagem, sistema, textos  # noqa: E402

textos.definir_idioma("pt")
config.set("tela_karaoke", "__janela__")
config.set("verificar_updates", False)
config.set("comecar_sozinho", 0)
config.set("quiosque", False)
config.set("pin_hash", "")
config.set("audio_device", "auto")
config.set("rolagem", "devagar")
saida = sys.argv[1]
os.makedirs(saida, exist_ok=True)

# ------------------------------------------------------------ vídeos de teste
FF = str(caminhos.achar_ffmpeg())
MIDIA = tempfile.mkdtemp(prefix="furarte_midia_")
NOMES = {"A": "Tim Maia - Gostava Tanto de Você (Karaokê).mp4", "B": "Djavan - Oceano (Playback).mp4",
         "C": "Legião Urbana - Tempo Perdido.mp4"}
for i, n in enumerate(NOMES.values()):
    subprocess.run([FF, "-y", "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"testsrc=size=320x180:rate=25:duration={6 + i}", "-f", "lavfi", "-i",
                    f"sine=f={300 + 100 * i}:duration={6 + i}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    os.path.join(MIDIA, n)], check=True, timeout=60)

# ------------------------------------------------------------ computador falso (Linux: /sys, pactl, nmcli)
FALSO = Path(tempfile.mkdtemp(prefix="furarte_pc_"))


def bateria(nome, cap, status, tipo="Battery"):
    p = FALSO / "power_supply" / nome
    p.mkdir(parents=True, exist_ok=True)
    (p / "type").write_text(tipo + "\n")
    if cap is not None:
        (p / "capacity").write_text(f"{cap}\n")
    (p / "status").write_text(status + "\n")


bateria("BAT0", 80, "Charging")
bateria("BAT1", 10, "Discharging")
bateria("AC", None, "", tipo="Mains")
(FALSO / "net" / "wlan0" / "wireless").mkdir(parents=True)
(FALSO / "net" / "eth0").mkdir(parents=True)
ESTADO_FALSO = FALSO / "estado.json"


def falso(mudo=False, vol=75, wifi="conectado"):
    ESTADO_FALSO.write_text(json.dumps({"mudo": mudo, "vol": vol, "wifi": wifi}))


falso()
(FALSO / "pactl.py").write_text(r'''import json, sys, pathlib
e = json.loads((pathlib.Path(__file__).parent / "estado.json").read_text())
a = sys.argv[1:]
if a[:2] == ["list", "sinks"]:
    for n, (nome, desc, vol, mudo) in enumerate([
            ("alsa_output.usb-Caixa_USB-00.analog-stereo", "Caixa USB", 40, False),
            ("alsa_output.pci-0000_00_1f.3.analog-stereo", "Áudio interno Estéreo analógico", e["vol"], e["mudo"])]):
        print(f"Sink #{47 + n}\n\tState: RUNNING\n\tName: {nome}\n\tDescription: {desc}\n\tDriver: PipeWire")
        print("\tSample Specification: s16le 2ch 48000Hz\n\tChannel Map: front-left,front-right")
        print(f"\tMute: {'yes' if mudo else 'no'}")
        print(f"\tVolume: front-left: 49152 / {vol:3d}% / -7.50 dB,   front-right: 49152 / {vol:3d}% / -7.50 dB")
        print("\t        balance 0.00\n\tBase Volume: 65536 / 100% / 0.00 dB\n\tProperties:")
        print(f'\t\tdevice.description = "{desc}"\n')
elif a[:1] == ["info"]:
    print("Server Name: PulseAudio (on PipeWire 1.0.5)\nDefault Sink: alsa_output.pci-0000_00_1f.3.analog-stereo")
else:
    sys.exit(1)
''', encoding="utf-8")
(FALSO / "nmcli.py").write_text(r'''import json, pathlib
e = json.loads((pathlib.Path(__file__).parent / "estado.json").read_text())
print("no:Vizinho:40")
if e["wifi"] == "conectado":
    print("yes:Casa\\:5G:78")
''', encoding="utf-8")
(FALSO / "iwgetid.py").write_text('print("Casa")\n', encoding="utf-8")
(FALSO / "wireless").write_text(
    "Inter-| sta-|   Quality        |   Discarded packets               | Missed | WE\n"
    " face | tus | link level noise |  nwid  crypt   frag  retry   misc | beacon | 22\n"
    " wlan0: 0000   54.  -56.  -256        0      0      0      0      0        0\n")

ORIGINAL = {k: getattr(sistema, k) for k in ("LINUX", "WINDOWS", "RAIZ_BATERIAS", "RAIZ_REDE", "PROC_WIRELESS",
                                              "PACTL", "NMCLI", "IWGETID")}


def pc_falso():
    sistema.LINUX, sistema.WINDOWS = True, False
    sistema.RAIZ_BATERIAS = FALSO / "power_supply"
    sistema.RAIZ_REDE = FALSO / "net"
    sistema.PROC_WIRELESS = FALSO / "nao_tem"
    sistema.PACTL = [sys.executable, str(FALSO / "pactl.py")]
    sistema.NMCLI = [sys.executable, str(FALSO / "nmcli.py")]
    sistema.IWGETID = [sys.executable, str(FALSO / "iwgetid.py")]


QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
app = QApplication(sys.argv)
app.setStyleSheet(estilo.folha())

from furarte_karaoke.fila import Item  # noqa: E402
from furarte_karaoke.gui import DialogoConfig, DialogoEditar, DialogoImportar, JanelaPrincipal  # noqa: E402

j = JanelaPrincipal()
j.resize(1300, 800)
j.show()
for v in [v for v in j.bib.itens if importar.importado(v) or v == "tstv120yt01"]:   # sobra de outro teste
    j.bib.remover(v)
for it in list(j.fila.itens):
    j.fila.remover(it.id)
falhas = []
estado = {}


def conferir(cond, msg):
    print(("ok   " if cond else "FALHA ") + msg, flush=True)
    if not cond:
        falhas.append(msg)


def foto(nome, w=None):
    (w or j).grab().save(os.path.join(saida, nome))


def caixa():
    from furarte_karaoke import caixas
    return caixas.atual() or QApplication.activeModalWidget()


def linha(dlg, trecho):
    for r, d in enumerate(dlg.linhas):
        if trecho in d["arq"].name:
            return r
    return -1


def girar(lista, graus=120):
    vp = lista.viewport()
    c = QPointF(vp.width() / 2, vp.height() / 2)
    ev = QWheelEvent(c, vp.mapToGlobal(c), QPoint(0, 0), QPoint(0, -graus), Qt.NoButton, Qt.NoModifier,
                     Qt.NoScrollPhase, False)
    QApplication.sendEvent(vp, ev)


# ------------------------------------------------------------ passos
def p_unidades():
    for nome, sim in (("Tim Maia - Gostava Tanto de Você (Karaokê).mp4", True), ("abba_karaoke_version.mkv", True),
                      ("Djavan - Oceano (Playback).mp4", True), ("Hino (instrumental).mp4", True),
                      ("Legião Urbana - Tempo Perdido.mp4", False), ("Caraoquê da firma.mp4", False)):
        conferir(importar.eh_karaoke(Path(nome)) is sim, f"palpite karaokê pelo nome: {nome} → {sim}")
    conferir(sistema.qualidade(78) == "sinal_bom" and sistema.qualidade(90) == "sinal_otimo"
             and sistema.qualidade(40) == "sinal_razoavel" and sistema.qualidade(20) == "sinal_ruim", "palavras do sinal")
    if sys.platform == "win32":   # o que o Windows dá: não pode quebrar
        b, s, w = sistema.baterias_windows(), sistema.som_windows(), sistema.wifi_windows()
        print("   windows:", b, s, w, flush=True)
        conferir(isinstance(b, list), "Windows: bateria lida sem erro")
    pc_falso()
    sistema.NMCLI = ["nao_existe_nmcli_xyz"]
    sistema.PROC_WIRELESS = FALSO / "wireless"
    w = sistema.wifi_linux()
    conferir(w is not None and w.conectado and w.rede == "Casa" and w.sinal == 77,
             f"Wi-Fi sem nmcli: /proc/net/wireless + iwgetid ({w})")
    pc_falso()
    config.set("quiosque", True)          # caixas dentro da janela (o seletor de pasta fica controlável), sem PIN
    j.aplicar_quiosque()
    j.abrir_config()


def p_cfg():
    d = caixa()
    conferir(isinstance(d, DialogoConfig), "abre as Configurações")
    estado["cfg"] = d
    itens = [d.cb_rolagem.itemText(i) for i in range(d.cb_rolagem.count())]
    conferir(itens == ["Bem devagar", "Devagar", "Normal", "Rápida"] and d.cb_rolagem.currentData() == "devagar",
             f"Velocidade da rolagem: 4 opções, padrão Devagar ({itens})")
    foto("k1_config.png", d)
    d.b_imp_pasta.click()


def p_pasta():
    d = caixa()
    conferir(isinstance(d, QFileDialog), "seletor de pasta")
    d.setDirectory(MIDIA)
    d.accept()


def p_espera():
    pass


def p_lista():
    d = caixa()
    conferir(isinstance(d, DialogoImportar), "lista do Importar")
    estado["imp"] = d
    if len(d.linhas) < 3 and estado.setdefault("esperas", 0) < 20:   # ainda conferindo os arquivos
        estado["esperas"] += 1
        passos.insert(0, p_lista)
        return
    ra, rb, rc = (linha(d, x) for x in ("Tim Maia", "Djavan", "Legião"))
    print("   linhas:", [(x["arq"].name, x.get("ok")) for x in d.linhas], d.tab.rowCount(), d.lb.text(), flush=True)
    tab = d.tab
    ka, kb, kc = (tab.item(r, d.C_KARA) for r in (ra, rb, rc))
    conferir(ka.checkState() == Qt.Checked and kb.checkState() == Qt.Checked and kc.checkState() == Qt.Unchecked,
             "🎤 karaokê marcado pelo nome (Karaokê, Playback) e não no vídeo normal")
    conferir(tab.item(ra, d.C_MUS).text() == "Gostava Tanto de Você" and tab.item(ra, d.C_ART).text() == "Tim Maia",
             "nome limpo sem '(Karaokê)'")
    conferir("vem no vídeo" in tab.item(ra, d.C_LETRA).text(), "karaokê: letra 'vem no vídeo' (não busca)")
    conferir(not (tab.item(ra, d.C_CIMA).flags() & Qt.ItemIsEnabled), "karaokê: 'Letra por cima' desligada")
    conferir(d.linhas[ra]["ver"] >= 1 and d.linhas[ra].get("pedido") is None, "karaokê: nenhuma busca de letra pedida")
    conferir("procurando" in tab.item(rc, d.C_LETRA).text() or "✔" in tab.item(rc, d.C_LETRA).text()
             or "—" in tab.item(rc, d.C_LETRA).text() or "⚠" in tab.item(rc, d.C_LETRA).text(),
             f"vídeo normal busca a letra ({tab.item(rc, d.C_LETRA).text()})")
    kb.setCheckState(Qt.Unchecked)              # o palpite errou: não é karaokê
    conferir(bool(tab.item(rb, d.C_CIMA).flags() & Qt.ItemIsEnabled) and d.linhas[rb].get("pedido") is not None,
             "desmarcou karaokê: volta a buscar letra e libera 'Letra por cima'")
    tab.item(ra, d.C_CIMA).setCheckState(Qt.Checked)   # não pode valer (desligada)
    estado["linhas"] = (ra, rb, rc)
    foto("k2_lista.png", d)


def p_importar():
    estado["imp"].b_ok.click()


def p_fim_import():
    cx = caixa()
    if not isinstance(cx, QMessageBox):
        passos.insert(0, p_fim_import)
        return
    conferir("3 música(s) importada(s)" in cx.text(), f"importou as 3 ({cx.text()!r})")
    cx.button(QMessageBox.Ok).click()


def p_bib():
    estado["cfg"].reject()
    imp = {d["titulo"]: v for v, d in j.bib.itens.items() if importar.importado(v)}
    va, vb, vc = imp.get("Gostava Tanto de Você"), imp.get("Oceano"), imp.get("Tempo Perdido")
    conferir(all((va, vb, vc)), f"as 3 na biblioteca ({list(imp)})")
    estado.update(va=va, vb=vb, vc=vc)
    conferir(j.bib.karaoke(va) and not j.bib.letra(va) and not j.bib.letra_por_cima(va),
             "karaokê salvo: sem letra e sem 'por cima'")
    conferir(not j.bib.karaoke(vb) and not j.bib.karaoke(vc), "os outros não são karaokê")
    j.bib.definir_letra(va, "[00:01.00]teste")
    conferir(not j.bib.mostra_letra(va), "vídeo de karaokê nunca ganha letra do app na TV")
    j.bib.definir_letra(va, "")
    # uma música "do YouTube" (não importada) pra editar
    arq = j.bib.pasta / "tstv120yt01.mp4"
    shutil.copy(os.path.join(MIDIA, NOMES["C"]), arq)
    j.bib.registrar("tstv120yt01", arq, "Nome Antigo", "Canal Antigo", 8)
    j.fila.adicionar(Item(video_id="tstv120yt01", titulo="Nome Antigo", participante="Paulo", canal="Canal Antigo"))
    j.fila.adicionar(Item(video_id=vc, titulo="Tempo Perdido", participante="Peki"))
    j.fila.historico.append({"hora": "21:00", "participante": "Bia", "titulo": "Nome Antigo", "video_id": "tstv120yt01"})
    j.abas.setCurrentWidget(j.aba_bib)
    ab = j.aba_bib
    ab.atualizar()
    conferir(ab.b_editar.text().startswith("✏"), f"botão ✏ Editar… ({ab.b_editar.text()})")
    for i in range(ab.lista.count()):
        if ab.lista.item(i).data(Qt.UserRole)["video_id"] == "tstv120yt01":
            ab.lista.setCurrentRow(i)
    conferir(ab.b_editar.isEnabled(), "Editar liga também nas músicas do YouTube")
    textos_lista = [ab.lista.item(i).text() for i in range(ab.lista.count())]
    conferir(any("Gostava" in x and "karaokê" in x for x in textos_lista), "Biblioteca mostra 🎤 karaokê")
    foto("k3_biblioteca.png")
    ab.b_editar.click()


def p_editar_yt():
    d = caixa()
    conferir(isinstance(d, DialogoEditar), "abre o Editar")
    conferir(d.caixa_letra.isHidden() and d.ck_karaoke.isHidden() and not d.lb_yt.isHidden(),
             "YouTube: só nome e artista (sem letra, sem karaokê)")
    d.ed_mus.setText("Nome Novo")
    d.ed_art.setText("Artista Novo")
    foto("k4_editar_yt.png", d)
    d.accept()


def p_editar_yt2():
    dd = j.bib.itens["tstv120yt01"]
    conferir(dd["titulo"] == "Nome Novo" and dd["canal"] == "Artista Novo", "nome e artista mudaram na biblioteca")
    it = next(i for i in j.fila.itens if i.video_id == "tstv120yt01")
    conferir(it.titulo == "Nome Novo" and it.canal == "Artista Novo", "quem está esperando na fila ganhou o nome novo")
    conferir(j.fila.historico[-1]["titulo"] == "Nome Antigo", "o histórico da noite não muda")
    j.fila.historico.pop()
    ab = j.aba_bib
    for i in range(ab.lista.count()):
        if ab.lista.item(i).data(Qt.UserRole)["video_id"] == estado["va"]:
            ab.lista.setCurrentRow(i)
    ab.b_editar.click()


def p_editar_kara():
    d = caixa()
    conferir(isinstance(d, DialogoEditar) and not d.ck_karaoke.isHidden() and d.ck_karaoke.isChecked(),
             "importado de karaokê: caixinha 🎤 marcada")
    conferir(d.caixa_letra.isHidden(), "karaokê: a parte da letra fica escondida")
    d.ck_karaoke.setChecked(False)
    conferir(not d.caixa_letra.isHidden(), "desmarcou: aparece a letra")
    d._ver += 1
    foto("k5_editar_imp.png", d)
    d.ck_karaoke.setChecked(True)
    d.reject()


def p_editar_c():
    ab = j.aba_bib
    for i in range(ab.lista.count()):
        if ab.lista.item(i).data(Qt.UserRole)["video_id"] == estado["vc"]:
            ab.lista.setCurrentRow(i)
    ab.b_editar.click()


def p_editar_c2():
    d = caixa()
    d._ver += 1
    conferir(not d.ck_karaoke.isChecked() and not d.caixa_letra.isHidden(), "vídeo normal: letra aparece")
    d.ck_cima.setChecked(True)
    d.ck_karaoke.setChecked(True)          # na verdade era karaokê
    d.ed_mus.setText("Tempo Perdido (ao vivo)")
    d.accept()
    vc = estado["vc"]
    conferir(j.bib.karaoke(vc) and not j.bib.letra_por_cima(vc), "marcou karaokê no Editar: sem 'por cima'")


def p_editar_c3():
    vc = estado["vc"]
    it = next(i for i in j.fila.itens if i.video_id == vc)
    conferir(it.titulo == "Tempo Perdido (ao vivo)", "renomear importada também muda na fila")


def p_rolagem():
    vistas = {"Busca": j.aba_busca.lista, "Biblioteca": j.aba_bib.lista, "Fila": j.lista,
              "Pessoas": j.aba_pessoas.tab, "Histórico": j.aba_hist.tab}
    for nome, v in vistas.items():
        conferir(v.verticalScrollMode() == QAbstractItemView.ScrollPerPixel and hasattr(v, "_rodinha"),
                 f"{nome}: rola por pixel com a velocidade das Configurações")
    lst = QListWidget()
    rolagem.aplicar(lst)
    for i in range(80):
        it = QListWidgetItem(f"Música {i}")
        it.setSizeHint(QSize(200, 60))
        lst.addItem(it)
    lst.resize(300, 400)
    lst.show()
    QApplication.processEvents()
    estado["lst"] = lst
    medidas = {}
    for vel in ("bem_devagar", "devagar", "normal", "rapida"):
        config.set("rolagem", vel)
        sb = lst.verticalScrollBar()
        sb.setValue(0)
        girar(lst)
        medidas[vel] = sb.value()
    print("   pixels por giro:", medidas, flush=True)
    conferir(medidas["devagar"] == 30 and medidas["bem_devagar"] == 15 and medidas["normal"] == 60
             and medidas["rapida"] == 120, "1 giro = ¼, ½, 1 ou 2 músicas (linha de 60 px)")
    config.set("rolagem", "devagar")
    lst.verticalScrollBar().setValue(0)
    for _ in range(4):
        girar(lst, 30)                      # touchpad: giros pequenos somam
    conferir(lst.verticalScrollBar().value() == 30, f"giros pequenos somam ({lst.verticalScrollBar().value()})")
    lst.hide()


def p_painel():
    pc_falso()
    config.set("audio_device", "auto")
    falso()
    j.painel_sis.atualizar_agora()


def p_painel2():
    ps = j.painel_sis
    conferir(ps.isVisible(), "estado do computador aparece no cabeçalho")
    conferir(len(ps.baterias) == 2, f"uma por bateria (BAT0, BAT1; o carregador AC não conta) ({len(ps.baterias)})")
    if len(ps.baterias) == 2:
        b0, b1 = ps.baterias
        conferir(b0.toolTip() == "Bateria 1 (BAT0): 80%, carregando" and not b0.alerta, f"BAT0 ({b0.toolTip()!r})")
        conferir(b1.toolTip().startswith("Bateria 2 (BAT1): 10%, descarregando") and b1.alerta,
                 f"BAT1 descarregando abaixo de 15% fica vermelha ({b1.toolTip()!r})")
    conferir("Áudio interno Estéreo analógico" in ps.som.toolTip() and "75%" in ps.som.toolTip()
             and "com som" in ps.som.toolTip() and not ps.som.alerta, f"som da saída padrão ({ps.som.toolTip()!r})")
    conferir(ps.wifi.toolTip() == "Casa:5G (conectado) · sinal 78% (bom)", f"Wi-Fi ({ps.wifi.toolTip()!r})")
    foto("k6_cabecalho.png", j.cab)
    j.cab.grab().scaled(j.cab.width() * 2, j.cab.height() * 2).save(os.path.join(saida, "k6_cabecalho_2x.png"))
    config.set("audio_device", "pulse/alsa_output.usb-Caixa_USB-00.analog-stereo")
    falso(mudo=True, wifi="nao")
    ps.atualizar_agora()


def p_painel3():
    ps = j.painel_sis
    conferir("Caixa USB" in ps.som.toolTip() and "40%" in ps.som.toolTip(), f"som segue a saída escolhida no app ({ps.som.toolTip()!r})")
    config.set("audio_device", "auto")
    ps.atualizar_agora()


def p_painel4():
    ps = j.painel_sis
    conferir("mudo" in ps.som.toolTip() and ps.som.alerta, f"mudo: 🔇 vermelho ({ps.som.toolTip()!r})")
    conferir(ps.wifi.toolTip() == "Wi-Fi: não conectado" and not ps.wifi.isHidden(), "Wi-Fi: Não conectado")
    foto("k7_cabecalho_mudo.png", j.cab)
    falso(vol=0)
    ps.atualizar_agora()


def p_painel5():
    ps = j.painel_sis
    conferir(ps.som.alerta and "no zero" in ps.som.toolTip(), "volume 0% também fica vermelho")
    shutil.rmtree(FALSO / "power_supply")
    sistema.PACTL = ["nao_existe_pactl_xyz"]
    sistema.NMCLI = ["nao_existe_nmcli_xyz"]
    sistema.RAIZ_REDE = FALSO / "nao_tem"
    ps.atualizar_agora()


def p_painel6():
    ps = j.painel_sis
    conferir(not ps.isVisible() and not ps.baterias, "sem bateria, sem pactl e sem Wi-Fi: tudo escondido")
    for k, v in ORIGINAL.items():
        setattr(sistema, k, v)
    ps.atualizar_agora()


def p_fim():
    j._sair_ok = True
    app.exit(0)


passos = [p_unidades, p_cfg, p_pasta, p_espera, p_espera, p_espera, p_lista, p_espera, p_importar, p_espera,
          p_fim_import, p_bib, p_editar_yt, p_editar_yt2, p_editar_kara, p_editar_c, p_editar_c2, p_editar_c3, p_rolagem,
          p_painel, p_espera, p_espera, p_painel2, p_espera, p_espera, p_painel3, p_espera, p_espera, p_painel4,
          p_espera, p_espera, p_painel5, p_espera, p_espera, p_painel6, p_espera, p_fim]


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
for k, v in ORIGINAL.items():
    setattr(sistema, k, v)
config.set("rolagem", "devagar")
config.set("audio_device", "auto")
config.set("quiosque", False)
for it in list(j.fila.itens):
    j.fila.remover(it.id)
for v in [v for v in j.bib.itens if importar.importado(v) or v == "tstv120yt01"]:
    j.bib.remover(v)
shutil.rmtree(MIDIA, ignore_errors=True)
shutil.rmtree(FALSO, ignore_errors=True)
print("FALHAS:", falhas if falhas else "nenhuma", flush=True)
print("V120 SAIU COM", 1 if falhas else 0, flush=True)
os._exit(1 if falhas else 0)
