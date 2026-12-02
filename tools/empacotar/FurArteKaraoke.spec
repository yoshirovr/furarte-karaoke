# PyInstaller: um .exe (Windows) / uma pasta (Linux, vira AppImage)
# rodar da raiz do projeto: pyinstaller tools/empacotar/FurArteKaraoke.spec
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_dynamic_libs

RAIZ = Path(SPECPATH).parent.parent
LINUX = sys.platform.startswith("linux")

# no Linux a libmpv do sistema de build vai junto (o PyInstaller puxa as dependências dela)
binarios = []
if LINUX:
    import os
    libs = [c for c in ("/usr/lib/x86_64-linux-gnu/libmpv.so.2", "/usr/lib64/libmpv.so.2", "/usr/lib/libmpv.so.2")
            if os.path.exists(c)]
    if not libs:
        raise SystemExit("instale a libmpv2 (sudo apt install libmpv2)")
    binarios = [(libs[0], "bin")]

a = Analysis(
    [str(RAIZ / "rodar.py")],
    pathex=[str(RAIZ)],
    binaries=binarios + collect_dynamic_libs("onnxruntime"),
    datas=[(str(RAIZ / "furarte_karaoke" / "recursos"), "furarte_karaoke/recursos")],
    hiddenimports=["mpv", "furarte_karaoke.app", "furarte_karaoke.gui", "furarte_karaoke.player", "furarte_karaoke.separacao", "numpy",
                   "onnxruntime", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineCore", "PySide6.QtNetwork"],
    excludes=["tkinter", "yt_dlp", "PySide6.Qt3DCore", "PySide6.QtCharts", "PySide6.QtDataVisualization",
              "PySide6.QtMultimedia", "PySide6.QtQuick3D", "PySide6.QtPdf", "PySide6.QtBluetooth",
              "PySide6.QtSensors", "PySide6.QtSerialPort", "PySide6.QtSql", "PySide6.QtTest",
              "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtLocation", "PySide6.QtPositioning"],
    noarchive=False,
)
pyz = PYZ(a.pure)
if LINUX:
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="furarte-karaoke", console=False,
              icon=str(RAIZ / "furarte_karaoke" / "recursos" / "icone.png"))
    coll = COLLECT(exe, a.binaries, a.datas, name="furarte-karaoke")
else:
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="FurArteKaraoke", console=False, upx=False,
              icon=str(RAIZ / "furarte_karaoke" / "recursos" / "icone.ico"),
              version=None)
