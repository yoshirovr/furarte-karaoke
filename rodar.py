"""Ponto de entrada (também usado pelo PyInstaller): python rodar.py

python rodar.py --teste-ia <video> <saida.m4a>   confere a remoção de voz sem abrir a janela (código 0 = deu certo)
python rodar.py --teste-web <foto.png>           abre o YouTube no navegador embutido e um menu suspenso (código 0 = ok)
python rodar.py --teste-tocar <video> <foto.png>  abre o app e toca o vídeo na tela 2 (código 0 = tocou)
python rodar.py --teste-gpu                      a IA tem como usar a placa de vídeo? (código 0 = sim)
"""
import sys


def _teste_ia(video: str, saida: str) -> int:
    from pathlib import Path

    from furarte_karaoke import separacao
    if not separacao.disponivel():
        return 2
    separacao.separar_arquivo(Path(video), Path(saida))
    return 0 if Path(saida).is_file() else 1


def _teste_web(foto: str) -> int:
    from furarte_karaoke import app as _app   # aplica as variáveis de ambiente do Linux antes do Qt
    from PySide6.QtCore import Qt, QTimer, QUrl
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWidgets import QApplication, QComboBox, QVBoxLayout, QWidget

    _app._log()
    _app._navegador_seguro()        # no Linux o navegador abre sem placa de vídeo (igual ao app)
    import os
    print("teste-web: flags", os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", ""), "| quick",
          os.environ.get("QT_QUICK_BACKEND", "-"), flush=True)
    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    qa = QApplication(sys.argv)
    w = QWidget()
    lay = QVBoxLayout(w)
    cb = QComboBox()
    cb.addItems(["Luna", "Bjorn", "Peki"])
    lay.addWidget(cb)
    perfil = QWebEngineProfile("teste", w)
    view = QWebEngineView()
    view.setPage(QWebEnginePage(perfil, view))
    lay.addWidget(view, 1)
    w.resize(1200, 800)
    w.show()
    res = {"cod": 3}

    def fim(cod: int) -> None:
        import shiboken6
        res["cod"] = cod
        w.grab().save(foto)
        try:
            from furarte_karaoke import caminhos
            caminhos.preparar_libmpv()
            import mpv
            mpv.MPV(vo="null", ao="null").terminate()
            print("teste-web: libmpv ok", flush=True)
        except Exception as e:  # noqa: BLE001
            print("teste-web: libmpv FALHOU", repr(e), flush=True)
            res["cod"] = 4
        print("teste-web: código", res["cod"], flush=True)
        shiboken6.delete(view)           # a página antes do perfil (igual ao app)
        qa.quit()

    def carregou(ok: bool) -> None:
        print("teste-web: carregou", ok, view.url().toString(), flush=True)
        cb.showPopup()
        QTimer.singleShot(4000, lambda: fim(0 if ok else 1))

    view.loadFinished.connect(carregou)
    QTimer.singleShot(1500, lambda: view.setUrl(QUrl("https://www.youtube.com/")))
    QTimer.singleShot(90000, lambda: fim(3))
    qa.exec()
    _app.fechou_direito()
    return _app.sair(res["cod"])


def _teste_tocar(video: str, foto: str) -> int:
    """Abre a janela de verdade (em modo janela) e toca um vídeo: confere que o mpv anda e desenha."""
    import logging
    import os

    from furarte_karaoke import app as _app   # (variáveis de ambiente do Linux)
    from furarte_karaoke import config
    logging.basicConfig(level=logging.INFO, format="log: %(message)s")
    if sys.platform.startswith("linux"):
        os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--disable-gpu --disable-gpu-compositing" +             (" --no-sandbox" if os.geteuid() == 0 else "")
        os.environ.setdefault("QT_QUICK_BACKEND", "software")
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtWidgets import QApplication
    config.set("tela_karaoke", "__janela__")
    config.set("verificar_updates", False)
    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    qa = QApplication(sys.argv)
    from furarte_karaoke.gui import JanelaPrincipal
    j = JanelaPrincipal()
    j.resize(1200, 760)
    j.show()
    res = {"cod": 3}

    def tocar() -> None:
        print("teste-tocar: tocando", video, flush=True)
        j.tela2.tocar(os.path.abspath(video), 0, 80, 0.0, "Teste", "Música de teste")

    def conferir() -> None:
        t2 = j.tela2
        print(f"teste-tocar: pos={t2.pos:.1f} dur={t2.dur:.1f} tocando={t2.tocando}", flush=True)
        img = t2.previa(640)
        if img is not None:
            img.save(foto)
        res["cod"] = 0 if (t2.tocando and t2.pos > 1.5) else 1
        j._fechar_de_vez()
        qa.quit()

    QTimer.singleShot(3000, tocar)
    QTimer.singleShot(11000, conferir)
    QTimer.singleShot(60000, lambda: (j._fechar_de_vez(), qa.quit()))
    qa.exec()
    print("teste-tocar: código", res["cod"], flush=True)
    _app.fechou_direito()
    return _app.sair(res["cod"])


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--teste-tocar":
        sys.exit(_teste_tocar(sys.argv[2], sys.argv[3]))
    if sys.argv[1:] == ["--teste-gpu"]:
        from furarte_karaoke import separacao
        sys.exit(0 if separacao.gpu_disponivel() else 1)
    if len(sys.argv) == 3 and sys.argv[1] == "--teste-web":
        sys.exit(_teste_web(sys.argv[2]))
    if len(sys.argv) == 4 and sys.argv[1] == "--teste-ia":
        sys.exit(_teste_ia(sys.argv[2], sys.argv[3]))
    from furarte_karaoke.app import main
    sys.exit(main())
