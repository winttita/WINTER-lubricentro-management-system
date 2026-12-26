"""
Prueba de punta a punta de la actualización, con procesos reales.

Uso: python build/probar_actualizacion.py <LubricentroWinter.exe> <carpeta runtime>

Arma una instalación en una carpeta temporal, abre el launcher, prepara una
versión nueva como lo hace la app, la cierra y espera a que se actualice sola.
Después repite con una versión que no arranca y comprueba que vuelve la anterior.

En Linux el .exe puede ser un script que ejecute launcher.py con LUBRICENTRO_ROOT.
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PUERTO = 8599
ESPERA = 240


def armar_paquete(destino, exe, runtime, version):
    """Misma distribución de archivos que el paquete de la release."""
    (destino / "app").mkdir(parents=True)
    shutil.copy(exe, destino / "LubricentroWinter.exe")
    shutil.copytree(runtime, destino / "runtime", symlinks=True)
    shutil.copytree(REPO / "pages", destino / "app" / "pages")
    for nombre in ("app.py", "database.py"):
        shutil.copy(REPO / nombre, destino / "app")
    for nombre in ("errores.py", "style.py", "tickets.py", "fechas.py", "sesion.py", "lista_precios_pdf.py",
                   "centro_automotor.png", "requirements.txt"):
        shutil.copy(REPO / nombre, destino)
    codigo = (REPO / "updater.py").read_text(encoding="utf-8")
    codigo = re.sub(r'APP_VERSION = "[^"]+"', f'APP_VERSION = "{version}"', codigo)
    (destino / "updater.py").write_text(codigo, encoding="utf-8")


def comprimir(carpeta, zip_path):
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as zf:
        for ruta in carpeta.rglob("*"):
            if ruta.is_file():
                zf.write(ruta, ruta.relative_to(carpeta))


def responde():
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PUERTO}/_stcore/health", timeout=2) as r:
            return r.status == 200
    except OSError:
        return False


def esperar(condicion, que):
    limite = time.monotonic() + ESPERA
    while not condicion():
        if time.monotonic() > limite:
            raise SystemExit(f"FALLA: no pasó a tiempo: {que}")
        time.sleep(0.5)
    print(f"OK    {que}", flush=True)


def version_instalada(root):
    return re.search(r'APP_VERSION = "([^"]+)"', (root / "updater.py").read_text(encoding="utf-8")).group(1)


def preparar_y_cerrar(root, zip_path, version, python):
    """Lo mismo que hace la app al apretar el botón, salvo bajar el ZIP de internet."""
    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    codigo = f"""
import shutil, updater
updater.download_asset = lambda asset, carpeta, progreso=None: shutil.copy({str(zip_path)!r}, carpeta + "/update.zip")
updater.preparar_actualizacion({{"digest": "sha256:{digest}"}}, {version!r}, etapa_callback=print)
"""
    subprocess.run([python, "-c", codigo], cwd=root, check=True)
    if sys.platform != "win32":  # el ZIP no conserva el permiso de ejecución
        nuevo = root / ".updates" / "nuevo"
        for ruta in (nuevo / "LubricentroWinter.exe", *(nuevo / "runtime").glob("python*")):
            ruta.chmod(0o755)
    cerrar_app()


def cerrar_app():
    if sys.platform == "win32":
        salida = subprocess.run(["netstat", "-ano", "-p", "tcp"], capture_output=True, text=True).stdout
        pids = {li.split()[-1] for li in salida.splitlines() if f"127.0.0.1:{PUERTO} " in li and "LISTENING" in li}
        for pid in pids:
            subprocess.run(["taskkill", "/F", "/PID", pid], check=True)
    else:
        subprocess.run(["pkill", "-f", f"server.port {PUERTO}"], check=True)


def main():
    exe, runtime = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    base = Path(tempfile.mkdtemp(prefix="lubricentro ñ "))
    root = base / "Lubricentro Winter"
    # Datos y navegador aparte: nunca se toca nada real.
    datos = str(base / "datos")
    os.environ.update(APPDATA=datos, XDG_DATA_HOME=datos, LUBRICENTRO_PORT=str(PUERTO),
                      LUBRICENTRO_ROOT=str(root), BROWSER="true",
                      LUBRICENTRO_SIN_ENVIO="1")
    python = str(root / "runtime" / "python.exe")

    print("Armando los paquetes...", flush=True)
    armar_paquete(root, exe, runtime, "1.0.0")
    (root / "comprobantes").mkdir()
    (root / "comprobantes" / "ticket.txt").write_text("del local")
    nueva, rota = base / "nueva", base / "rota"
    armar_paquete(nueva, exe, runtime, "2.0.0")
    comprimir(nueva, base / "nueva.zip")
    armar_paquete(rota, exe, runtime, "3.0.0")
    paquete_roto = next((rota / "runtime").rglob("site-packages/streamlit/__init__.py"))
    paquete_roto.write_text("raise ImportError('versión rota a propósito')", encoding="utf-8")
    comprimir(rota, base / "rota.zip")

    estado = root / ".updates" / "estado.json"
    try:
        subprocess.Popen([str(root / "LubricentroWinter.exe")], cwd=root)
        esperar(responde, "la versión 1.0.0 abre")

        segundo = subprocess.run([str(root / "LubricentroWinter.exe")], cwd=root, timeout=60)
        assert segundo.returncode == 0
        print("OK    abrirlo dos veces no molesta", flush=True)

        inicio = time.monotonic()
        preparar_y_cerrar(root, base / "nueva.zip", "2.0.0", python)
        esperar(lambda: version_instalada(root) == "2.0.0" and not estado.exists() and responde(),
                "se actualizó sola a la 2.0.0 y volvió a abrir")
        print(f"      tardó {time.monotonic() - inicio:.0f} segundos", flush=True)
        assert (root / "comprobantes" / "ticket.txt").read_text() == "del local"

        preparar_y_cerrar(root, base / "rota.zip", "3.0.0", python)
        error = root / ".updates" / "ultimo_error.txt"
        esperar(lambda: error.exists() and version_instalada(root) == "2.0.0" and responde(),
                "la 3.0.0 no arranca y vuelve la 2.0.0")
        print("Todo bien.")
    finally:
        for registro in sorted((root / "_logs").glob("*.log")):
            print(f"--- {registro.name}\n{registro.read_text(encoding='utf-8', errors='replace')}")
        try:
            cerrar_app()
        except subprocess.CalledProcessError:
            pass


if __name__ == "__main__":
    main()
