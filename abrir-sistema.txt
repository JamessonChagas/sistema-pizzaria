@echo off
cd /d %~dp0
rem Abre o sistema na janela propria do aplicativo (sem digitar localhost).
rem Para o modo servidor no navegador, use o iniciar.bat.
start "" pythonw abrir_sistema.py
