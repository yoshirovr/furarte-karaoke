"""Separar música e artista de um título do YouTube ("Artista - Música (Karaokê)").

Qual lado é o artista: o nome do canal ("Tim Maia - Topic", "TimMaiaVEVO"), depois os artistas que já estão na
biblioteca; sem pista, o jeito mais comum ("Artista - Música"), menos nos canais que fazem ao contrário (KaraFun).
"""
from __future__ import annotations

import re
import unicodedata

_PARENTESES = re.compile(r"\s*[\(\[\{【][^\)\]\}】]*[\)\]\}】]")
_LIXO_FIM = re.compile(
    r"\s*[-–—|:/~]+\s*(karaok[eê]?|instrumental|playback|vers[ãa]o karaok[eê]|karaoke version|"
    r"with lyrics|com letra|lyrics|letra|official (music )?video|clipe oficial|v[ií]deo oficial|audio|áudio)\b.*$",
    re.I)
_LIXO_COMECO = re.compile(r"^\s*(karaok[eê]|kara[oô]k[eê]|playback|instrumental|lyrics|letra)\s*[-–—|:~]+\s*", re.I)
_PALAVRA_SOLTA = re.compile(r"\b(karaok[eê]|kara[oô]k[eê]|karaoke version|instrumental|playback)\b", re.I)
_SEPARADORES = (" - ", " – ", " — ", " ~ ")
# canais de karaokê/letra: o nome deles não é artista
_CANAL_KARAOKE = re.compile(r"karaok|kara[oô]k|karafun|sing ?king|playback|instrumental|lyric|letra|backing|"
                            r"zoom karaoke|cover|music ?box|piano|ytmusic|^$", re.I)
# canais que escrevem "Música - Artista"
_MUSICA_PRIMEIRO = re.compile(r"karafun", re.I)


def compacto(s: str) -> str:
    """Minúsculas sem acento, sem espaço nem pontuação: pra comparar nomes."""
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def limpar(s: str) -> str:
    """Tira o que estiver entre parênteses/colchetes, o que vem depois de "|" e as palavras de karaokê."""
    s = s or ""
    if "|" in s:
        primeiro = s.split("|", 1)[0].strip()
        if primeiro:
            s = primeiro
    s = _PARENTESES.sub("", s)
    s = _LIXO_COMECO.sub("", s)
    s = _LIXO_FIM.sub("", s)
    s = _PALAVRA_SOLTA.sub("", s)
    s = re.sub(r"\s{2,}", " ", s).strip(" -–—|:/~·\"'")
    return s


def artista_do_canal(canal: str) -> str:
    """Canal do próprio artista: "Tim Maia - Topic", "TimMaiaVEVO", "Tim Maia Oficial" → "Tim Maia"."""
    c = (canal or "").strip()
    c = re.sub(r"\s*-\s*(topic|tópico|t[oó]pico)$", "", c, flags=re.I)
    c = re.sub(r"\s*(vevo|oficial|official|tv|channel|canal)$", "", c, flags=re.I).strip()
    return c


def canal_de_karaoke(canal: str) -> bool:
    return bool(_CANAL_KARAOKE.search((canal or "").strip()))


def tem_separador(titulo: str) -> bool:
    s = _LIXO_COMECO.sub("", _PARENTESES.sub("", (titulo or "").split("|", 1)[0]))
    return any(sep in s for sep in _SEPARADORES)


def _parecido(a: str, b: str) -> bool:
    a, b = compacto(a), compacto(b)
    if not a or not b:
        return False
    return a == b or (min(len(a), len(b)) >= 4 and (a in b or b in a))


def separar(titulo: str, canal: str = "", conhecidos: set[str] | None = None) -> tuple[str, str]:
    """(música, artista). `conhecidos`: nomes compactos (compacto()) de artistas que já estão na biblioteca."""
    conhecidos = conhecidos or set()
    bruto = titulo or ""
    s = bruto.split("|", 1)[0] if bruto.split("|", 1)[0].strip() else bruto
    s = _LIXO_COMECO.sub("", _PARENTESES.sub("", s)).strip()
    do_canal = "" if canal_de_karaoke(canal) else artista_do_canal(canal)
    for sep in _SEPARADORES:
        if sep in s:
            a, b = (limpar(x) for x in s.split(sep, 1))
            if not a or not b:
                break
            if do_canal and _parecido(b, do_canal) and not _parecido(a, do_canal):
                return a, b
            if do_canal and _parecido(a, do_canal):
                return b, a
            ca, cb = compacto(a) in conhecidos, compacto(b) in conhecidos
            if cb and not ca:
                return a, b
            if ca and not cb:
                return b, a
            if _MUSICA_PRIMEIRO.search(canal or "") or _MUSICA_PRIMEIRO.search(bruto):
                return a, b
            return b, a
    musica = limpar(s) or limpar(bruto) or bruto.strip()
    if do_canal and (compacto(do_canal) in conhecidos or re.search(r"(-\s*topic|vevo)$", canal or "", re.I)):
        return musica, do_canal
    return musica, ""


def juntar(musica: str, artista: str) -> str:
    """Como a música aparece numa linha só: "Música — Artista"."""
    return f"{musica} — {artista}" if artista else musica
