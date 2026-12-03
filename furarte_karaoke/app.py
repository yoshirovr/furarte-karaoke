"""Abre o FurArte Karaokê (python rodar.py  ou  python -m furarte_karaoke)."""
from __future__ import annotations

import faulthandler
import logging
import os
import sys
import threading
import time
import traceback

if sys.platform.startswith("linux"):
    # o mpv desenha dentro da janela pelo id nativo, que só existe no X11 (Wayland roda via XWayland)
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
    if getattr(sys, "frozen", False):
        # AppImage: o sandbox do Chromium (aba YouTube) precisa de "user namespaces", que o Ubuntu 24.04+ e outros
        # bloqueiam; sem ele o navegador derrubava o app inteiro no primeiro clique na aba
        os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
        # plugins de tema do sistema (qt6ct, KDE, GTK) são de outra versão do Qt e derrubam o app
        _meu = getattr(sys, "_MEIPASS", "")
        _pp = [x for x in os.environ.get("QT_PLUGIN_PATH", "").split(os.pathsep) if x and _meu and x.startswith(_meu)]
        if _pp:
            os.environ["QT_PLUGIN_PATH"] = os.pathsep.join(_pp)
        else:
            os.environ.pop("QT_PLUGIN_PATH", None)
        for _k in ("QT_QPA_PLATFORMTHEME", "QT_STYLE_OVERRIDE"):
            os.environ.pop(_k, None)

from PySide6.QtCore import QLibraryInfo, Qt, QtMsgType, QTranslator, QUrl, Signal, qInstallMessageHandler
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QMessageBox, QProgressBar, QVBoxLayout

from . import VERSAO, caminhos, config, dependencias, estilo
from .textos import definir_idioma, idioma, t


class DialogoDependencias(QDialog):
    _prog = Signal(str, float)
    _fim = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(t("deps_titulo"))
        self.setWindowIcon(QIcon(caminhos.recurso("icone.png")))
        self.setMinimumWidth(440)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        v = QVBoxLayout(self)
        txt = QLabel(t("deps_texto"))
        txt.setWordWrap(True)
        v.addWidget(txt)
        self.lb = QLabel("")
        v.addWidget(self.lb)
        self.barra = QProgressBar()
        self.barra.setRange(0, 1000)
        v.addWidget(self.barra)
        self.erro = ""
        self._prog.connect(self._mostrar)
        self._fim.connect(self._acabou)
        threading.Thread(target=self._rodar, daemon=True).start()

    def _mostrar(self, etapa: str, f: float) -> None:
        self.lb.setText(t("deps_baixando", x=etapa))
        self.barra.setValue(int(f * 1000))

    def _rodar(self) -> None:
        for nome, fn in dependencias.ETAPAS:
            try:
                self._prog.emit(nome, 0.0)
                fn(lambda e, f: self._prog.emit(e, f))
            except Exception as e:  # noqa: BLE001
                self._fim.emit(t("deps_linux") if nome == "mpv" and not caminhos.WINDOWS
                               else t("deps_erro", x=nome, e=e))
                return
        self._fim.emit("")

    def _acabou(self, erro: str) -> None:
        self.erro = erro
        if erro:
            self.reject()
        else:
            self.accept()

    def closeEvent(self, ev) -> None:
        ev.ignore()   # não dá pra fechar no meio do download


def _log() -> None:
    """furarte.log na pasta de dados (o .exe não tem console): ajuda a descobrir problema de quem usa."""
    arq = caminhos.pasta_dados() / "furarte.log"
    try:
        if arq.is_file() and arq.stat().st_size > 2_000_000:
            arq.replace(arq.with_suffix(".log.old"))
    except OSError:
        pass
    logging.basicConfig(filename=arq, level=logging.INFO, encoding="utf-8",
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    def erro(tipo, valor, tb):
        logging.getLogger("furarte").error("erro não tratado: %s", "".join(traceback.format_exception(tipo, valor, tb)))
        sys.__excepthook__(tipo, valor, tb)
    sys.excepthook = erro
    _travamentos(arq.with_name("furarte-crash.log"))
    logging.getLogger("furarte").info("v%s · %s · python %s · %s", VERSAO, sys.platform, sys.version.split()[0],
                                      "exe" if getattr(sys, "frozen", False) else "fonte")


_crash = None
_NAV_ABRINDO = "navegador_abrindo"
_ABERTO = "app_aberto"        # existe enquanto o app está aberto: se sobrar, da última vez ele caiu


def _travamentos(arq) -> None:
    """Quando o app cai de vez (erro do Qt/Chromium/driver), o Python não vê nada: grava o que der num arquivo."""
    global _crash
    try:
        if arq.is_file() and arq.stat().st_size > 1_000_000:
            arq.replace(arq.with_suffix(".log.old"))
        _crash = open(arq, "a", encoding="utf-8", buffering=1)
        _crash.write(f"\n===== v{VERSAO} {time.strftime('%Y-%m-%d %H:%M:%S')} =====\n")
        if sys.platform != "win32":   # no Windows ele anota até exceção tratada (o LuaJIT do mpv usa várias)
            faulthandler.enable(file=_crash, all_threads=True)
        if sys.platform.startswith("linux") and not os.isatty(2):
            os.dup2(_crash.fileno(), 2)    # mensagens do Chromium/Mesa/mpv vão pro mesmo arquivo
    except OSError:
        pass
    log_qt = logging.getLogger("qt")

    def msg_qt(tipo, ctx, texto):
        if tipo in (QtMsgType.QtDebugMsg, QtMsgType.QtInfoMsg) or ctx.category == "js":   # js = console do YouTube
            return
        (log_qt.error if tipo in (QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg) else log_qt.warning)(texto)
    qInstallMessageHandler(msg_qt)


def _navegador_seguro() -> str:
    """Se o app caiu enquanto abria o navegador do YouTube, nas próximas vezes ele abre sem placa de vídeo.
    Devolve "navegador" (caiu abrindo o YouTube), "caiu" (caiu em outra hora) ou ""."""
    pasta = caminhos.pasta_dados()
    log = logging.getLogger("furarte")
    marca, aberto = pasta / _NAV_ABRINDO, pasta / _ABERTO
    caiu = ""
    if marca.is_file():
        log.warning("caiu abrindo o navegador da última vez: navegador sem placa de vídeo")
        config.set("navegador_sem_gpu", True)
        marca.unlink(missing_ok=True)
        caiu = "navegador"
    elif aberto.is_file():
        log.warning("o app não fechou direito da última vez")
        caiu = "caiu"
    try:
        aberto.touch()
    except OSError:
        pass
    if config.get("navegador_sem_gpu") or os.environ.get("FURARTE_NAVEGADOR_SEM_GPU") == "1":
        log.info("navegador sem placa de vídeo")
        flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
        os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (flags + " --disable-gpu --disable-gpu-compositing").strip()
        os.environ.setdefault("QT_QUICK_BACKEND", "software")   # a página do navegador é desenhada pelo Qt Quick
    return caiu


def fechou_direito() -> None:
    try:
        (caminhos.pasta_dados() / _ABERTO).unlink(missing_ok=True)
    except OSError:
        pass


def _avisar_queda(caiu: str) -> None:
    """Depois de uma queda: explica o que mudou e mostra onde estão os arquivos de registro pra mandar."""
    pasta = caminhos.pasta_dados()
    caixa = QMessageBox(QMessageBox.Warning, t("caiu_titulo"),
                        t("caiu_navegador" if caiu == "navegador" else "caiu_texto") + "\n\n"
                        + t("caiu_logs", pasta=str(pasta)))
    from . import caixas
    b_pasta = None if caixas.quiosque() else caixa.addButton(t("caiu_abrir_pasta"), QMessageBox.ActionRole)
    caixa.addButton(QMessageBox.Ok)
    caixas.executar(caixa)
    if b_pasta is not None and caixa.clickedButton() is b_pasta:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(pasta)))


def sair(rc: int) -> int:
    """Linux: o Qt WebEngine às vezes dá segfault na faxina final do Python, depois que tudo já foi salvo e
    fechado (visto no Fedora e no Arch). Então sai direto, sem a faxina."""
    if sys.platform.startswith("linux"):
        logging.shutdown()
        for f in (sys.stdout, sys.stderr, _crash):
            try:
                f.flush()
            except Exception:  # noqa: BLE001
                pass
        os._exit(rc)
    return rc


def main() -> int:
    _log()
    if "--sem-pin" in sys.argv:   # esqueceu o PIN do quiosque: abre uma vez assim e define outro
        config.set("pin_hash", "")
    caiu = _navegador_seguro()
    definir_idioma(config.get("idioma") or "")
    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)   # exigido pelo QtWebEngine
    app = QApplication(sys.argv)
    app.setApplicationName("FurArteKaraoke")
    if idioma() == "pt":           # botões padrão do Qt (Sim/Não/Cancelar) em português
        tr = QTranslator(app)
        if tr.load("qtbase_pt_BR", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
            app.installTranslator(tr)
    app.setWindowIcon(QIcon(caminhos.recurso("icone.png")))
    app.setStyleSheet(estilo.folha())

    if dependencias.faltando():
        dlg = DialogoDependencias()
        dlg.exec()
        if dlg.erro or dependencias.faltando():
            QMessageBox.critical(None, t("erro"), dlg.erro or t("deps_erro", x=", ".join(dependencias.faltando()), e="?"))
            return 1

    try:
        from .gui import JanelaPrincipal   # importa o player só depois que a libmpv existe
        janela = JanelaPrincipal()
    except Exception:  # noqa: BLE001
        logging.getLogger("furarte").exception("não abriu a janela")
        QMessageBox.critical(None, t("erro"), traceback.format_exc())
        return 1
    if config.get("quiosque"):
        janela.aplicar_quiosque()   # tela cheia
    else:
        janela.show()
    if caiu:
        _avisar_queda(caiu)
    rc = app.exec()
    fechou_direito()
    return sair(rc)


if __name__ == "__main__":
    sys.exit(main())
