#!/usr/bin/env bash
# Gera dist/FurArteKaraoke-x86_64.AppImage (rodar da raiz do projeto, num Ubuntu 22.04+)
# Precisa: sudo apt install libmpv2 python3-venv libxcb-cursor0 file
set -euo pipefail
cd "$(dirname "$0")/../.."
python3 -m pip install -r requirements.txt pyinstaller
python3 -m PyInstaller --noconfirm --clean tools/empacotar/FurArteKaraoke.spec

APPDIR=build/AppDir
rm -rf "$APPDIR"; mkdir -p "$APPDIR/usr"
cp -a dist/furarte-karaoke "$APPDIR/usr/furarte-karaoke"
cp furarte_karaoke/recursos/icone.png "$APPDIR/furarte-karaoke.png"
cat > "$APPDIR/furarte-karaoke.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=FurArte Karaokê
Comment=Karaokê com fila, tom e 2 telas
Exec=furarte-karaoke
Icon=furarte-karaoke
Categories=AudioVideo;
DESK
cat > "$APPDIR/AppRun" <<'RUN'
#!/bin/sh
AQUI="$(dirname "$(readlink -f "$0")")"
export LD_LIBRARY_PATH="$AQUI/usr/furarte-karaoke/_internal/bin:$AQUI/usr/furarte-karaoke/_internal:${LD_LIBRARY_PATH:-}"
exec "$AQUI/usr/furarte-karaoke/furarte-karaoke" "$@"
RUN
chmod +x "$APPDIR/AppRun"
[ -x build/appimagetool ] || { curl -L -o build/appimagetool \
  https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage; chmod +x build/appimagetool; }
APPIMAGE_EXTRACT_AND_RUN=1 ARCH=x86_64 build/appimagetool "$APPDIR" dist/FurArteKaraoke-x86_64.AppImage
echo "Pronto: dist/FurArteKaraoke-x86_64.AppImage"
