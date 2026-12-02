"""Tela 2: o vídeo do karaokê (mpv) e as artes de espera / próximo participante."""
from __future__ import annotations

import ctypes
import time

from PySide6.QtCore import QObject, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtWidgets import QStackedLayout, QWidget

from . import arte, caminhos, config, sons, ytdlp
from .textos import t

caminhos.preparar_libmpv()
import mpv  # noqa: E402

# ids de overlay do mpv (0..63)
OV_MARCA, OV_CANTANDO, OV_PROXIMO, OV_TOM = 1, 2, 3, 4


# tirar a voz sem IA: a voz quase sempre está no centro (igual nos 2 lados), então "esquerda − direita" some com
# ela; os graves (baixo, bumbo) também ficam no centro, então voltam por fora do cancelamento.
# Sai igual nos 2 lados (e não um lado invertido) pra não sumir tudo num som que junta os canais.
_SEM_VOZ = ("aformat=channel_layouts=stereo,asplit[a][b];"
            "[a]pan=stereo|c0=c0-c1|c1=c0-c1,highpass=f=120[s];[b]lowpass=f=120[g];"
            "[s][g]amix=inputs=2:normalize=0")


def cadeia_audio(tom: int, sem_voz: bool) -> str:
    af = f"@rb:rubberband=pitch-scale={_escala_tom(tom):.6f}"
    if sem_voz:   # %n% = texto com n bytes, pra vírgula e colchete do filtro não confundirem o mpv
        af += f",@sv:lavfi=graph=%{len(_SEM_VOZ.encode())}%{_SEM_VOZ}"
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
        self.pilha.addWidget(self.arte)
        self.pilha.addWidget(self.video)
        self.pilha.setCurrentWidget(self.arte)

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
        self._tom_flash_ate = 0.0
        self._ovs: dict[int, tuple[ctypes.Array, float, tuple]] = {}   # id -> (buffer, alfa, chave)
        self._cache_img: dict[tuple, QImage] = {}
        self._timer_ov = QTimer(self)
        self._timer_ov.timeout.connect(self._atualizar_overlays)
        self._timer_ov.start(50)

    # ------------------------------------------------------------ janela/tela
    def posicionar(self) -> None:
        nome = config.get("tela_karaoke")
        telas = QGuiApplication.screens()
        principal = QGuiApplication.primaryScreen()
        alvo = None
        if nome == "__janela__":
            alvo = None
        elif nome:
            alvo = next((s for s in telas if s.name() == nome), None)
        if alvo is None and nome != "__janela__":
            alvo = next((s for s in telas if s is not principal), None)
        if alvo is None:      # sem 2ª tela: janela normal pra testar
            self.setWindowFlags(Qt.Window)
            self.setCursor(Qt.ArrowCursor)
            self.resize(960, 540)
            self.showNormal()
            return
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setCursor(Qt.BlankCursor)
        self.show()
        if self.windowHandle():
            self.windowHandle().setScreen(alvo)
        self.setGeometry(alvo.geometry())
        self.showFullScreen()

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
        if ytdl:
            opts["script_opts"] = f"ytdl_hook-ytdl_path={ytdl}"
        self.mpv = mpv.MPV(**opts)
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

    def mostrar_proximo(self, nome: str, musica: str) -> None:
        self.arte.mostrar_proximo(nome, musica)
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
              sem_voz: str | None = None, ganho_sem_voz: float = 0.0, filtro_voz: bool = False) -> None:
        self.iniciar_mpv()
        assert self.mpv is not None
        self.nome, self.musica = nome, musica
        self.tom_atual = tom
        self.pos, self.dur = 0.0, 0.0
        self.filtro_voz = filtro_voz and not sem_voz
        self.mpv.af = cadeia_audio(tom, self.filtro_voz)
        self.mpv.volume = volume
        self.tem_sem_voz, self.voz_guia = bool(sem_voz) or self.filtro_voz, False
        self._ganhos = (ganho_db, ganho_sem_voz)
        # o instrumental entra como 2ª faixa de áudio do vídeo (o mpv já escolhe a faixa externa)
        self.mpv["audio-files"] = [sem_voz] if sem_voz else []
        self.mpv["aid"] = "auto"
        self.mpv["volume-gain"] = ganho_sem_voz if sem_voz else ganho_db
        self.mpv.pause = False
        self._parando = False
        self.mpv.loadfile(fonte, "replace")
        self.tocando, self.pausado, self.panico = True, False, False
        self.pilha.setCurrentWidget(self.video)
        self.arte.pausar_animacao(True)
        self._limpar_overlays()
        self.estado_mudou.emit()

    def definir_proximo(self, nome: str, musica: str) -> None:
        self.prox_nome, self.prox_musica = nome, musica

    def set_tom(self, tom: int) -> None:
        self.tom_atual = tom
        if self.mpv and self.tocando:
            try:
                self.mpv.af_command("rb", "set-pitch", f"{_escala_tom(tom):.6f}")
            except Exception:  # noqa: BLE001 - versão antiga do filtro: refaz a cadeia
                self.mpv.af = cadeia_audio(tom, self.filtro_voz and not self.voz_guia)
            self._tom_flash_ate = time.monotonic() + 2.2

    def set_voz_guia(self, ligar: bool) -> None:
        """Troca ao vivo entre o instrumental (sem voz) e o áudio original (com a voz guia)."""
        if not (self.mpv and self.tocando and self.tem_sem_voz):
            return
        if self.filtro_voz:   # sem IA: liga/desliga o filtro
            try:
                self.mpv.af = cadeia_audio(self.tom_atual, not ligar)
                self.voz_guia = ligar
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
            self.mpv["volume-gain"] = self._ganhos[0] if ligar else self._ganhos[1]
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
                self.pilha.setCurrentWidget(self.video)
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
            self.estado_mudou.emit()
            self.terminou.emit()

    def _ao_tempo(self, pos: float) -> None:
        self.pos = pos
        self.tempo.emit(pos, self.dur)

    # ------------------------------------------------------------ overlays (faixas por cima do vídeo)
    def _tam_osd(self) -> tuple[int, int]:
        r = self.video.devicePixelRatioF()
        return max(1, int(self.video.width() * r)), max(1, int(self.video.height() * r))

    def _img(self, chave: tuple, fazer) -> QImage:
        img = self._cache_img.get(chave)
        if img is None:
            if len(self._cache_img) > 40:
                self._cache_img.clear()
            img = fazer()
            self._cache_img[chave] = img
        return img

    def _overlay(self, oid: int, img: QImage | None, x: int, y: int, alfa: float) -> None:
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
        for oid in list(self._ovs):
            self._overlay(oid, None, 0, 0, 0)

    @staticmethod
    def _fade(t_agora: float, ini: float, fim: float, dur_fade: float = 0.45) -> float:
        if t_agora < ini or t_agora > fim:
            return 0.0
        return min(1.0, (t_agora - ini) / dur_fade, (fim - t_agora) / dur_fade)

    def _atualizar_overlays(self) -> None:
        if not (self.mpv and self.tocando and self.pilha.currentWidget() is self.video):
            return
        W, H = self._tam_osd()
        pos, dur = self.pos, self.dur
        # pata no canto
        if config.get("marca_dagua"):
            img = self._img(("marca", W, H), lambda: arte.marca_dagua(W, H))
            self._overlay(OV_MARCA, img, W - img.width() - int(W * 0.02), int(H * 0.03), 1.0)
        else:
            self._overlay(OV_MARCA, None, 0, 0, 0)
        # "Cantando agora" no começo
        seg = float(config.get("segundos_cantando") or 6)
        a = self._fade(pos, 0.4, 0.4 + seg)
        img = self._img(("cant", self.nome, self.musica, W, H), lambda: arte.faixa_cantando(self.nome, self.musica, W, H))
        self._overlay(OV_CANTANDO, img, int(W * 0.03), int(H - img.height() - H * 0.05), a)
        # "Próximo" no fim
        seg_p = float(config.get("segundos_proximo") or 20)
        a = 0.0
        if self.prox_nome and dur > seg_p + 10:
            a = self._fade(pos, dur - seg_p, dur - 0.5)
        if a > 0:
            img = self._img(("prox", self.prox_nome, self.prox_musica, W, H),
                            lambda: arte.faixa_proximo(self.prox_nome, self.prox_musica, W, H))
            self._overlay(OV_PROXIMO, img, int(W - img.width() - W * 0.025), int(H - img.height() - H * 0.05), a)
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
                           a.contagem)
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
