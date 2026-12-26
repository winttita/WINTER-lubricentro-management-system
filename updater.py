"""
Sistema de actualizaciones automáticas vía GitHub Releases.

Flujo:
  1. check_for_update() compara la versión instalada con la última release.
  2. preparar_actualizacion() descarga el ZIP, lo verifica, lo descomprime en
     .updates/nuevo y deja .updates/estado.json con la fase "pendiente".
  3. La app se cierra. El launcher (build/actualizador.py) reemplaza los archivos,
     abre la versión nueva y, si no arranca, vuelve a la anterior.

Este módulo nunca toca los archivos instalados: hasta que el launcher hace el
cambio, un error o un corte de luz no afecta a la versión en uso.

Convención de versiones: semver (x.y.z), sin prefijo 'v'. GitHub usa 'v0.1.0'
pero se normaliza quitando la 'v' inicial.
"""
from __future__ import annotations

import os
import re
import sys
import shutil
import http.client
import urllib.request
import urllib.error
import json
import hashlib
import zipfile
from typing import Optional, Tuple

# --- Configuración ----------------------------------------------------------

# Repo GitHub en formato "usuario/repos". Se puede sobreescribir con la variable
# de entorno LUBRICENTRO_REPO para apuntar a otro fork/proyecto de pruebas.
GITHUB_REPO = os.environ.get("LUBRICENTRO_REPO", "winttita/WINTER-lubricentro-management-system")

# Versión actual de la aplicación. Se compara contra el tag de la última release.
APP_VERSION = "0.6.0"

# Nombre esperado del asset (el .exe) dentro de la release. Si se cambia, basta
# con editar esta constante. Se busca por substring (ej: "LubricentroWinter.exe"
# encontrará "LubricentroWinter.exe" y eventuales variantes "_portable.zip").
ASSET_NAME_HINT = "LubricentroWinter"

# Timeout de red para las peticiones a la API (segundos).
NETWORK_TIMEOUT = 10

# Carpeta de la instalación y carpeta de trabajo de las actualizaciones.
# Los nombres de abajo los comparte con build/actualizador.py.
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
UPDATE_DIR = os.path.join(ROOT_DIR, ".updates")
CARPETA_NUEVO = "nuevo"
ARCHIVO_ESTADO = "estado.json"
ARCHIVO_ERROR = "ultimo_error.txt"

LAUNCHER_NAME = "LubricentroWinter.exe"

# Sin estos archivos el paquete no sirve y no se intenta instalar.
ARCHIVOS_REQUERIDOS = (
    LAUNCHER_NAME,
    os.path.join("app", "app.py"),
    os.path.join("runtime", "pythonw.exe"),
)

# Máximo tamaño de descarga permitido: 500 MB. El paquete pesa unos 150 MB.
MAX_DOWNLOAD_BYTES = 500 * 1024 * 1024

# --- Excepciones -----------------------------------------------------------

class UpdateError(Exception):
    """Error de red o de parseo durante el checkeo de actualizaciones."""


# --- Utilidades de versión --------------------------------------------------

def _normalize_version(raw: str) -> Tuple[int, ...]:
    """
    Convierte un string de versión semver (con o sin 'v' inicial) en una tupla
    de enteros comparable. Ej: "v0.1.0" -> (0, 1, 0).

    Lanza UpdateError si el formato no es parseable.
    """
    if not raw:
        raise UpdateError("Versión vacía")
    cleaned = raw.strip().lstrip("vV")
    # Aceptamos solo dígitos y puntos. Versiones pre-release (0.1.0-rc1) se
    # truncan al componente pre-release, simplificando la comparación.
    match = re.search(r"(\d+(?:\.\d+)*)", cleaned)
    if not match:
        raise UpdateError(f"Formato de versión inválido: {raw!r}")
    parts = match.group(1).split(".")
    return tuple(int(p) for p in parts)


def compare_versions(current: str, latest: str) -> str:
    """
    Compara dos versiones semver y devuelve:
      - "newer" si latest > current
      - "equal" si son iguales
      - "older" si latest < current (e.g. un downgrade intencional desde una beta)
    """
    cur = _normalize_version(current)
    lat = _normalize_version(latest)
    # Rellenar con ceros para igualar longitud de tuplas.
    length = max(len(cur), len(lat))
    cur = cur + (0,) * (length - len(cur))
    lat = lat + (0,) * (length - len(lat))
    if lat > cur:
        return "newer"
    if lat == cur:
        return "equal"
    return "older"


def _verify_checksum(path: str, expected_sha256: str) -> bool:
    """Verifica SHA256 del archivo contra el hash esperado (hex lowercase)."""
    sha256 = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(64 * 1024), b""):
            sha256.update(chunk)
    return sha256.hexdigest().lower() == expected_sha256.lower()


def _verify_zip_integrity(zip_path: str) -> bool:
    """Verifica que un ZIP sea íntegro via CRC (testzip()) sin cargarlo en memoria.

    Devuelve True si el ZIP es válido; False si está corrupto o es ilegible.
    """
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            return zf.testzip() is None
    except (zipfile.BadZipFile, OSError, RuntimeError):
        return False


# --- API de GitHub Releases -------------------------------------------------

def get_latest_release() -> Optional[dict]:
    """
    Consulta la API de GitHub y devuelve el JSON de la última release publicada.

    Devuelve None si el repo no tiene ninguna release.
    Lanza UpdateError ante errores de red o de HTTP (404, 403, etc.).
    """
    url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "LubricentroWinter-Updater/1.0",
    }
    # Soporte opcional de token privado para repos privados (por env var).
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=NETWORK_TIMEOUT) as resp:
            if resp.status == 404:
                return None
            data = resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise UpdateError(f"GitHub devolvió HTTP {e.code}: {e.reason}")
    except (OSError, http.client.HTTPException) as e:
        raise UpdateError(f"No se pudo conectar a GitHub: {getattr(e, 'reason', e)}")
    except json.JSONDecodeError as e:
        raise UpdateError(f"Respuesta JSON inválida: {e}")

    try:
        return json.loads(data)
    except json.JSONDecodeError as e:
        raise UpdateError(f"Error parseando JSON de release: {e}")


def find_asset(release: dict, hint: str = ASSET_NAME_HINT) -> Optional[dict]:
    """
    Busca dentro de los assets de una release aquel cuyo nombre coincide
    exactamente con el hint + extensión esperada (.zip o .exe).
    Devuelve el asset (dict) o None si no hay coincidencia.

    Prioriza, en orden:
      1. Archivos .zip (paquete completo para el modo launcher/Python embebido).
      2. Archivos .exe (binario standalone, cuando se use PyInstaller).
    """
    assets = release.get("assets", []) or []
    if not assets:
        return None
    expected_zip = f"{hint}.zip"
    expected_exe = f"{hint}.exe"
    # 1. Match exacto .zip
    for a in assets:
        if a.get("name", "").lower() == expected_zip.lower():
            return a
    # 2. Match exacto .exe
    for a in assets:
        if a.get("name", "").lower() == expected_exe.lower():
            return a
    # 3. Fallback: .zip que contenga el hint (compatibilidad con releases
    #    viejas nombradas LubricentroWinter_v0.4.0.zip).
    hint_lower = hint.lower()
    for a in assets:
        name = a.get("name", "").lower()
        if name.endswith(".zip") and hint_lower in name:
            return a
    # 4. Fallback: .exe que contenga el hint
    for a in assets:
        name = a.get("name", "").lower()
        if name.endswith(".exe") and hint_lower in name:
            return a
    return None


# --- Descarga --------------------------------------------------------------

def download_asset(asset: dict, dest_dir: str = UPDATE_DIR,
                   progress_callback=None) -> str:
    """
    Descarga un asset a dest_dir y devuelve la ruta al archivo descargado.

    `progress_callback(downloaded_bytes, total_bytes)` se invoca periódicamente
    durante la descarga para reportar progreso (ej: para Streamlit).

    Valida:
    - URL presente
    - Nombre de archivo seguro (sin path traversal)
    - Límite de tamaño (MAX_DOWNLOAD_BYTES)
    - Limpieza de archivo parcial en caso de error
    """
    if not asset or "browser_download_url" not in asset:
        raise UpdateError("Asset inválido o sin URL de descarga")
    url = asset["browser_download_url"]
    os.makedirs(dest_dir, exist_ok=True)
    dest_path = os.path.join(dest_dir, "update.zip")
    part_path = dest_path + ".part"

    headers = {"User-Agent": "LubricentroWinter-Updater/1.0"}
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=NETWORK_TIMEOUT) as resp:
            # Verificar que la URL final sigue siendo HTTPS (no redirigió a HTTP)
            if not resp.geturl().startswith("https://"):
                raise UpdateError(f"Redirección a URL no segura: {resp.geturl()}")
            total = 0
            cl = resp.headers.get("Content-Length")
            if cl:
                try:
                    total = int(cl)
                except ValueError:
                    total = 0
            if total > MAX_DOWNLOAD_BYTES:
                raise UpdateError(f"Archivo demasiado grande ({total} bytes > {MAX_DOWNLOAD_BYTES})")
            downloaded = 0
            with open(part_path, "wb") as f:
                while True:
                    chunk = resp.read(64 * 1024)
                    if not chunk:
                        break
                    downloaded += len(chunk)
                    if downloaded > MAX_DOWNLOAD_BYTES:
                        raise UpdateError("Descarga excede tamaño máximo permitido")
                    f.write(chunk)
                    if progress_callback:
                        progress_callback(downloaded, total if total else None)
            if total and downloaded != total:
                raise UpdateError("La descarga se cortó antes de terminar. Probá de nuevo")
    except (OSError, http.client.HTTPException) as e:
        # URLError y los cortes de conexión a mitad de la descarga.
        if os.path.exists(part_path):
            try:
                os.unlink(part_path)
            except OSError:
                pass
        raise UpdateError(f"Error descargando la actualización: {getattr(e, 'reason', e)}")
    except Exception:
        if os.path.exists(part_path):
            try:
                os.unlink(part_path)
            except OSError:
                pass
        raise
    # Renombrar atómicamente al nombre final
    os.replace(part_path, dest_path)
    return dest_path


# --- Preparación ------------------------------------------------------------

def _extract_zip_safe(zip_path: str, dest_dir: str) -> None:
    """
    Extrae un ZIP validando cada entrada contra path traversal.
    Lanza UpdateError si detecta rutas inseguras.
    """
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            # Validar nombre: no absoluto, sin .., sin separadores de ruta maliciosos
            name = member.filename
            if os.path.isabs(name) or name.startswith("..") or ".." + os.sep in name:
                raise UpdateError(f"Entrada ZIP insegura (path traversal): {name}")
            # Normalizar y verificar que sigue dentro de dest_dir
            target_path = os.path.join(dest_dir, name)
            target_path = os.path.normpath(target_path)
            if not target_path.startswith(os.path.abspath(dest_dir) + os.sep) and target_path != os.path.abspath(dest_dir):
                raise UpdateError(f"Entrada ZIP escapa del directorio destino: {name}")
        # Todas las entradas son seguras, extraer
        zf.extractall(dest_dir)


def instalable() -> bool:
    """True si la app corre desde una instalación con launcher, que es quien
    aplica la actualización. Desde el código fuente no se puede."""
    return os.path.isfile(os.path.join(ROOT_DIR, LAUNCHER_NAME))


def ultimo_error() -> Optional[str]:
    """Motivo por el que falló la última instalación, o None."""
    try:
        with open(os.path.join(UPDATE_DIR, ARCHIVO_ERROR), encoding="utf-8") as f:
            return f.read().strip() or None
    except OSError:
        return None


def clear_update_dir() -> None:
    """Borra lo que haya quedado de intentos anteriores."""
    shutil.rmtree(UPDATE_DIR, ignore_errors=True)


def preparar_actualizacion(asset: dict, version: str, progress_callback=None,
                           etapa_callback=None) -> None:
    """Descarga y deja lista una actualización para que la instale el launcher.

    `etapa_callback(texto)` informa el paso en curso. Lanza UpdateError si algo
    falla; en ese caso no queda nada pendiente.
    """
    avisar = etapa_callback or (lambda texto: None)
    if not instalable():
        raise UpdateError("Esta copia no se puede actualizar sola")
    os.makedirs(UPDATE_DIR, exist_ok=True)
    estado = os.path.join(UPDATE_DIR, ARCHIVO_ESTADO)
    nuevo = os.path.join(UPDATE_DIR, CARPETA_NUEVO)
    try:
        for ruta in (estado, os.path.join(UPDATE_DIR, ARCHIVO_ERROR)):
            if os.path.exists(ruta):
                os.remove(ruta)
        if os.path.isdir(nuevo):
            shutil.rmtree(nuevo)

        avisar("Descargando la actualización...")
        zip_path = download_asset(asset, UPDATE_DIR, progress_callback)

        avisar("Verificando la descarga...")
        algoritmo, _, esperado = (asset.get("digest") or "").partition(":")
        if algoritmo == "sha256" and not _verify_checksum(zip_path, esperado):
            raise UpdateError("La descarga no coincide con el archivo publicado. Probá de nuevo")
        if not _verify_zip_integrity(zip_path):
            raise UpdateError("El archivo descargado está dañado. Probá de nuevo")

        avisar("Descomprimiendo. Puede tardar un minuto...")
        _extract_zip_safe(zip_path, nuevo)
        faltan = [r for r in ARCHIVOS_REQUERIDOS if not os.path.isfile(os.path.join(nuevo, r))]
        if faltan:
            raise UpdateError(f"El paquete está incompleto: falta {', '.join(faltan)}")
        os.remove(zip_path)

        # Se escribe al final: recién ahora hay algo para instalar.
        with open(estado + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"fase": "pendiente", "version": version, "intentos": 0}, f)
        os.replace(estado + ".tmp", estado)
    except OSError as e:
        shutil.rmtree(nuevo, ignore_errors=True)
        raise UpdateError(f"No se pudo guardar la actualización: {e}")
    except UpdateError:
        shutil.rmtree(nuevo, ignore_errors=True)
        raise


# --- Orquestación ----------------------------------------------------------

def check_for_update(current_version: str = APP_VERSION) -> Optional[dict]:
    """
    Chequea si hay una actualización disponible.

    Devuelve un dict con la info de la release si hay versión más nueva, o None
    si la actual está al día. Lanza UpdateError ante errores de red.
    """
    release = get_latest_release()
    if release is None:
        return None
    latest_tag = release.get("tag_name", "")
    status = compare_versions(current_version, latest_tag)
    if status == "newer":
        return {
            "current_version": current_version,
            "latest_version": latest_tag.lstrip("vV"),
            "release_notes": (release.get("body") or "").strip(),
            "release_url": release.get("html_url", ""),
            "assets": release.get("assets", []),
        }
    return None


# --- Entry-point CLI --------------------------------------------------------

def _main() -> int:
    """Permite ejecutar `python updater.py` desde la terminal para checkear."""
    print(f"Versión actual: {APP_VERSION}")
    print(f"Repo configurado: {GITHUB_REPO}")
    print("Consultando GitHub...")
    try:
        update = check_for_update()
    except UpdateError as e:
        print(f"Error: {e}")
        return 1
    if update is None:
        print("Estás usando la última versión.")
        return 0
    print(f"Actualización disponible: {update['latest_version']}")
    print(f"Notas:\n{update['release_notes']}")
    print(f"URL: {update['release_url']}")
    asset = find_asset({"assets": update["assets"]})
    if asset:
        print(f"Asset encontrado: {asset['name']} ({asset['size']} bytes)")
        try:
            preparar_actualizacion(asset, update["latest_version"], etapa_callback=print)
        except UpdateError as e:
            print(f"Error: {e}")
            return 1
        print("Cerrá la aplicación para instalar la actualización.")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
