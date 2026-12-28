@echo off
python -m pip install pyinstaller ursina
set EKLE=--paths kod --add-data "assets;assets"
pyinstaller --noconfirm --onedir --windowed --name GezegenLab --collect-all ursina --collect-all panda3d --collect-submodules gezegenler %EKLE% main.py
echo Program: dist\GezegenLab\GezegenLab.exe
pause
