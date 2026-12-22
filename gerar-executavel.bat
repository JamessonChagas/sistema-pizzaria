@echo off
chcp 65001 >nul
cd /d %~dp0
title Gerar executavel - Sistema de Pizzaria
echo ============================================================
echo  Gerando o SistemaPizzaria.exe
echo  Isso leva alguns minutos na primeira vez.
echo ============================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [ERRO] Python nao encontrado neste computador.
    echo Instale o Python 3 em https://www.python.org/downloads/
    echo e marque a opcao "Add python.exe to PATH" na instalacao.
    echo Depois clique duas vezes neste arquivo de novo.
    pause
    exit /b 1
)

echo [1/3] Instalando o PyInstaller (so precisa na primeira vez)...
python -m pip install --upgrade -r requirements-build.txt
if errorlevel 1 (
    echo.
    echo [ERRO] Nao consegui instalar o PyInstaller. Confira a internet e tente de novo.
    pause
    exit /b 1
)

echo.
echo [2/3] Gerando o executavel...
python -m PyInstaller --noconfirm --clean --onefile --windowed --name SistemaPizzaria --icon icone.ico --add-data "public;public" abrir_sistema.py
if errorlevel 1 (
    echo.
    echo [ERRO] A geracao do executavel falhou. Veja as mensagens acima.
    pause
    exit /b 1
)

echo.
echo [3/3] Preparando a pasta dist...
if not exist dist\dados.db (
    if exist dados.db copy /Y dados.db dist\dados.db >nul
)
if not exist dist\backup mkdir dist\backup

echo.
echo ============================================================
echo  PRONTO! O executavel esta em:
echo      dist\SistemaPizzaria.exe
echo.
echo  Para entregar para a pizzaria, copie a pasta dist inteira
echo  (o .exe + dados.db). Na primeira abertura, se nao houver
echo  dados.db ao lado do .exe, ele cria um novo ja com o
echo  cardapio carregado.
echo.
echo  Se o Windows mostrar "O Windows protegeu o seu PC"
echo  (SmartScreen), clique em "Mais informacoes" e depois em
echo  "Executar assim mesmo". Isso acontece porque o programa
echo  nao tem assinatura digital paga, nao e virus.
echo ============================================================
pause
