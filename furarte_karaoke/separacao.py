"""Tira a voz das músicas com IA: MDX-Net (UVR-MDX-NET-Inst_HQ_3, do Ultimate Vocal Remover) no ONNX Runtime.

O áudio é decodificado pelo ffmpeg, separado em pedaços de ~6 s (com sobreposição) e o instrumental
volta pro ffmpeg pra virar um .m4a, que o mpv toca junto do vídeo como segunda faixa de áudio.
"""
from __future__ import annotations

import hashlib
import logging
import os
import subprocess
import threading
import urllib.request
from pathlib import Path
from typing import Callable

from . import caminhos

log = logging.getLogger("furarte")

MODELO_NOME = "UVR-MDX-NET-Inst_HQ_3.onnx"
MODELO_URL = f"https://github.com/TRvlvr/model_repo/releases/download/all_public_uvr_models/{MODELO_NOME}"
MODELO_SHA = "317554b07fe1ea5279a77f2b1520a41ea4b93432560c4ffd08792c30fddf9adc"
MODELO_MB = 64

TAXA = 44100
N_FFT, HOP, DIM_F, DIM_T = 6144, 1024, 3072, 256
CHUNK = HOP * (DIM_T - 1)          # 261120 amostras (~5,9 s)
TRIM = N_FFT // 2
GEN = CHUNK - 2 * TRIM
SOBREPOSICAO = 0.25

_lock_modelo = threading.Lock()
_lock_sessao = threading.Lock()
_sessao = None
_sessao_gpu = False
_SEM_JANELA = 0x08000000 if caminhos.WINDOWS else 0


class Cancelado(Exception):
    pass


# ------------------------------------------------------------ disponibilidade
_disp: bool | None = None


def disponivel() -> bool:
    """numpy e onnxruntime estão no app?"""
    global _disp
    if _disp is None:
        try:
            import numpy  # noqa: F401
            import onnxruntime  # noqa: F401
            _disp = True
        except Exception:          # noqa: BLE001  (DLL faltando também cai aqui)
            log.exception("remoção de voz indisponível")
            _disp = False
    return _disp


def caminho_modelo() -> Path:
    p = caminhos.pasta_bin() / "modelos"
    p.mkdir(parents=True, exist_ok=True)
    return p / MODELO_NOME


def modelo_pronto() -> bool:
    p = caminho_modelo()
    return p.is_file() and p.stat().st_size > 60_000_000


def baixar_modelo(progresso: Callable[[float], None] = lambda p: None) -> None:
    with _lock_modelo:
        if modelo_pronto():
            return
        destino = caminho_modelo()
        tmp = destino.with_suffix(".part")
        h = hashlib.sha256()
        req = urllib.request.Request(MODELO_URL, headers={"User-Agent": "FurArteKaraoke"})
        with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            feito = 0
            while True:
                bloco = r.read(1 << 18)
                if not bloco:
                    break
                f.write(bloco)
                h.update(bloco)
                feito += len(bloco)
                progresso(feito / total if total else 0.0)
        if h.hexdigest() != MODELO_SHA:
            tmp.unlink(missing_ok=True)
            raise RuntimeError("o modelo baixado não bate com o esperado (SHA-256)")
        tmp.replace(destino)
        log.info("modelo de separação baixado: %s", destino)


# ------------------------------------------------------------ ONNX
_GPUS = ("DmlExecutionProvider", "CUDAExecutionProvider")   # DirectML = qualquer placa de vídeo no Windows


def gpu_disponivel() -> bool:
    """O app tem como usar a placa de vídeo na IA? (No Windows sim, pelo DirectML; no Linux não.)"""
    if not disponivel():
        return False
    try:
        import onnxruntime as ort
        return any(p in ort.get_available_providers() for p in _GPUS)
    except Exception:  # noqa: BLE001
        return False


def _quer_gpu() -> bool:
    from . import config
    return bool(config.get("ia_gpu"))


def _criar_sessao(gpu: bool):
    import onnxruntime as ort
    so = ort.SessionOptions()
    # deixa núcleos livres pro vídeo e pra interface (a separação roda enquanto alguém canta)
    so.intra_op_num_threads = max(1, (os.cpu_count() or 4) // 2)
    so.inter_op_num_threads = 1
    disp = ort.get_available_providers()
    tentativas = []
    if gpu:
        so.enable_mem_pattern = False                         # exigido pelo DirectML
        so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        tentativas += [[p, "CPUExecutionProvider"] for p in _GPUS if p in disp]
    tentativas.append(["CPUExecutionProvider"])
    erro = None
    for prov in tentativas:
        try:
            s = ort.InferenceSession(str(caminho_modelo()), sess_options=so, providers=prov)
            log.info("separação usando %s", s.get_providers()[0])
            return s
        except Exception as e:     # noqa: BLE001  (driver velho, placa sem DirectX 12...: vai de processador)
            erro = e
            log.warning("separação: %s falhou: %s", prov[0], e)
    raise RuntimeError(f"não deu pra carregar o modelo: {erro}")


def usando_gpu() -> bool:
    """A última separação rodou na placa de vídeo?"""
    return _sessao is not None and _sessao.get_providers()[0] in _GPUS


def _sessao_onnx():
    global _sessao, _sessao_gpu
    gpu = _quer_gpu()
    with _lock_sessao:
        if _sessao is None or _sessao_gpu != gpu:     # mudou a opção nas Configurações: recria
            _sessao = None
            _sessao = _criar_sessao(gpu)
            _sessao_gpu = gpu
        return _sessao


# ------------------------------------------------------------ STFT (igual ao torch.stft center=True)
_cache: dict = {}


def _consts():
    if not _cache:
        import numpy as np
        jan = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N_FFT) / N_FFT)).astype(np.float32)   # Hann periódica
        idx = np.arange(DIM_T)[:, None] * HOP + np.arange(N_FFT)[None, :]
        norm = np.zeros(N_FFT + HOP * (DIM_T - 1), np.float32)
        for t in range(DIM_T):
            norm[t * HOP:t * HOP + N_FFT] += jan ** 2
        _cache.update(jan=jan, idx=idx, norm=np.maximum(norm, 1e-8))
    return _cache


def _stft(x):
    """x [2, CHUNK] → espectro [1, 4, DIM_F, DIM_T] (canal0 real, canal0 imag, canal1 real, canal1 imag)."""
    import numpy as np
    c = _consts()
    p = np.pad(x, ((0, 0), (N_FFT // 2, N_FFT // 2)), mode="reflect")
    quadros = p[:, c["idx"]] * c["jan"]                      # [2, T, N_FFT]
    spec = np.fft.rfft(quadros, axis=-1).transpose(0, 2, 1)[:, :DIM_F]   # [2, F, T]
    return np.stack([spec.real, spec.imag], axis=1).reshape(1, 4, DIM_F, DIM_T).astype(np.float32)


def _istft(s):
    """[1, 4, DIM_F, DIM_T] → [2, CHUNK]."""
    import numpy as np
    c = _consts()
    s = s.reshape(2, 2, DIM_F, DIM_T)
    cheio = np.zeros((2, N_FFT // 2 + 1, DIM_T), np.complex64)
    cheio[:, :DIM_F] = s[:, 0] + 1j * s[:, 1]
    quadros = np.fft.irfft(cheio.transpose(0, 2, 1), n=N_FFT, axis=-1).astype(np.float32) * c["jan"]
    out = np.zeros((2, c["norm"].shape[0]), np.float32)
    for t in range(DIM_T):
        out[:, t * HOP:t * HOP + N_FFT] += quadros[:, t]
    out /= c["norm"]
    return out[:, N_FFT // 2:N_FFT // 2 + CHUNK]


def separar_array(mix, progresso: Callable[[float], None] = lambda p: None,
                  cancelado: Callable[[], bool] = lambda: False):
    """mix [2, N] float32 (44,1 kHz) → instrumental [2, N]."""
    import numpy as np
    sess = _sessao_onnx()
    n = mix.shape[1]
    pad = GEN + TRIM - (n % GEN)
    mistura = np.concatenate([np.zeros((2, TRIM), np.float32), mix, np.zeros((2, pad), np.float32)], axis=1)
    total = mistura.shape[1]
    passo = int((1 - SOBREPOSICAO) * CHUNK)
    res = np.zeros_like(mistura)
    div = np.zeros(total, np.float32)
    inicios = list(range(0, total, passo))
    for k, i in enumerate(inicios):
        if cancelado():
            raise Cancelado()
        fim = min(i + CHUNK, total)
        real = fim - i
        parte = mistura[:, i:fim]
        if real < CHUNK:
            parte = np.concatenate([parte, np.zeros((2, CHUNK - real), np.float32)], axis=1)
        spec = _stft(parte)
        spec[:, :, :3, :] = 0                     # igual ao UVR: zera as 3 primeiras faixas
        pred = sess.run(None, {"input": spec})[0]
        onda = _istft(pred)[:, :real]
        w = np.hanning(real).astype(np.float32) if real > 1 else np.ones(real, np.float32)
        res[:, i:fim] += onda * w
        div[i:fim] += w
        progresso((k + 1) / len(inicios))
    res /= np.maximum(div, 1e-8)
    return res[:, TRIM:TRIM + n]


# ------------------------------------------------------------ arquivos
def _ffmpeg() -> str:
    p = caminhos.achar_ffmpeg()
    if not p:
        raise RuntimeError("ffmpeg não encontrado")
    return str(p)


def ler_audio(arquivo: Path):
    import numpy as np
    r = subprocess.run([_ffmpeg(), "-v", "error", "-i", str(arquivo), "-vn", "-ac", "2", "-ar", str(TAXA),
                        "-f", "f32le", "-"], capture_output=True, creationflags=_SEM_JANELA, check=True)
    a = np.frombuffer(r.stdout, np.float32)
    return a[: a.size - a.size % 2].reshape(-1, 2).T.copy()


def gravar_audio(onda, destino: Path) -> None:
    import numpy as np
    tmp = destino.with_name(destino.stem + ".tmp" + destino.suffix)
    dados = np.clip(onda.T, -1.0, 1.0).astype(np.float32).tobytes()
    subprocess.run([_ffmpeg(), "-v", "error", "-y", "-f", "f32le", "-ac", "2", "-ar", str(TAXA), "-i", "-",
                    "-c:a", "aac", "-b:a", "192k", str(tmp)], input=dados, creationflags=_SEM_JANELA, check=True)
    tmp.replace(destino)


def separar_arquivo(video: Path, destino: Path, progresso: Callable[[float], None] = lambda p: None,
                    cancelado: Callable[[], bool] = lambda: False) -> None:
    """Gera o instrumental (.m4a) de um vídeo baixado. progresso vai de 0 a 1."""
    if not modelo_pronto():
        baixar_modelo(lambda p: progresso(0.15 * p))
    base = 0.15
    progresso(base)
    mix = ler_audio(video)
    progresso(base + 0.03)
    inst = separar_array(mix, lambda p: progresso(base + 0.03 + 0.78 * p), cancelado)
    gravar_audio(inst, destino)
    progresso(1.0)
