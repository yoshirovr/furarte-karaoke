"""Sons sintetizados (nada de arquivo de áudio de terceiros): o 'ta-dá' do próximo participante."""
from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

from . import caminhos

TAXA = 44100


def _nota(freq: float, dur: float, vol: float, ataque: float = 0.01, soltura: float = 0.25) -> list[float]:
    n = int(dur * TAXA)
    out = []
    for i in range(n):
        tt = i / TAXA
        env = min(1.0, tt / ataque) * (1.0 if tt < dur - soltura else max(0.0, (dur - tt) / soltura))
        vib = 1 + 0.004 * math.sin(2 * math.pi * 5.5 * tt) * min(1.0, tt / 0.3)
        f = freq * vib
        # "metal" brilhante: fundamental + harmônicos ímpares e pares decrescentes
        s = (math.sin(2 * math.pi * f * tt) + 0.5 * math.sin(4 * math.pi * f * tt)
             + 0.33 * math.sin(6 * math.pi * f * tt) + 0.2 * math.sin(8 * math.pi * f * tt)
             + 0.12 * math.sin(10 * math.pi * f * tt))
        out.append(s * env * vol)
    return out


def _misturar(base: list[float], som: list[float], inicio: float) -> None:
    i0 = int(inicio * TAXA)
    if len(base) < i0 + len(som):
        base.extend([0.0] * (i0 + len(som) - len(base)))
    for i, v in enumerate(som):
        base[i0 + i] += v


def gerar_tada(destino: Path) -> Path:
    faixa: list[float] = []
    # "ta" curtinho (sol maior) e "dá" longo (dó maior uma oitava acima), tipo fanfarra de jogo anos 2000
    for f in (392.0, 493.9, 587.3):
        _misturar(faixa, _nota(f, 0.16, 0.16, soltura=0.05), 0.0)
    for f in (523.3, 659.3, 784.0, 1046.5):
        _misturar(faixa, _nota(f, 1.25, 0.14, soltura=0.7), 0.19)
    # brilhinho
    for k, f in enumerate((2093.0, 2637.0, 3136.0, 4186.0)):
        _misturar(faixa, _nota(f, 0.18, 0.05, ataque=0.003, soltura=0.15), 0.22 + k * 0.06)
    pico = max(1e-6, max(abs(v) for v in faixa))
    with wave.open(str(destino), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TAXA)
        w.writeframes(b"".join(struct.pack("<h", int(v / pico * 0.85 * 32767)) for v in faixa))
    return destino


def arquivo_tada() -> Path:
    p = caminhos.pasta_dados() / "tada.wav"
    if not p.is_file():
        gerar_tada(p)
    return p
