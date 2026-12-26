"""
Launcher de Lubricentro Winter.

Este script se compila a un .exe pequeño con PyInstaller:
    pyinstaller --onefile --windowed --uac-admin --name LubricentroWinter launcher.py

El .exe se distribuye junto a una carpeta `runtime/` con Python embebido y las
dependencias. El launcher:
  1. Si el sistema ya está abierto, solo abre el navegador.
  2. Si hay una actualización lista, la instala y abre el launcher nuevo.
  3. Arranca Streamlit y espera. Cuando la app se cierra para actualizarse,
     instala la actualización sin que haya que volver a abrir nada.
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser

from actualizador import Actualizador

# --- Rutas base ------------------------------------------------------------

# Compilado con PyInstaller, el .exe está en la carpeta de la instalación. Sin
# compilar (pruebas en Linux) se indica con LUBRICENTRO_ROOT.
if getattr(sys, "frozen", False):
    ROOT = os.path.dirname(sys.executable)
else:
    ROOT = os.environ.get("LUBRICENTRO_ROOT") or os.path.dirname(os.path.abspath(__file__))

LAUNCHER_NAME = "LubricentroWinter.exe"
RUNTIME_DIR = os.path.join(ROOT, "runtime")
PYTHON_EXE = os.path.join(RUNTIME_DIR, "pythonw.exe")
APP_ENTRY = os.path.join(ROOT, "app", "app.py")
REQUIREMENTS = os.path.join(ROOT, "requirements.txt")
LOG_DIR = os.path.join(ROOT, "_logs")
INSTANCE_LOCK = os.path.join(LOG_DIR, "launcher.lock")

# Puerto de Streamlit (override con env LUBRICENTRO_PORT)
STREAMLIT_PORT = int(os.environ.get("LUBRICENTRO_PORT", "8501"))
# Solo se aceptan conexiones de la propia PC. Sin esto, Streamlit escucha en
# todas las interfaces y cualquier equipo de la red puede abrir la app.
STREAMLIT_ADDRESS = "127.0.0.1"
# El primer arranque después de instalar es lento: el antivirus revisa todo.
START_TIMEOUT = 180


def log(msg: str) -> None:
    """Escribe un log en _logs/launcher.log del directorio raíz."""
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        with open(os.path.join(LOG_DIR, "launcher.log"), "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")
    except OSError:
        pass


def mostrar_error(mensaje: str) -> None:
    """El launcher no tiene ventana: sin este aviso, una falla no se ve."""
    log(f"ERROR: {mensaje}")
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, mensaje, "Lubricentro Winter", 0x10)


# --- Instancia única -------------------------------------------------------

def tomar_instancia():
    """Devuelve el archivo bloqueado, o None si ya hay otro launcher abierto.
    El bloqueo se libera al cerrar el archivo o si el proceso termina."""
    os.makedirs(LOG_DIR, exist_ok=True)
    archivo = open(INSTANCE_LOCK, "a+")
    try:
        if sys.platform == "win32":
            import msvcrt
            archivo.seek(0)
            msvcrt.locking(archivo.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(archivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return archivo
    except OSError:
        archivo.close()
        return None


def abrir_launcher_instalado(instancia) -> None:
    """Abre el .exe que quedó instalado y cede el lugar."""
    instancia.close()
    # Sin esta variable, el .exe nuevo reutilizaría los archivos temporales del
    # actual, que se borran cuando este proceso termina.
    env = {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}
    subprocess.Popen([os.path.join(ROOT, LAUNCHER_NAME)], cwd=ROOT, env=env)


# --- Streamlit -------------------------------------------------------------

def responde(puerto: int = STREAMLIT_PORT) -> bool:
    """True si la app está andando en ese puerto."""
    try:
        # Sin proxy: es una conexión a la propia PC.
        abrir = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
        with abrir(f"http://{STREAMLIT_ADDRESS}:{puerto}/_stcore/health", timeout=2) as r:
            return r.status == 200
    except (OSError, ValueError):
        return False


def esperar_respuesta(proc=None, timeout: float = START_TIMEOUT) -> bool:
    """Espera a que la app responda. Corta antes si el proceso termina."""
    limite = time.monotonic() + timeout
    while time.monotonic() < limite:
        if responde():
            return True
        if proc is not None and proc.poll() is not None:
            return False
        time.sleep(0.3)
    return False


def puerto_ocupado() -> bool:
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex((STREAMLIT_ADDRESS, STREAMLIT_PORT)) == 0


def abrir_navegador() -> None:
    webbrowser.open(f"http://{STREAMLIT_ADDRESS}:{STREAMLIT_PORT}")


def dependencias_faltantes() -> list[str]:
    """Busca las dependencias en el Python de la instalación, que es el que las usa."""
    paquetes = os.path.join(RUNTIME_DIR, "Lib", "site-packages")
    return [n for n in ("streamlit", "pandas", "fpdf", "win32")
            if not os.path.isdir(os.path.join(paquetes, n))]


def instalar_dependencias() -> None:
    """Repara una instalación incompleta. Normalmente no hace nada."""
    faltan = dependencias_faltantes()
    if not faltan or not os.path.exists(REQUIREMENTS):
        return
    log(f"Dependencias faltantes: {', '.join(faltan)}. Instalando desde requirements.txt...")
    try:
        subprocess.run([PYTHON_EXE, "-m", "pip", "install", "--no-input", "-r", REQUIREMENTS],
                       cwd=ROOT, check=False, timeout=300,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        log(f"pip install falló: {e}")


def iniciar_streamlit():
    cmd = [PYTHON_EXE, "-X", "utf8", "-m", "streamlit", "run", APP_ENTRY,
           "--server.headless=true", "--browser.gatherUsageStats=false",
           "--server.fileWatcherType=none", "--client.toolbarMode=minimal",
           "--server.address", STREAMLIT_ADDRESS,
           "--server.port", str(STREAMLIT_PORT)]
    log("Iniciando: " + " ".join(cmd))
    with open(os.path.join(LOG_DIR, "streamlit.log"), "w", encoding="utf-8") as salida:
        return subprocess.Popen(cmd, cwd=ROOT, stdin=subprocess.DEVNULL,
                                stdout=salida, stderr=subprocess.STDOUT)


# --- Main ------------------------------------------------------------------

def main() -> int:
    log("=== Lubricentro Winter launcher ===")

    instancia = tomar_instancia()
    if instancia is None:
        log("Ya hay un launcher abierto. Se espera a que la app responda.")
        if esperar_respuesta():
            abrir_navegador()
            return 0
        mostrar_error("El sistema ya se está abriendo pero no responde. Reiniciá la PC y probá de nuevo.")
        return 1
    if responde():
        # La app siguió andando aunque se cerró su launcher.
        log("La app ya está abierta.")
        abrir_navegador()
        return 0

    act = Actualizador(ROOT, LAUNCHER_NAME, log)
    if act.aplicar():
        abrir_launcher_instalado(instancia)
        return 0
    act.limpiar()

    if not os.path.exists(PYTHON_EXE) or not os.path.exists(APP_ENTRY):
        mostrar_error("Faltan archivos del sistema. Volvé a copiar la carpeta completa de LubricentroWinter.")
        return 1
    if puerto_ocupado():
        mostrar_error(f"Otro programa está usando el puerto {STREAMLIT_PORT}. Reiniciá la PC y probá de nuevo.")
        return 1
    instalar_dependencias()

    proc = iniciar_streamlit()
    if not esperar_respuesta(proc):
        if act.fase() == "probando":
            proc.kill()
            proc.wait()
            act.rechazar()
            abrir_launcher_instalado(instancia)
            return 1
        if proc.poll() is not None:
            mostrar_error("El sistema no pudo abrirse. El detalle está en _logs\\streamlit.log.")
            return 1
        log(f"La app no respondió en {START_TIMEOUT} segundos. Se sigue esperando.")
    act.confirmar()
    abrir_navegador()

    codigo = proc.wait()
    log(f"La app terminó con código {codigo}.")
    if act.aplicar():
        abrir_launcher_instalado(instancia)
    elif act.fase() is None and os.path.exists(os.path.join(act.dir, "ultimo_error.txt")) and codigo == 0:
        # No se pudo instalar: se vuelve a abrir la versión de siempre.
        abrir_launcher_instalado(instancia)
    return codigo


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        import traceback
        log(traceback.format_exc())
        mostrar_error(f"No se pudo abrir el sistema: {e}")
        sys.exit(1)
