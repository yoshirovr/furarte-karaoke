@echo off
rem Gera dist\FurArteKaraoke.exe (rodar da raiz do projeto)
cd /d "%~dp0\..\.."
python -m pip install -r requirements.txt pyinstaller || exit /b 1
python -m PyInstaller --noconfirm --clean tools\empacotar\FurArteKaraoke.spec || exit /b 1
echo Pronto: dist\FurArteKaraoke.exe
