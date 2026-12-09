"""Estado do computador pro cabeçalho: baterias, som e Wi-Fi.

Linux (o principal): baterias em /sys/class/power_supply/BAT*, som pelo `pactl` na saída que o app usa,
Wi-Fi pelo `nmcli` (ou /proc/net/wireless + `iwgetid`). Windows: o que ele dá sem instalar nada
(bateria somada, Wi-Fi pelo `netsh`, volume pela API do Windows).
O que não existe no computador (sem bateria, sem pactl, sem Wi-Fi) volta None e fica escondido.

Tudo aqui roda numa thread (nunca na tela): os comandos externos podem demorar.
As raízes e os comandos são variáveis do módulo pros testes trocarem por falsos.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

LINUX = sys.platform.startswith("linux")
WINDOWS = sys.platform == "win32"

RAIZ_BATERIAS = Path("/sys/class/power_supply")
RAIZ_REDE = Path("/sys/class/net")
PROC_WIRELESS = Path("/proc/net/wireless")
PACTL: list[str] = ["pactl"]
NMCLI: list[str] = ["nmcli"]
IWGETID: list[str] = ["iwgetid"]
NETSH: list[str] = ["netsh"]

_SEM_JANELA = 0x08000000 if WINDOWS else 0   # CREATE_NO_WINDOW


@dataclass
class Bateria:
    nome: str          # BAT0
    pct: int           # 0..100
    estado: str        # carregando | descarregando | parada | cheia | ""


@dataclass
class Som:
    dispositivo: str   # descrição do pactl (ou o nome)
    volume: int        # %
    mudo: bool


@dataclass
class WiFi:
    conectado: bool
    rede: str = ""
    sinal: int = 0     # %


@dataclass
class Estado:
    baterias: list[Bateria] = field(default_factory=list)
    som: Som | None = None
    wifi: WiFi | None = None


def qualidade(sinal: int) -> str:
    """ótimo / bom / razoável / ruim (chave do textos.py)."""
    return "sinal_otimo" if sinal >= 80 else "sinal_bom" if sinal >= 60 else "sinal_razoavel" if sinal >= 35 \
        else "sinal_ruim"


def barras(sinal: int) -> int:
    """0..4 tracinhos."""
    return 0 if sinal <= 0 else 1 if sinal < 35 else 2 if sinal < 60 else 3 if sinal < 80 else 4


# ---------------------------------------------------------------- comandos de fora

def _env_host() -> dict[str, str]:
    """Ambiente pros programas do sistema: em inglês (pra ler a saída) e sem as bibliotecas de dentro do
    AppImage/PyInstaller no LD_LIBRARY_PATH (o pactl/nmcli do sistema quebrariam com elas)."""
    env = dict(os.environ)
    env["LC_ALL"] = "C"
    env["LANG"] = "C"
    if not WINDOWS:
        orig = env.pop("LD_LIBRARY_PATH_ORIG", None)
        dentro = [x for x in (env.get("APPDIR"), getattr(sys, "_MEIPASS", None)) if x]
        partes = [p for p in env.get("LD_LIBRARY_PATH", "").split(os.pathsep)
                  if p and not any(p.startswith(d) for d in dentro) and "/.mount_" not in p and "_internal" not in p]
        if orig is not None:
            partes = [p for p in orig.split(os.pathsep) if p]
        if partes:
            env["LD_LIBRARY_PATH"] = os.pathsep.join(partes)
        else:
            env.pop("LD_LIBRARY_PATH", None)
        for k in ("PYTHONHOME", "PYTHONPATH", "QT_PLUGIN_PATH", "QML2_IMPORT_PATH"):
            env.pop(k, None)
    return env


def _rodar(cmd: list[str], timeout: float = 4.0) -> str | None:
    """Saída do comando, ou None se não existe / deu erro."""
    if not cmd or (not Path(cmd[0]).is_file() and not shutil.which(cmd[0])):
        return None
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout, env=_env_host(),
                           stdin=subprocess.DEVNULL, creationflags=_SEM_JANELA)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    for cod in ("utf-8", "cp850", "latin-1"):
        try:
            return r.stdout.decode(cod)
        except UnicodeDecodeError:
            continue
    return None


# ---------------------------------------------------------------- baterias

_ESTADOS = {"charging": "carregando", "discharging": "descarregando", "not charging": "parada",
            "full": "cheia"}


def _ler(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def baterias_linux(raiz: Path | None = None) -> list[Bateria]:
    raiz = raiz or RAIZ_BATERIAS
    out = []
    try:
        pastas = sorted(p for p in raiz.iterdir() if p.name.upper().startswith("BAT"))
    except OSError:
        return []
    for p in pastas:
        if _ler(p / "type") not in ("", "Battery") or _ler(p / "present") == "0":
            continue
        cap = _ler(p / "capacity")
        if not cap.lstrip("-").isdigit():
            cheia, agora = _ler(p / "energy_full") or _ler(p / "charge_full"), _ler(p / "energy_now") or _ler(p / "charge_now")
            if not (cheia.isdigit() and agora.isdigit() and int(cheia) > 0):
                continue
            cap = str(round(100 * int(agora) / int(cheia)))
        out.append(Bateria(p.name, max(0, min(100, int(cap))), _ESTADOS.get(_ler(p / "status").lower(), "")))
    return out


def baterias_windows() -> list[Bateria]:
    try:
        import ctypes
        from ctypes import wintypes

        class SPS(ctypes.Structure):
            _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                        ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                        ("BatteryLifeTime", wintypes.DWORD), ("BatteryFullLifeTime", wintypes.DWORD)]
        s = SPS()
        if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)):
            return []
    except Exception:  # noqa: BLE001
        return []
    if s.BatteryFlag == 255 or s.BatteryFlag & 128 or s.BatteryLifePercent > 100:
        return []          # sem bateria (desktop) ou desconhecida
    if s.BatteryFlag & 8:
        estado = "carregando"
    elif s.ACLineStatus == 1:
        estado = "cheia" if s.BatteryLifePercent >= 99 else "parada"
    else:
        estado = "descarregando"
    return [Bateria("", int(s.BatteryLifePercent), estado)]


# ---------------------------------------------------------------- som (pactl)

def _blocos_sinks(txt: str) -> list[dict]:
    sinks, d = [], None
    for linha in txt.splitlines():
        if re.match(r"^\S.*#\d+", linha):              # "Sink #57"
            d = {}
            sinks.append(d)
            continue
        if d is None:
            continue
        m = re.match(r"^\s+(Name|Description|Mute|Volume):\s*(.*)$", linha)
        if m and m.group(1) not in d:
            d[m.group(1)] = m.group(2).strip()
    return sinks


def _pct(volume: str) -> int | None:
    vs = [int(x) for x in re.findall(r"(\d+)%", volume)]
    return round(sum(vs) / len(vs)) if vs else None


def som_pactl(dispositivo: str = "auto", cmd: list[str] | None = None) -> Som | None:
    """A saída que o app usa (config audio_device do mpv: "auto" = a padrão do sistema)."""
    cmd = cmd or PACTL
    txt = _rodar(cmd + ["list", "sinks"])
    if txt is None:
        return None
    sinks = [s for s in _blocos_sinks(txt) if s.get("Name")]
    if not sinks:
        return None
    nome = ""
    if dispositivo and dispositivo != "auto":
        nome = re.sub(r"^(pulse|pipewire|pulseaudio)/", "", dispositivo)
    if not nome or not any(s["Name"] == nome for s in sinks):
        info = _rodar(cmd + ["info"]) or ""
        m = re.search(r"^Default Sink:\s*(\S+)", info, re.M)
        nome = m.group(1) if m else ""
        if not nome:
            nome = (_rodar(cmd + ["get-default-sink"]) or "").strip()
    s = next((x for x in sinks if x["Name"] == nome), sinks[0])
    vol = _pct(s.get("Volume", ""))
    if vol is None:
        return None
    return Som(s.get("Description") or s["Name"], vol, s.get("Mute", "").lower() in ("yes", "sim", "true", "1"))


def som_windows() -> Som | None:
    """Volume da saída padrão pela API do Windows (IAudioEndpointVolume), sem instalar nada."""
    try:
        return _som_windows()
    except Exception:  # noqa: BLE001
        return None


def _som_windows() -> Som | None:
    import ctypes
    from ctypes import POINTER, byref, c_float, c_int, c_uint, c_void_p, wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("a", c_uint), ("b", ctypes.c_ushort), ("c", ctypes.c_ushort), ("d", ctypes.c_ubyte * 8)]

    def guid(s: str) -> GUID:
        import uuid
        u = uuid.UUID(s)
        g = GUID()
        g.a, g.b, g.c = u.fields[0], u.fields[1], u.fields[2]
        g.d[:] = list(u.bytes[8:])
        return g

    ole = ctypes.OleDLL("ole32")
    # COINIT_MULTITHREADED na thread do painel; se a thread já tem COM (ex.: a da tela, STA) usa o que já tem
    hr = ctypes.windll.ole32.CoInitializeEx(None, 0) & 0xFFFFFFFF
    iniciou = hr in (0, 1)
    if not iniciou and hr != 0x80010106:     # RPC_E_CHANGED_MODE
        return None
    try:
        CLSID_MMDeviceEnumerator = guid("BCDE0395-E52F-467C-8E3D-C4579291692E")
        IID_IMMDeviceEnumerator = guid("A95664D2-9614-4F35-A746-DE8DB63617E6")
        IID_IAudioEndpointVolume = guid("5CDF2C82-841E-4546-9722-0CF74078229A")
        enum = c_void_p()
        ole.CoCreateInstance(byref(CLSID_MMDeviceEnumerator), None, 1 | 4, byref(IID_IMMDeviceEnumerator),
                             byref(enum))

        def metodo(obj: c_void_p, i: int, *tipos):
            vt = ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents
            return ctypes.WINFUNCTYPE(ctypes.HRESULT, c_void_p, *tipos)(vt[i])

        objs = [enum]
        try:
            dev = c_void_p()
            # IMMDeviceEnumerator::GetDefaultAudioEndpoint(eRender=0, eMultimedia=1)
            metodo(enum, 4, c_int, c_int, POINTER(c_void_p))(enum, 0, 1, byref(dev))
            objs.append(dev)
            vol = c_void_p()
            # IMMDevice::Activate(iid, CLSCTX_ALL, NULL, out)
            metodo(dev, 3, POINTER(GUID), wintypes.DWORD, c_void_p, POINTER(c_void_p))(
                dev, byref(IID_IAudioEndpointVolume), 23, None, byref(vol))
            objs.append(vol)
            nivel, mudo = c_float(), wintypes.BOOL()
            # IAudioEndpointVolume: 9 = GetMasterVolumeLevelScalar, 15 = GetMute
            metodo(vol, 9, POINTER(c_float))(vol, byref(nivel))
            metodo(vol, 15, POINTER(wintypes.BOOL))(vol, byref(mudo))
            return Som(_nome_saida_windows(dev, metodo), round(nivel.value * 100), bool(mudo.value))
        finally:
            for o in reversed(objs):
                if o:
                    metodo(o, 2)(o)      # Release
    finally:
        if iniciou:
            ole.CoUninitialize()


def _nome_saida_windows(dev, metodo) -> str:
    """Nome amigável da saída (IMMDevice::OpenPropertyStore + PKEY_Device_FriendlyName); "" se não der."""
    import ctypes
    from ctypes import POINTER, byref, c_void_p, wintypes
    try:
        class PROPERTYKEY(ctypes.Structure):
            _fields_ = [("fmtid", ctypes.c_byte * 16), ("pid", wintypes.DWORD)]

        class PROPVARIANT(ctypes.Structure):
            _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort),
                        ("r3", ctypes.c_ushort), ("p", c_void_p), ("p2", c_void_p)]
        import uuid
        k = PROPERTYKEY()
        k.fmtid[:] = list(uuid.UUID("A45C254E-DF1C-4EFD-8020-67D146A850E0").bytes_le)
        k.pid = 14
        loja = c_void_p()
        metodo(dev, 4, wintypes.DWORD, POINTER(c_void_p))(dev, 0, byref(loja))   # STGM_READ
        try:
            pv = PROPVARIANT()
            metodo(loja, 5, POINTER(PROPERTYKEY), POINTER(PROPVARIANT))(loja, byref(k), byref(pv))
            nome = ctypes.wstring_at(pv.p) if pv.vt == 31 and pv.p else ""   # VT_LPWSTR
            if pv.vt:
                ctypes.OleDLL("ole32").PropVariantClear(byref(pv))
            return nome
        finally:
            metodo(loja, 2)(loja)
    except Exception:  # noqa: BLE001
        return ""


# ---------------------------------------------------------------- Wi-Fi

def adaptadores_wifi(raiz: Path | None = None) -> list[str]:
    raiz = raiz or RAIZ_REDE
    try:
        return sorted(p.name for p in raiz.iterdir() if (p / "wireless").exists() or (p / "phy80211").exists())
    except OSError:
        return []


def wifi_linux() -> WiFi | None:
    adapt = adaptadores_wifi()
    # 1) nmcli: rede e sinal em %
    txt = _rodar(NMCLI + ["-t", "-f", "ACTIVE,SSID,SIGNAL", "device", "wifi", "list", "--rescan", "no"])
    if txt is not None:
        for linha in txt.splitlines():
            partes = re.split(r"(?<!\\):", linha)
            if len(partes) >= 3 and partes[0].lower() in ("yes", "sim"):
                sinal = int(partes[-1]) if partes[-1].strip().isdigit() else 0
                rede = ":".join(partes[1:-1]).replace("\\:", ":")
                return WiFi(True, rede, max(0, min(100, sinal)))
        if adapt or txt.strip():
            return WiFi(False)
    # 2) /proc/net/wireless (qualidade de 0 a 70) + iwgetid (nome da rede)
    try:
        linhas = PROC_WIRELESS.read_text(encoding="utf-8", errors="replace").splitlines()[2:]
    except OSError:
        linhas = []
    for linha in linhas:
        m = re.match(r"^\s*([^:\s]+):\s+\S+\s+(-?[\d.]+)", linha)
        if not m:
            continue
        adapt = adapt or [m.group(1)]
        q = float(m.group(2))
        if q <= 0:
            continue
        rede = (_rodar(IWGETID + [m.group(1), "-r"]) or _rodar(IWGETID + ["-r"]) or "").strip()
        return WiFi(True, rede, max(0, min(100, round(q * 100 / 70))))
    return WiFi(False) if adapt else None


def wifi_windows() -> WiFi | None:
    txt = _rodar(NETSH + ["wlan", "show", "interfaces"])
    if not txt or not re.search(r":", txt):
        return None
    # "Estado : conectado" / "State : connected"; "SSID : rede"; "Sinal : 78%"
    m_sinal = re.search(r"^\s*(?:Signal|Sinal|Señal|Signal)\s*:\s*(\d+)\s*%", txt, re.M | re.I)
    m_ssid = re.search(r"^\s*SSID\s*:\s*(.*)$", txt, re.M)
    if not (m_sinal or re.search(r"^\s*(?:Name|Nome|Nombre)\s*:", txt, re.M | re.I)):
        return None        # sem adaptador Wi-Fi
    if m_sinal:
        return WiFi(True, m_ssid.group(1).strip() if m_ssid else "", int(m_sinal.group(1)))
    return WiFi(False)


# ---------------------------------------------------------------- tudo

def ler(dispositivo_audio: str = "auto") -> Estado:
    e = Estado()
    try:
        e.baterias = baterias_linux() if LINUX else baterias_windows() if WINDOWS else []
    except Exception:  # noqa: BLE001
        e.baterias = []
    try:
        e.som = som_pactl(dispositivo_audio) if LINUX else som_windows() if WINDOWS else None
    except Exception:  # noqa: BLE001
        e.som = None
    try:
        e.wifi = wifi_linux() if LINUX else wifi_windows() if WINDOWS else None
    except Exception:  # noqa: BLE001
        e.wifi = None
    return e
