"""Configurações salvas em config.json na pasta de dados."""
from __future__ import annotations

import json
import sys
import threading
from typing import Any

PADRAO: dict[str, Any] = {
    "idioma": "",                 # "" = automático pelo sistema
    "tela_karaoke": "",           # nome da QScreen; "" = a primeira que não é a principal
    "audio_device": "auto",
    "qualidade": 720,             # altura máxima do vídeo baixado
    "pasta_biblioteca": "",
    "busca_add_karaoke": True,    # acrescenta "karaokê" na busca
    "som_tada": True,
    "volume_tada": 80,
    "segundos_cantando": 6,
    "segundos_proximo": 20,
    "painel_fixo": False,         # lista dos próximos do lado do vídeo o tempo todo (botão "Próximos na TV")
    "painel_inicio": 20,          # sem o fixo: mostra a lista nos primeiros N segundos de cada música (0 = não)
    "painel_qtd": 4,              # quantos próximos na lista
    "atraso_equip": 0.0,          # sincronia do equipamento (s): + = a música vai depois da imagem
    "ia_gpu": False,              # remoção de voz com IA na placa de vídeo (Windows, DirectML)
    "quiosque": False,            # modo quiosque: tela cheia, caixas dentro da janela, botão Sair (pede o PIN)
    "pin_hash": "",               # PIN do quiosque (sha256), "" = sem PIN
    "rolagem": "devagar",         # velocidade da rodinha nas listas (rolagem.VELOCIDADES)
    "comecar_sozinho": 0,         # segundos depois de chamar o próximo pra música começar sozinha (0 = não)
    # aba YouTube sem placa de vídeo: no Linux já vem ligado (driver de vídeo de cada distro derrubava o
    # navegador); no Windows liga sozinho se o navegador derrubou o app
    "navegador_sem_gpu": sys.platform.startswith("linux"),
    "marca_dagua": True,
    "navegador_mudo": True,
    "verificar_updates": True,
    "ultimo_update_ytdlp": 0,
    "pular_versao": "",
    "geometria": "",
}

_lock = threading.Lock()
_dados: dict[str, Any] | None = None


def _arquivo():
    from .caminhos import pasta_dados
    return pasta_dados() / "config.json"


def _carregar() -> dict[str, Any]:
    global _dados
    if _dados is None:
        d = dict(PADRAO)
        try:
            d.update(json.loads(_arquivo().read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
        _dados = d
    return _dados


def get(chave: str) -> Any:
    with _lock:
        return _carregar().get(chave, PADRAO.get(chave))


def set(chave: str, valor: Any) -> None:  # noqa: A001
    with _lock:
        d = _carregar()
        d[chave] = valor
        tmp = _arquivo().with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(_arquivo())
