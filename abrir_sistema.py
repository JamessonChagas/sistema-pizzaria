#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Abre o Sistema de Pizzaria numa janela própria de aplicativo.

É o ponto de entrada do executável (SistemaPizzaria.exe, gerado com
PyInstaller — ver gerar-executavel.bat) e também pode ser rodado pelo
código:  python abrir_sistema.py

O que ele faz:
  1. Sobe o servidor local (o mesmo servidor.py) em segundo plano.
  2. Abre a interface numa janela própria, sem barra de endereço, usando o
     Microsoft Edge (ou Chrome) em modo aplicativo. Por dentro continua
     sendo o mesmo sistema; a impressão de comanda/recibo funciona igual.
  3. Ao fechar a janela, encerra o servidor de forma limpa.
  4. Enquanto aberto, o celular/outro PC da mesma rede acessa pelo IP do
     computador, ex.: http://192.168.0.10:8765

Se o sistema já estiver aberto, reaproveita o servidor que já roda e só
abre outra janela (fechar essa janela não derruba o sistema).

Uso avançado:  python abrir_sistema.py --servidor
  Sobe só o servidor, sem janela (igual ao iniciar.bat).
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

import servidor

PORTA_PADRAO = servidor.PORT
TITULO = "Sistema de Pizzaria"


def _avisar(mensagem):
    """Mostra um aviso mesmo sem console (executável --windowed)."""
    print(mensagem)
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, mensagem, TITULO, 0x40)
        except Exception:
            pass


def _sistema_ja_rodando(porta):
    """True se já existe um Sistema de Pizzaria respondendo nessa porta."""
    try:
        with urllib.request.urlopen(
                f"http://127.0.0.1:{porta}/api/config", timeout=1) as resp:
            dados = json.loads(resp.read().decode("utf-8"))
        return isinstance(dados, dict) and "nome_loja" in dados
    except Exception:
        return False


def _subir_servidor():
    """Sobe o servidor. Retorna (servidor_ou_None, porta, somos_o_dono).

    Se o sistema já estiver rodando, devolve (None, porta, False): a janela
    abre no servidor existente e fechá-la não encerra nada.
    Se a porta padrão estiver ocupada por outro programa, tenta as seguintes.
    """
    if _sistema_ja_rodando(PORTA_PADRAO):
        return None, PORTA_PADRAO, False
    ultimo_erro = None
    for porta in range(PORTA_PADRAO, PORTA_PADRAO + 10):
        try:
            srv = servidor.criar_servidor(porta)
        except OSError as e:  # porta ocupada por outro programa
            ultimo_erro = e
            continue
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        for _ in range(50):  # espera responder (até ~5s)
            if _sistema_ja_rodando(porta):
                return srv, porta, True
            time.sleep(0.1)
        return srv, porta, True
    raise RuntimeError(
        f"Não consegui abrir nenhuma porta de {PORTA_PADRAO} a "
        f"{PORTA_PADRAO + 9}. Último erro: {ultimo_erro}")


def _achar_navegador():
    """Procura Edge/Chrome/Chromium para abrir a janela do aplicativo."""
    candidatos = []
    if sys.platform.startswith("win"):
        for base in (os.environ.get("ProgramFiles(x86)", ""),
                     os.environ.get("ProgramFiles", ""),
                     os.environ.get("LocalAppData", "")):
            if base:
                candidatos += [
                    os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"),
                    os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"),
                ]
    for nome in ("msedge", "microsoft-edge", "google-chrome", "chrome", "chromium"):
        achado = shutil.which(nome)
        if achado:
            candidatos.append(achado)
    for caminho in candidatos:
        if caminho and os.path.isfile(caminho):
            return caminho
    return None


def _pasta_perfil_janela():
    """Perfil isolado da janela do aplicativo (não mistura com o navegador
    pessoal e garante que fechar a janela encerra o processo dela)."""
    if sys.platform.startswith("win"):
        base = os.environ.get("LocalAppData") or servidor.BASE
    else:
        base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    perfil = os.path.join(base, "SistemaPizzaria", "perfil-janela")
    os.makedirs(perfil, exist_ok=True)
    return perfil


def _abrir_janela(porta):
    """Abre a janela própria e espera ela fechar. Retorna True se abriu."""
    url = f"http://127.0.0.1:{porta}/"
    navegador = _achar_navegador()
    if not navegador:
        return False
    proc = subprocess.Popen([
        navegador,
        f"--app={url}",
        f"--user-data-dir={_pasta_perfil_janela()}",
        "--no-first-run",
        "--no-default-browser-check",
        "--window-size=1280,860",
    ])
    proc.wait()  # só volta quando a janela do aplicativo fecha
    return True


def main():
    somente_servidor = "--servidor" in sys.argv[1:]
    srv, porta, dono = _subir_servidor()
    try:
        if somente_servidor:
            print(f"{TITULO} rodando em http://localhost:{porta}  (Ctrl+C para parar)")
            try:
                while True:
                    time.sleep(3600)
            except KeyboardInterrupt:
                print("\nEncerrado.")
            return
        if not _abrir_janela(porta):
            # Sem Edge/Chrome: abre no navegador padrão e mantém o servidor
            # ligado até o usuário encerrar o programa.
            webbrowser.open(f"http://127.0.0.1:{porta}/")
            _avisar("Não encontrei o Microsoft Edge nem o Chrome para abrir a "
                    "janela do aplicativo, então abri o sistema no navegador "
                    "padrão. O sistema continua ligado enquanto este programa "
                    "estiver aberto; feche-o para encerrar.")
            try:
                while True:
                    time.sleep(3600)
            except KeyboardInterrupt:
                pass
    finally:
        if dono and srv is not None:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        # No executável sem console, o erro precisa aparecer de algum jeito:
        # janela de aviso + arquivo erro.log ao lado do programa.
        try:
            with open(os.path.join(servidor.BASE, "erro.log"), "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {e!r}\n")
        except Exception:
            pass
        _avisar(f"O {TITULO} não conseguiu abrir.\n\nMotivo: {e}\n\n"
                "Se continuar acontecendo, envie o arquivo erro.log que fica "
                "na pasta do sistema.")
        sys.exit(1)
