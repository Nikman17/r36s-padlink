@echo off
setlocal
cd /d "%~dp0"
python -m pip install -r requirements-build.txt || exit /b 1
python -m PyInstaller --onefile --console --name PadLinkReceiver --collect-all vgamepad --paths ..\common padlink_receiver.py || exit /b 1
copy /y dist\PadLinkReceiver.exe .\PadLinkReceiver.exe
echo Built %CD%\PadLinkReceiver.exe
