"""Abre o FurArte Karaokê (python rodar.py  ou  python -m furarte_karaoke)."""
from __future__ import annotations

import logging
import os
import sys
import threading
import traceback

if sys.platform.startswith("linux"):
    # o mpv desenha dentro da janela pelo id nativo, que só existe no X11 (Wayland roda via XWayland)
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")

from PySide6.QtCore import QLibraryInfo, Qt, QTranslator, Signal
from PySide6.QtGui import QIcon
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
    logging.getLogger("furarte").info("v%s · %s · python %s · %s", VERSAO, sys.platform, sys.version.split()[0],
                                      "exe" if getattr(sys, "frozen", False) else "fonte")


def main() -> int:
    _log()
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
    janela.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
