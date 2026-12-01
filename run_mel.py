#!/usr/bin/env python3
"""
Launcher principal da Mel - Inicializa todos os componentes.
"""
import sys
import os
import subprocess
import threading
import time
import signal
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

processes = []

def start_ui_server():
    """Inicia servidor HTTP para UI."""
    os.chdir(ROOT / "src" / "ui")
    proc = subprocess.Popen([sys.executable, "server.py"])
    processes.append(("UI Server", proc))
    print("[Launcher] UI Server iniciado em http://localhost:8080")

def start_avatar():
    """Inicia avatar Tkinter."""
    os.chdir(ROOT)
    proc = subprocess.Popen([sys.executable, "-m", "src.avatar.janela"])
    processes.append(("Avatar", proc))
    print("[Launcher] Avatar iniciado")

def run_demo():
    """Executa demo de integração."""
    os.chdir(ROOT)
    result = subprocess.run([sys.executable, "-m", "src.main", "--demo", "todos"], 
                          capture_output=True, text=True)
    print(result.stdout)
    if result.stderr:
        print(result.stderr, file=sys.stderr)
    return result.returncode

def run_chat():
    """Executa modo chat interativo."""
    os.chdir(ROOT)
    proc = subprocess.Popen([sys.executable, "-m", "src.main", "--chat"])
    processes.append(("Chat", proc))
    proc.wait()

def cleanup():
    """Encerra todos os processos."""
    print("\n[Launcher] Encerrando processos...")
    for name, proc in processes:
        try:
            proc.terminate()
            proc.wait(timeout=3)
            print(f"[Launcher] {name} encerrado")
        except subprocess.TimeoutExpired:
            proc.kill()
            print(f"[Launcher] {name} forçado a encerrar")
        except Exception as e:
            print(f"[Launcher] Erro ao encerrar {name}: {e}")

def signal_handler(sig, frame):
    cleanup()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Mel - Assistente Virtual")
    parser.add_argument("--ui", action="store_true", help="Iniciar apenas servidor UI")
    parser.add_argument("--avatar", action="store_true", help="Iniciar apenas avatar")
    parser.add_argument("--demo", action="store_true", help="Executar demo de integração")
    parser.add_argument("--chat", action="store_true", help="Executar modo chat")
    parser.add_argument("--all", action="store_true", help="Iniciar tudo (UI + Avatar)")
    args = parser.parse_args()
    
    if args.demo:
        return run_demo()
    
    if args.chat:
        return run_chat()
    
    if args.ui:
        start_ui_server()
    elif args.avatar:
        start_avatar()
    elif args.all:
        start_ui_server()
        time.sleep(1)
        start_avatar()
    else:
        # Default: demo
        return run_demo()
    
    # Mantém rodando
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        cleanup()

if __name__ == "__main__":
    sys.exit(main())
