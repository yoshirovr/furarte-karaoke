"""Tela 2: o vídeo do karaokê (mpv) e as artes de espera / próximo participante."""
from __future__ import annotations

import ctypes
import logging
import os
import sys
import time

from PySide6.QtCore import QObject, QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtWidgets import QStackedLayout, QWidget

from . import arte, caminhos, config, letra_tela, nomes, sons, ytdlp
from .textos import t

caminhos.preparar_libmpv()
import mpv  # noqa: E402

_log = logging.getLogger("furarte")

def _log_mpv(nivel: str, modulo: str, texto: str) -> None:   # roda na thread do mpv
    _log.log(logging.ERROR if nivel in ("fatal", "error") else logging.WARNING,
             "mpv [%s] %s", modulo, str(texto).rstrip())


# ids de overlay do mpv (0..63)
OV_MARCA, OV_CANTANDO, OV_PROXIMO, OV_TOM, OV_FILA, OV_LETRA = 1, 2, 3, 4, 5, 6
PAINEL_DUR = 0.75     # segundos da animação do painel dos próximos entrar/sair


# tirar a voz sem IA: a voz quase sempre está no centro (igual nos 2 lados), então "esquerda − direita" some com
# ela; os graves (baixo, bumbo) também ficam no centro, então voltam por fora do cancelamento.
# Sai igual nos 2 lados (e não um lado invertido) pra não sumir tudo num som que junta os canais.
_SEM_VOZ = ("aformat=channel_layouts=stereo,asplit[a][b];"
            "[a]pan=stereo|c0=c0-c1|c1=c0-c1,highpass=f=120[s];[b]lowpass=f=120[g];"
            "[s][g]amix=inputs=2:normalize=0")


def cadeia_audio(tom: int, sem_voz: bool, ganho_db: float | None = None) -> str:
    af = f"@rb:rubberband=pitch-scale={_escala_tom(tom):.6f}"
    if sem_voz:   # %n% = texto com n bytes, pra vírgula e colchete do filtro não confundirem o mpv
        af += f",@sv:lavfi=graph=%{len(_SEM_VOZ.encode())}%{_SEM_VOZ}"
    if ganho_db:  # mpv antigo (< 0.38, o do AppImage) não tem volume-gain: o ganho vai como filtro
        g = f"volume={ganho_db:.2f}dB"
        af += f",@vg:lavfi=graph=%{len(g.encode())}%{g}"
    return af


def _escala_tom(tom: int) -> float:
    return 2 ** (tom / 12)


class _Ponte(QObject):
    """Leva os eventos da thread do mpv pra thread da interface."""
    fim = Signal(str)
    tempo = Signal(float)
    duracao = Signal(float)


class VideoWidget(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WA_NativeWindow)
        self.setAttribute(Qt.WA_DontCreateNativeAncestors)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setStyleSheet("background:black;")

    def paintEngine(self):  # o mpv desenha aqui, o Qt não
        return None


class TelaLetra(QWidget):
    """Tela escura das músicas só de áudio: a letra e as mesmas faixas que iriam por cima do vídeo."""

    def __init__(self, tela2: "Tela2") -> None:
        super().__init__()
        self.t2 = tela2
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.ovs: dict[int, tuple[QImage, int, int, float]] = {}   # id -> (imagem, x, y, alfa) em px da tela
        self.margem = 0.0                                          # painel dos próximos à direita (px da tela)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.update)

    def ligar(self, sim: bool) -> None:
        if sim and not self._timer.isActive():
            self._timer.start(33)
        elif not sim:
            self._timer.stop()

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        r = QRectF(self.rect())
        dpr = self.devicePixelRatioF() or 1.0
        p.fillRect(r, letra_tela.FUNDO)
        livre = QRectF(r.left(), r.top(), max(10.0, r.width() - self.margem / dpr), r.height())
        t2 = self.t2
        letra_tela.desenhar_tela(p, livre, t2.letra, t2.tempo_letra(), t2.dur, t2.musica, t2.artista)
        for oid in sorted(self.ovs):
            img, x, y, a = self.ovs[oid]
            p.setOpacity(a)
            p.drawImage(QRectF(x / dpr, y / dpr, img.width() / dpr, img.height() / dpr), img)
        p.end()


class Tela2(QWidget):
    terminou = Signal()               # o vídeo chegou ao fim sozinho
    tempo = Signal(float, float)      # posição, duração
    estado_mudou = Signal()

    def __init__(self) -> None:
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint)
        self.setWindowTitle("FurArte Karaokê — " + t("previa"))
        self.setStyleSheet("background:black;")
        self.setCursor(Qt.BlankCursor)
        self.pilha = QStackedLayout(self)
        self.pilha.setContentsMargins(0, 0, 0, 0)
        self.video = VideoWidget()
        self.arte = arte.ArteTela()
        self.tela_letra = TelaLetra(self)
        self.pilha.addWidget(self.arte)
        self.pilha.addWidget(self.video)
        self.pilha.addWidget(self.tela_letra)
        self.pilha.setCurrentWidget(self.arte)
        # letra das músicas importadas: "tela" = só áudio (tela escura), "faixa" = por cima do vídeo, "" = nada
        self.modo_letra = ""
        self.letra: letra_tela.Letra | None = None
        self.atraso_letra = 0.0
        self.artista = ""
        self._pos_em = time.monotonic()

        self.mpv: mpv.MPV | None = None
        self.mpv_tada: mpv.MPV | None = None
        self._ponte = _Ponte()
        self._ponte.fim.connect(self._ao_fim)
        self._ponte.tempo.connect(self._ao_tempo)
        self._ponte.duracao.connect(lambda d: setattr(self, "dur", d or 0.0))
        self._parando = False
        self.pos, self.dur = 0.0, 0.0
        self.tocando = False           # tem vídeo carregado (mesmo pausado)
        self.pausado = False
        self.panico = False
        self.nome = self.musica = ""
        self.prox_nome = self.prox_musica = ""
        self.tom_atual = 0
        self.tem_sem_voz = False       # a música atual está sem voz (versão da IA carregada junto, ou o filtro)
        self.filtro_voz = False        # sem voz pelo filtro (sem IA)
        self.voz_guia = False          # tocando o áudio original (com a voz) por cima do instrumental
        self._ganhos = (0.0, 0.0)      # (original, sem voz)
        self._ganho_ok = True          # o mpv tem a opção volume-gain (0.38+)
        self._ganho_af: float | None = None   # sem volume-gain: o ganho que está no filtro de áudio
        self.atraso = 0.0              # sincronia: segundos que a música vai depois da imagem (letra)
        self._tom_flash_ate = 0.0
        self._ovs: dict[int, tuple[ctypes.Array, float, tuple]] = {}   # id -> (buffer, alfa, chave)
        self._cache_img: dict[tuple, QImage] = {}
        self._timer_ov = QTimer(self)
        self._timer_ov.timeout.connect(self._atualizar_overlays)
        self._timer_ov.start(50)
        self.ao_tecla = None           # atalhos do operador também com a tela do karaokê em foco
        # painel dos próximos (coluna da direita; o vídeo encolhe pra caber)
        self.fila_tela: list[tuple[str, str, float]] = []
        self.fila_total = 0
        self.painel_fixo = bool(config.get("painel_fixo"))
        self._painel_p = 0.0           # 0 = escondido, 1 = todo pra dentro
        self._painel_t = time.monotonic()
        self._margem = 0.0             # margem direita do vídeo que o mpv está usando agora
        self._margem_ok = True         # mpv antigo sem video-margin-ratio: o painel fica por cima do vídeo

    def keyPressEvent(self, ev) -> None:
        if self.ao_tecla is None or not self.ao_tecla(ev):
            super().keyPressEvent(ev)

    # ------------------------------------------------------------ janela/tela
    def posicionar(self, tela_interface=None) -> None:
        """Põe a tela do karaokê na TV/projetor, em tela cheia.

        Sem escolha nas configurações, vai pra uma tela que não seja a da interface (no Linux a "principal"
        do sistema nem sempre é a do operador). Depois confere se a janela foi mesmo pra lá e tenta de novo:
        no Linux (X11/XWayland) o gerenciador de janelas às vezes abre na tela do mouse/da janela ativa.
        """
        nome = config.get("tela_karaoke")
        telas = QGuiApplication.screens()
        interface = tela_interface or QGuiApplication.primaryScreen()
        alvo = None
        if nome == "__janela__":
            alvo = None
        elif nome:
            alvo = next((s for s in telas if s.name() == nome), None)
        if alvo is None and nome != "__janela__":
            alvo = next((s for s in telas if s is not interface), None)
        _log.info("telas: %s · interface: %s · escolhida nas config.: %s · vai pra: %s",
                  ", ".join(f"{s.name()} {s.geometry().x()},{s.geometry().y()} {s.geometry().width()}x"
                            f"{s.geometry().height()}" for s in telas),
                  interface.name() if interface else "-", nome or "(automática)", alvo.name() if alvo else "janela")
        self._alvo = alvo
        if alvo is None:      # sem 2ª tela: janela normal pra testar
            self.setWindowFlags(Qt.Window)
            self.setCursor(Qt.ArrowCursor)
            self.resize(960, 540)
            self.showNormal()
            return
        if self.isVisible() and self.windowHandle() and self.windowHandle().screen() is alvo and self.isFullScreen():
            return
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)   # (esconde a janela)
        self.setCursor(Qt.BlankCursor)
        # posição antes de existir a janela nativa: ela já nasce na tela certa (no X11 vai como "posição pedida")
        self.setGeometry(alvo.geometry())
        self.winId()
        if self.windowHandle():
            self.windowHandle().setScreen(alvo)
        self.showFullScreen()
        QTimer.singleShot(400, lambda: self._conferir_tela(1))

    def _conferir_tela(self, tentativa: int) -> None:
        alvo = getattr(self, "_alvo", None)
        if alvo is None or not self.isVisible():
            return
        g, ga = self.frameGeometry(), alvo.geometry()
        ok = ga.contains(g.center())
        if ok:
            if tentativa > 1:
                _log.info("tela do karaokê foi pra %s na tentativa %d", alvo.name(), tentativa)
            if not self.isFullScreen():
                self.showFullScreen()
            return
        _log.warning("tela do karaokê abriu fora da TV (%d,%d %dx%d; queria %s %d,%d) — tentativa %d",
                     g.x(), g.y(), g.width(), g.height(), alvo.name(), ga.x(), ga.y(), tentativa)
        if tentativa >= 5:
            return
        # sai da tela cheia, anda até a outra tela como janela normal e volta pra tela cheia lá
        self.showNormal()
        if self.windowHandle():
            self.windowHandle().setScreen(alvo)
        self.setGeometry(ga.adjusted(40, 40, -40, -40))
        self.move(ga.topLeft() + QPoint(40, 40))
        QTimer.singleShot(150 * tentativa, lambda: (self.setGeometry(ga), self.showFullScreen()))
        QTimer.singleShot(150 * tentativa + 450, lambda: self._conferir_tela(tentativa + 1))

    def iniciar_mpv(self) -> None:
        if self.mpv:
            return
        self.video.winId()  # garante a janela nativa
        ytdl = caminhos.achar_ytdlp()
        opts = {
            "wid": str(int(self.video.winId())),
            "idle": "yes", "keep_open": "no", "osc": False, "osd_level": 0,
            "input_default_bindings": False, "input_vo_keyboard": False, "input_cursor": False,
            "cursor_autohide": "always", "hwdec": "auto-safe", "ytdl": True,
            "ytdl_format": ytdlp.formato(), "audio_device": config.get("audio_device") or "auto",
            "af": "@rb:rubberband=pitch-scale=1.0",
            "volume_max": 150, "terminal": False,
        }
        if os.environ.get("FURARTE_AO"):   # testes sem placa de som (CI): "null" (sem isso o só-áudio acaba na hora)
            opts["ao"] = os.environ["FURARTE_AO"]
        if ytdl:
            opts["script_opts"] = f"ytdl_hook-ytdl_path={ytdl}"
        x11 = sys.platform.startswith("linux") and QGuiApplication.platformName() == "xcb"
        if x11:
            # o app roda pelo X11 (xcb); num desktop Wayland o mpv preferiria desenhar pelo Wayland, que não
            # entra na janela do app: ele abria uma janela própria na tela da interface. Força o X11 também.
            opts["gpu_context"] = "x11egl,x11,x11vk"
        # avisos e erros do mpv vão pro furarte.log (sem isso, "não toca" não deixava pista nenhuma)
        opts["log_handler"] = _log_mpv
        opts["loglevel"] = "warn"
        try:
            self.mpv = mpv.MPV(**opts)
        except Exception as e:  # noqa: BLE001 - mpv antigo que não aceita lista de contextos
            _log.warning("mpv não abriu com %s: %r", opts.get("gpu_context"), e)
            if not x11:
                raise
            opts["gpu_context"] = "x11egl"
            self.mpv = mpv.MPV(**opts)
        _log.info("%s · plataforma Qt: %s · contexto: %s", getattr(self.mpv, "mpv_version", "?"),
                  QGuiApplication.platformName(), opts.get("gpu_context", "auto"))
        self.mpv.observe_property("time-pos", lambda _n, v: self._ponte.tempo.emit(float(v or 0.0)))
        self.mpv.observe_property("duration", lambda _n, v: self._ponte.duracao.emit(float(v or 0.0)))

        @self.mpv.event_callback("end-file")
        def _fim(ev):  # roda na thread do mpv
            try:   # o python-mpv entrega o motivo como número (0=eof … 4=error)
                motivo = ev.data.reason
                motivo = motivo.name if hasattr(motivo, "name") else \
                    {0: "eof", 1: "restarted", 2: "aborted", 3: "quit", 4: "error", 5: "redirect"}.get(int(motivo),
                                                                                                     str(motivo))
            except (AttributeError, TypeError, ValueError):
                motivo = "eof"
            self._ponte.fim.emit(str(motivo).lower())

    def lista_saidas_audio(self) -> list[tuple[str, str]]:
        if not self.mpv:
            return [("auto", "auto")]
        try:
            return [(d["name"], d.get("description") or d["name"]) for d in self.mpv.audio_device_list]
        except (TypeError, KeyError):
            return [("auto", "auto")]

    def definir_saida_audio(self, nome: str) -> None:
        config.set("audio_device", nome)
        for m in (self.mpv, self.mpv_tada):
            if m:
                m.audio_device = nome

    # ------------------------------------------------------------ artes
    def mostrar_espera(self) -> None:
        self.arte.mostrar_espera()
        self.pilha.setCurrentWidget(self.arte)
        self.arte.pausar_animacao(False)

    def mostrar_proximo(self, nome: str, musica: str, artista: str = "") -> None:
        self.arte.mostrar_proximo(nome, musica, artista)
        self.pilha.setCurrentWidget(self.arte)
        self.arte.pausar_animacao(False)
        if config.get("som_tada"):
            self.tocar_tada()

    def tocar_tada(self) -> None:
        try:
            if not self.mpv_tada:
                self.mpv_tada = mpv.MPV(vid="no", audio_device=config.get("audio_device") or "auto",
                                        terminal=False, idle="yes")
            self.mpv_tada.volume = int(config.get("volume_tada") or 80)
            self.mpv_tada.play(str(sons.arquivo_tada()))
        except Exception:  # noqa: BLE001 - som é enfeite, não pode derrubar o app
            pass

    # ------------------------------------------------------------ vídeo
    def tocar(self, fonte: str, tom: int, volume: int, ganho_db: float, nome: str, musica: str,
              sem_voz: str | None = None, ganho_sem_voz: float = 0.0, filtro_voz: bool = False,
              atraso: float = 0.0, letra: str = "", modo_letra: str = "", atraso_letra: float = 0.0,
              artista: str = "") -> None:
        self.iniciar_mpv()
        assert self.mpv is not None
        self._limpar_overlays()
        self.nome, self.musica = nome, musica
        self.modo_letra = modo_letra
        self.letra = letra_tela.Letra(letra) if (letra and modo_letra) else None
        self.atraso_letra = round(float(atraso_letra), 3)
        self.artista = artista
        try:   # só áudio: nem abre imagem (a capa do mp3 viraria "vídeo" escondido atrás da letra)
            self.mpv["vid"] = "no" if modo_letra == "tela" else "auto"
        except Exception:  # noqa: BLE001
            pass
        self.tom_atual = tom
        self.pos, self.dur = 0.0, 0.0
        self.filtro_voz = filtro_voz and not sem_voz
        self.mpv.volume = volume
        self.tem_sem_voz, self.voz_guia = bool(sem_voz) or self.filtro_voz, False
        self._ganhos = (ganho_db, ganho_sem_voz)
        self._ganho_af = None
        self.mpv.af = self._cadeia()
        # o instrumental entra como 2ª faixa de áudio do vídeo (o mpv já escolhe a faixa externa)
        self.mpv["audio-files"] = [sem_voz] if sem_voz else []
        self.mpv["aid"] = "auto"
        self._set_ganho(ganho_sem_voz if sem_voz else ganho_db)
        self.set_atraso(atraso)
        self.mpv.pause = False
        self._parando = False
        if not self.painel_fixo:       # o painel automático entra de novo no começo desta música
            self._painel_p = 0.0
            self._aplicar_margem(0.0)
        self.mpv.loadfile(fonte, "replace")
        self.tocando, self.pausado, self.panico = True, False, False
        self.pilha.setCurrentWidget(self._tela_musica())
        self.tela_letra.ligar(modo_letra == "tela")
        self.arte.pausar_animacao(True)
        self._limpar_overlays()
        self.estado_mudou.emit()

    def _tela_musica(self) -> QWidget:
        return self.tela_letra if self.modo_letra == "tela" else self.video

    def tempo_letra(self) -> float:
        """Posição da música pra letra (anda lisa entre as atualizações do mpv) + a sincronia da letra."""
        pos = self.pos
        if self.tocando and not self.pausado:
            pos += min(0.5, time.monotonic() - self._pos_em)
        return pos + self.atraso_letra

    def set_atraso_letra(self, seg: float) -> None:
        """Só nas músicas com a letra do app: positivo = a letra vem antes (ela estava atrasada)."""
        self.atraso_letra = round(float(seg), 3)

    def _cadeia(self) -> str:
        return cadeia_audio(self.tom_atual, self.filtro_voz and not self.voz_guia, self._ganho_af)

    def _set_ganho(self, db: float) -> None:
        if self._ganho_ok:
            try:
                self.mpv["volume-gain"] = db
                return
            except Exception as e:  # noqa: BLE001 - mpv < 0.38
                self._ganho_ok = False
                _log.warning("mpv sem volume-gain (%s): o ganho vai como filtro de áudio", e)
        self._ganho_af = db or None
        self.mpv.af = self._cadeia()

    def set_atraso(self, seg: float) -> None:
        """Sincronia da música com a letra: positivo = a música vai depois (a letra estava atrasada)."""
        self.atraso = round(float(seg), 3)
        if self.mpv:
            try:
                self.mpv["audio-delay"] = self.atraso
            except Exception as e:  # noqa: BLE001
                _log.warning("mpv não aceitou audio-delay %s: %s", self.atraso, e)

    def definir_fila(self, lista: list[tuple[str, str, float]], total: int) -> None:
        """Os próximos a cantar (na ordem) pro painel do lado do vídeo: (nome, música, segundos depois do fim
        da música de agora até a vez da pessoa)."""
        self.fila_tela, self.fila_total = list(lista), total

    def set_painel_fixo(self, ligar: bool) -> None:
        self.painel_fixo = bool(ligar)
        config.set("painel_fixo", self.painel_fixo)
        self._acordar_ov()

    def _painel_quer(self) -> bool:
        if not self.tocando or self.panico:
            return False
        if self.painel_fixo:
            return True
        seg = float(config.get("painel_inicio") or 0)
        return bool(seg and self.fila_tela and 0.6 <= self.pos <= 0.6 + seg)

    def _acordar_ov(self) -> None:
        if self._timer_ov.interval() != 16:
            self._timer_ov.setInterval(16)

    def _aplicar_margem(self, m: float) -> None:
        if not (self.mpv and self._margem_ok) or abs(m - self._margem) < 0.0005:
            return
        try:
            self.mpv["video-margin-ratio-right"] = round(m, 4)
            self._margem = m
        except Exception as e:  # noqa: BLE001
            self._margem_ok = False
            _log.warning("mpv sem video-margin-ratio (o painel fica por cima do vídeo): %s", e)

    def definir_proximo(self, nome: str, musica: str) -> None:
        self.prox_nome, self.prox_musica = nome, musica

    def set_tom(self, tom: int) -> None:
        self.tom_atual = tom
        if self.mpv and self.tocando:
            try:
                self.mpv.af_command("rb", "set-pitch", f"{_escala_tom(tom):.6f}")
            except Exception:  # noqa: BLE001 - versão antiga do filtro: refaz a cadeia
                self.mpv.af = self._cadeia()
            self._tom_flash_ate = time.monotonic() + 2.2

    def set_voz_guia(self, ligar: bool) -> None:
        """Troca ao vivo entre o instrumental (sem voz) e o áudio original (com a voz guia)."""
        if not (self.mpv and self.tocando and self.tem_sem_voz):
            return
        if self.filtro_voz:   # sem IA: liga/desliga o filtro
            try:
                self.voz_guia = ligar
                self.mpv.af = self._cadeia()
                self.estado_mudou.emit()
            except Exception:  # noqa: BLE001
                pass
            return
        try:
            faixas = [f for f in self.mpv.track_list if f.get("type") == "audio"]
            alvo = next((f["id"] for f in faixas if bool(f.get("external")) != ligar), None)
            if alvo is None:
                return
            self.mpv["aid"] = alvo
            self._set_ganho(self._ganhos[0] if ligar else self._ganhos[1])
            self.voz_guia = ligar
            self.estado_mudou.emit()
        except Exception:  # noqa: BLE001
            pass

    def set_volume(self, vol: int) -> None:
        if self.mpv:
            self.mpv.volume = vol

    def pausar(self, pausar: bool) -> None:
        if self.mpv and self.tocando:
            self.mpv.pause = pausar
            self.pausado = pausar
            self.estado_mudou.emit()

    def recomecar(self) -> None:
        if self.mpv and self.tocando:
            self.mpv.seek(0, "absolute")
            self.pausar(False)

    def buscar(self, segundos: float) -> None:
        if self.mpv and self.tocando:
            self.mpv.seek(segundos, "absolute+exact")

    def parar(self) -> None:
        if self.mpv and self.tocando:
            self._parando = True
            self.mpv.command("stop")
        self.tocando = self.pausado = self.panico = False
        self.tem_sem_voz = self.voz_guia = self.filtro_voz = False
        self._limpar_overlays()
        self.tela_letra.ligar(False)
        self.estado_mudou.emit()

    def set_panico(self, ligar: bool) -> None:
        """Corta pra arte de espera na hora (o vídeo fica pausado por trás)."""
        if ligar:
            if self.mpv and self.tocando:
                self.mpv.pause = True
                self.pausado = True
            self.panico = True
            self.mostrar_espera()
        else:
            self.panico = False
            if self.tocando:
                self.pilha.setCurrentWidget(self._tela_musica())
                self.tela_letra.ligar(self.modo_letra == "tela")
                self.arte.pausar_animacao(True)
                self.pausar(False)
        self.estado_mudou.emit()

    def _ao_fim(self, motivo: str) -> None:
        if self._parando:
            self._parando = False
            return
        if motivo in ("eof", "error") and self.tocando:
            self.tocando = self.pausado = False
            self.tem_sem_voz = self.voz_guia = self.filtro_voz = False
            self._limpar_overlays()
            self.tela_letra.ligar(False)
            self.estado_mudou.emit()
            self.terminou.emit()

    def _ao_tempo(self, pos: float) -> None:
        self.pos = pos
        self._pos_em = time.monotonic()
        self.tempo.emit(pos, self.dur)

    # ------------------------------------------------------------ overlays (faixas por cima do vídeo)
    def _tam_osd(self) -> tuple[int, int]:
        w = self._tela_musica()
        r = w.devicePixelRatioF()
        return max(1, int(w.width() * r)), max(1, int(w.height() * r))

    def _img(self, chave: tuple, fazer) -> QImage:
        img = self._cache_img.get(chave)
        if img is None:
            if len(self._cache_img) > 40:
                self._cache_img.clear()
            img = fazer()
            self._cache_img[chave] = img
        return img

    def _overlay(self, oid: int, img: QImage | None, x: int, y: int, alfa: float) -> None:
        if self.modo_letra == "tela":       # tela da letra (Qt): ela mesma desenha as faixas
            if img is None or alfa <= 0.01:
                self.tela_letra.ovs.pop(oid, None)
            else:
                self.tela_letra.ovs[oid] = (img, int(x), int(y), max(0.0, min(1.0, alfa)))
            return
        if not self.mpv:
            return
        alfa = round(max(0.0, min(1.0, alfa)), 2)
        if img is None or alfa <= 0.01:
            if oid in self._ovs:
                try:
                    self.mpv.command("overlay-remove", oid)
                except Exception:  # noqa: BLE001
                    pass
                del self._ovs[oid]
            return
        chave = (img.cacheKey(), x, y)
        atual = self._ovs.get(oid)
        if atual and atual[1] == alfa and atual[2] == chave:
            return
        src = arte.com_alfa(img, alfa).convertToFormat(QImage.Format_ARGB32_Premultiplied)
        w, h, stride = src.width(), src.height(), src.bytesPerLine()
        buf = ctypes.create_string_buffer(bytes(src.constBits()), stride * h)
        try:
            self.mpv.command("overlay-add", oid, int(x), int(y), "&" + str(ctypes.addressof(buf)),
                             0, "bgra", w, h, stride)
            self._ovs[oid] = (buf, alfa, chave)   # o buffer precisa continuar vivo
        except Exception:  # noqa: BLE001
            pass

    def _limpar_overlays(self) -> None:
        self.tela_letra.ovs.clear()
        if self.mpv:
            for oid in list(self._ovs):
                try:
                    self.mpv.command("overlay-remove", oid)
                except Exception:  # noqa: BLE001
                    pass
        self._ovs.clear()

    @staticmethod
    def _fade(t_agora: float, ini: float, fim: float, dur_fade: float = 0.45) -> float:
        if t_agora < ini or t_agora > fim:
            return 0.0
        return min(1.0, (t_agora - ini) / dur_fade, (fim - t_agora) / dur_fade)

    def _atualizar_overlays(self) -> None:
        agora = time.monotonic()
        dt, self._painel_t = min(0.2, agora - self._painel_t), agora
        if not (self.mpv and self.tocando and self.pilha.currentWidget() is self._tela_musica()):
            if self._timer_ov.interval() != 50:
                self._timer_ov.setInterval(50)
            return
        W, H = self._tam_osd()
        pos, dur = self.pos, self.dur
        # painel dos próximos: anda até onde deve estar; o vídeo encolhe junto
        alvo = 1.0 if self._painel_quer() else 0.0
        if self._painel_p != alvo:
            passo = dt / PAINEL_DUR
            self._painel_p = min(alvo, self._painel_p + passo) if alvo > self._painel_p                 else max(alvo, self._painel_p - passo)
        x = self._painel_p
        e = x * x * (3 - 2 * x)                       # suave no começo e no fim
        pw = arte.largura_painel(W, H)
        tela = self.modo_letra == "tela"
        self._aplicar_margem(0.0 if tela else pw / W * e)
        self.tela_letra.margem = pw * e if tela else 0.0
        if e > 0.001:
            n = max(1, int(config.get("painel_qtd") or 4))
            # horário de cada um pelo relógio (fim da música de agora + quanto falta pra vez da pessoa)
            agora = time.time()
            fim = agora + max(0.0, dur - pos)
            lista = tuple((nome, mus, time.strftime("%H:%M", time.localtime(fim + seg)))
                          for nome, mus, *resto in self.fila_tela[:n] for seg in [resto[0] if resto else 0])
            relogio = time.strftime("%H:%M", time.localtime(agora))
            img = self._img(("fila", lista, self.fila_total, relogio, W, H),
                            lambda: arte.painel_fila(list(lista), self.fila_total, W, H, relogio))
            self._overlay(OV_FILA, img, int(round(W - pw * e)), 0, min(1.0, e * 1.6))
        else:
            self._overlay(OV_FILA, None, 0, 0, 0)
        animando = self._painel_p != alvo
        quer = 16 if animando else 50
        if self._timer_ov.interval() != quer:
            self._timer_ov.setInterval(quer)
        Wv = int(W - pw * e) if (self._margem_ok or tela) else W   # largura que o vídeo ocupa agora
        # letra por cima do vídeo (músicas importadas): faixa embaixo; as outras faixas sobem pra não cobrir
        hb = 0
        if self.modo_letra == "faixa" and self.letra and not self.letra.vazia():
            i, atual, prox = self.letra.atual_e_proxima(self.tempo_letra(), dur)
            img = self._img(("letra", i, atual, prox, Wv, H), lambda: letra_tela.faixa(atual, prox, Wv, H))
            self._overlay(OV_LETRA, img, 0, H - img.height(), 1.0)
            hb = img.height()
        else:
            self._overlay(OV_LETRA, None, 0, 0, 0)
        # pata no canto
        if config.get("marca_dagua"):
            img = self._img(("marca", W, H), lambda: arte.marca_dagua(W, H))
            self._overlay(OV_MARCA, img, Wv - img.width() - int(W * 0.02), int(H * 0.03), 1.0)
        else:
            self._overlay(OV_MARCA, None, 0, 0, 0)
        # "Cantando agora" no começo
        seg = float(config.get("segundos_cantando") or 6)
        a = self._fade(pos, 0.4, 0.4 + seg)
        rotulo = nomes.juntar(self.musica, self.artista)
        img = self._img(("cant", self.nome, rotulo, W, H), lambda: arte.faixa_cantando(self.nome, rotulo, W, H))
        self._overlay(OV_CANTANDO, img, int(W * 0.03), int(H - img.height() - H * 0.05 - hb), a)
        # "Próximo" no fim
        seg_p = float(config.get("segundos_proximo") or 20)
        a = 0.0
        if self.prox_nome and dur > seg_p + 10 and e < 0.5:   # com o painel aberto ele já mostra o próximo
            a = self._fade(pos, dur - seg_p, dur - 0.5)
        if a > 0:
            img = self._img(("prox", self.prox_nome, self.prox_musica, W, H),
                            lambda: arte.faixa_proximo(self.prox_nome, self.prox_musica, W, H))
            self._overlay(OV_PROXIMO, img, int(Wv - img.width() - W * 0.025), int(H - img.height() - H * 0.05 - hb), a)
        else:
            self._overlay(OV_PROXIMO, None, 0, 0, 0)
        # tom quando muda
        resta = self._tom_flash_ate - time.monotonic()
        if resta > 0:
            img = self._img(("tom", self.tom_atual, W, H), lambda: arte.faixa_tom(self.tom_atual, W, H))
            self._overlay(OV_TOM, img, int(W * 0.03), int(H * 0.04), min(1.0, resta / 0.4))
        else:
            self._overlay(OV_TOM, None, 0, 0, 0)

    # ------------------------------------------------------------ prévia pro operador
    def previa(self, largura: int) -> QImage | None:
        if self.pilha.currentWidget() is self.tela_letra and self.tocando:
            return self.tela_letra.grab().toImage().scaledToWidth(largura, Qt.SmoothTransformation)
        if self.pilha.currentWidget() is self.video and self.mpv and self.tocando:
            try:
                r = self.mpv.command("screenshot-raw", "window")
                w, h, stride = r["w"], r["h"], r["stride"]
                img = QImage(bytes(r["data"]), w, h, stride, QImage.Format_RGB32).copy()
                return img.scaledToWidth(largura, Qt.SmoothTransformation)
            except Exception:  # noqa: BLE001
                return None
        a = self.arte
        prop = a.height() / a.width() if a.width() > 2 else 9 / 16
        img = QImage(largura, int(largura * prop), QImage.Format_RGB32)
        p = QPainter(img)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        agora = time.monotonic()
        arte.desenhar_cena(p, QRectF(img.rect()), a.modo, a.nome, a.musica, agora - a._t0, agora - a._entrou, a.ceu,
                           a.contagem, a.artista)
        p.end()
        return img

    def encerrar(self) -> None:
        for m in (self.mpv, self.mpv_tada):
            if m:
                try:
                    m.terminate()
                except Exception:  # noqa: BLE001
                    pass
        self.mpv = self.mpv_tada = None

    def closeEvent(self, ev) -> None:  # só fecha junto com o app
        if getattr(self, "_pode_fechar", False):
            ev.accept()
        else:
            ev.ignore()
