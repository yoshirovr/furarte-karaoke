"""Teste da v1.0: Limpar fila e Nova noite nas Configurações (atrás do PIN no quiosque), com a faixa de Desfazer
na janela principal (o tempo não corre com as Configurações abertas).

python tools/teste_v100.py <pasta_saida> <video_id>
"""
import faulthandler
import os
import sys

faulthandler.dump_traceback_later(150, exit=True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("FURARTE_DATA", os.path.join(os.environ.get("TEMP", "/tmp"), "furarte_teste_gui"))
if sys.platform.startswith("linux"):   # igual ao teste_atalhos: xcb e o navegador sem placa de vídeo (CI como root)
    import furarte_karaoke.app  # noqa: E402,F401
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = ("--disable-gpu --disable-gpu-compositing"
                                                + (" --no-sandbox" if os.geteuid() == 0 else ""))
    os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox  # noqa: E402

from furarte_karaoke import caixas, config, estilo, textos  # noqa: E402
from furarte_karaoke.textos import t  # noqa: E402

textos.definir_idioma("pt")
config.set("tela_karaoke", "__janela__")
config.set("verificar_updates", False)
config.set("comecar_sozinho", 0)
config.set("quiosque", False)
config.set("pin_hash", "")
saida, vid = sys.argv[1], sys.argv[2]
QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
app = QApplication(sys.argv)
app.setStyleSheet(estilo.folha())

from furarte_karaoke.fila import Item  # noqa: E402
from furarte_karaoke.gui import DialogoConfig, JanelaPrincipal  # noqa: E402

j = JanelaPrincipal()
j.resize(1300, 800)
j.show()
falhas = []
NOMES = ["Bjorn Rex", "Paulo", "Peki"]
exportado = os.path.join(saida, "historico_noite.txt")
estado = {}


def conferir(cond, msg):
    print(("ok   " if cond else "FALHA ") + msg, flush=True)
    if not cond:
        falhas.append(msg)


def foto(nome):
    j.grab().save(os.path.join(saida, nome))


def nomes_fila():
    return [i.participante for i in j.fila.itens]


def botao_com(cx, texto):
    return next((b for b in cx.buttons() if b.text() == texto), None)


# ------------------------------------------------------------ passos (cada um agenda o próximo antes de rodar)
def p_inicio():
    for it in list(j.fila.itens):
        j.fila.remover(it.id)
    for nome in NOMES:
        j.fila.adicionar(Item(video_id=vid, titulo="Música de " + nome, participante=nome, tom=0))
    j.fila.historico = [{"hora": "21:0" + str(n), "participante": nome, "titulo": "Antes " + nome,
                         "video_id": vid, "tom": 0, "sem_voz": False, "filtro_voz": False}
                        for n, nome in enumerate(NOMES)]
    j.fila._salvar_hist()
    j.fila.historico_mudou.emit()
    config.set("pin_hash", caixas._hash_pin("1234"))
    config.set("quiosque", True)
    j.aplicar_quiosque()
    conferir(not j.barra_desfazer.isVisible(), "sem limpeza: faixa do Desfazer escondida")


def p_config():
    j.abrir_config()                       # pede o PIN


def p_pin():
    d = caixas.atual()
    conferir(isinstance(d, caixas.DialogoPin), "Configurações pedem o PIN antes (Limpar fila protegido)")
    d.ed.setText("1234")
    d.ok()


def p_cfg():
    d = caixas.atual()
    conferir(isinstance(d, DialogoConfig), "PIN certo → Configurações")
    estado["cfg"] = d
    conferir(d.b_limpar_fila.isEnabled() and d.b_nova_noite.isEnabled(), "botões Limpar fila e Nova noite")
    foto("v1_config.png")
    d.b_limpar_fila.click()                # pergunta (fica parado na caixa)


def p_limpar_pergunta():
    cx = caixas.atual()
    conferir(isinstance(cx, QMessageBox) and "3 músicas" in cx.text(), "Limpar fila confirma com a contagem")
    foto("v2_limpar_pergunta.png")
    cx.button(QMessageBox.Yes).click()


def p_limpou():
    d = estado["cfg"]
    conferir(caixas.atual() is d, "volta pras Configurações")
    conferir(j.fila.itens == [], f"fila vazia ({nomes_fila()})")
    conferir(len(j.fila.historico) == 3, "Limpar fila não mexe no histórico")
    conferir(not d.b_limpar_fila.isEnabled() and d.b_limpar_fila.text().endswith(t("fila_limpa_curto")),
             "botão vira ✔ Fila limpa")
    conferir(j._desf_seg == 20, f"Desfazer começa com 20 s ({j._desf_seg})")


def p_espera_cfg():
    pass                                   # ~1,4 s com as Configurações abertas


def p_fecha_cfg():
    conferir(j._desf_seg == 20, f"tempo do Desfazer parado com as Configurações abertas ({j._desf_seg})")
    estado["cfg"].reject()


def p_faixa():
    conferir(j.barra_desfazer.isVisible(), "faixa 'Fila limpa · Desfazer' na janela principal")
    conferir("Fila limpa (3 músicas)" in j.lb_desfazer.text(), f"texto da faixa ({j.lb_desfazer.text()!r})")
    foto("v3_desfazer.png")


def p_espera():
    pass


def p_conta():
    conferir(j._desf_seg < 20, f"com a janela livre o tempo corre ({j._desf_seg} s)")
    j.fila.adicionar(Item(video_id=vid, titulo="Chegou depois", participante="Novo", tom=0))
    j.b_desfazer.click()


def p_desfez():
    conferir(nomes_fila() == NOMES + ["Novo"], f"Desfazer devolve na ordem, na frente de quem chegou ({nomes_fila()})")
    conferir(not j.barra_desfazer.isVisible() and j._desf is None, "faixa some depois do Desfazer")
    j.fila.remover(j.fila.itens[-1].id)
    j.nova_noite()                         # pergunta (com Exportar)


def p_nova_pergunta():
    cx = caixas.atual()
    conferir(isinstance(cx, QMessageBox) and "3 músicas" in cx.text(), "Nova noite confirma com a contagem")
    b = botao_com(cx, t("nova_noite_exportar"))
    conferir(b is not None and botao_com(cx, t("nova_noite_sim")) is not None, "botões Exportar e limpar / Limpar")
    foto("v4_nova_noite.png")
    if os.path.exists(exportado):
        os.remove(exportado)
    b.click()                              # abre o salvar arquivo


def p_nova_salvar():
    d = caixas.atual()
    conferir(isinstance(d, QFileDialog), "Exportar abre o salvar arquivo (dentro da janela)")
    d.selectFile(exportado)
    d.accept()


def p_nova_feita():
    conferir(os.path.exists(exportado) and "Antes Paulo" in open(exportado, encoding="utf-8").read(),
             "histórico exportado antes de limpar")
    conferir(j.fila.itens == [] and j.fila.historico == [], "Nova noite: fila e histórico vazios")
    conferir(j.barra_desfazer.isVisible() and "Nova noite" in j.lb_desfazer.text(),
             f"faixa da Nova noite ({j.lb_desfazer.text()!r})")
    j.b_desfazer.click()


def p_nova_desfeita():
    conferir(nomes_fila() == NOMES and len(j.fila.historico) == 3, "Desfazer devolve fila e histórico")
    j.nova_noite()


def p_nova_cancela():
    caixas.atual().button(QMessageBox.Cancel).click()


def p_cancelou():
    conferir(nomes_fila() == NOMES and len(j.fila.historico) == 3, "Cancelar na Nova noite não limpa nada")
    j.limpar_fila()


def p_limpar_direto():
    caixas.atual().button(QMessageBox.Yes).click()


def p_some_sozinha():
    conferir(j.fila.itens == [] and j.barra_desfazer.isVisible(), "limpou de novo")
    j._desf_seg = 1                        # pula pro fim da contagem


def p_sumiu():
    conferir(not j.barra_desfazer.isVisible() and j._desf is None, "faixa some sozinha no fim da contagem")
    j.limpar_fila()


def p_vazia():
    cx = caixas.atual()
    conferir(isinstance(cx, QMessageBox) and t("fila_ja_vazia") in cx.text(), "fila vazia: só avisa")
    cx.button(QMessageBox.Ok).click()


def p_fim():
    j._sair_ok = True
    app.exit(0)


passos = [p_inicio, p_config, p_pin, p_cfg, p_limpar_pergunta, p_limpou, p_espera_cfg, p_fecha_cfg, p_faixa,
          p_espera, p_conta, p_desfez, p_nova_pergunta, p_nova_salvar, p_nova_feita, p_nova_desfeita,
          p_nova_cancela, p_cancelou, p_limpar_direto, p_some_sozinha, p_espera, p_sumiu, p_vazia, p_fim]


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
print("FALHAS:", falhas if falhas else "nenhuma", flush=True)
print("V100 SAIU COM", 1 if falhas else 0, flush=True)
os._exit(1 if falhas else 0)
