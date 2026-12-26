"""
Registro de errores del sistema y envio opcional para verlos a distancia.

Los errores no controlados de cualquier pantalla se guardan en `errores.jsonl`,
junto a la base de datos. Si hay un destino configurado (ENVIO_URL y
ENVIO_CLAVE) y la app corre desde el paquete instalado, tambien se envian. Sin
internet quedan en `errores_pendientes.jsonl` y se envian en el proximo evento.

Nunca se guardan ni se envian datos del negocio: solo el tipo de error, la
version, la fecha y las lineas de codigo por las que paso. El mensaje de la
excepcion se omite porque puede contener nombres de clientes o importes.
"""
from __future__ import annotations

import json
import logging
import os
import sqlite3
import threading
import time
import traceback
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone

import database as db
import updater
from updater import APP_VERSION

# Destino del envio (API REST de Supabase). Vacios: solo registro local.
# La clave es publica por diseno: con ella la tabla solo permite insertar.
ENVIO_URL = "https://rosvohxdzktukgeblfqf.supabase.co/rest/v1/eventos"
ENVIO_CLAVE = "sb_publishable_LgfV2kFG9Nh54XJPZJh4LA_tGHXLBPV"

RAIZ = os.path.dirname(os.path.abspath(__file__))
SEGUNDOS_ENTRE_REPETIDOS = 600
MAX_EVENTOS = 500
TIMEOUT_ENVIO = 10

_lock = threading.Lock()
_ultimos: dict[str, float] = {}
_activado = False


def _ruta(nombre: str) -> str:
    return os.path.join(os.path.dirname(os.path.abspath(db.DB_NAME)), nombre)


def _leer(nombre: str) -> list[dict]:
    try:
        with open(_ruta(nombre), encoding="utf-8") as f:
            lineas = f.readlines()
    except OSError:
        return []
    eventos = []
    for linea in lineas:
        try:
            eventos.append(json.loads(linea))
        except ValueError:
            continue  # linea a medio escribir por un corte de luz
    return eventos


def _escribir(nombre: str, eventos: list[dict]) -> None:
    ruta = _ruta(nombre)
    with open(ruta + ".tmp", "w", encoding="utf-8") as f:
        for evento in eventos[-MAX_EVENTOS:]:
            f.write(json.dumps(evento, ensure_ascii=False) + "\n")
    os.replace(ruta + ".tmp", ruta)


def _envio_activo() -> bool:
    """Solo envia la app instalada, no las copias de desarrollo ni los tests."""
    return bool(
        ENVIO_URL and ENVIO_CLAVE
        and not os.environ.get("LUBRICENTRO_SIN_ENVIO")
        and os.path.exists(os.path.join(RAIZ, "LubricentroWinter.exe"))
    )


def _evento(tipo: str, error: str = "", detalle: str = "", traza: str = "") -> dict:
    return {
        "id": str(uuid.uuid4()),
        "fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tipo": tipo,
        "version": APP_VERSION,
        "error": error,
        "detalle": detalle,
        "traza": traza,
    }


def _describir(ex: BaseException) -> dict:
    propios = []
    for cuadro in traceback.extract_tb(ex.__traceback__):
        ruta = os.path.abspath(cuadro.filename)
        if ruta.startswith(RAIZ + os.sep) and "site-packages" not in ruta:
            relativa = os.path.relpath(ruta, RAIZ).replace(os.sep, "/")
            propios.append(f"{relativa}:{cuadro.lineno} en {cuadro.name}")
    # Estos mensajes solo nombran tablas y columnas, o el paso de la
    # actualizacion que fallo.
    seguro = isinstance(ex, (sqlite3.OperationalError, sqlite3.IntegrityError,
                             updater.UpdateError))
    return _evento("error", type(ex).__name__, str(ex)[:300] if seguro else "",
                   "\n".join(propios)[-4000:])


def registrar(ex: BaseException) -> None:
    """Guarda el error y dispara el envio. Nunca interrumpe a la app."""
    try:
        evento = _describir(ex)
        firma = evento["error"] + evento["traza"]
        with _lock:
            ahora = time.monotonic()
            # Streamlit reejecuta la pantalla en cada clic y repite el error.
            if ahora - _ultimos.get(firma, float("-inf")) < SEGUNDOS_ENTRE_REPETIDOS:
                return
            _ultimos[firma] = ahora
            _escribir("errores.jsonl", _leer("errores.jsonl") + [evento])
        _encolar(evento)
    except Exception:
        pass


def _encolar(evento: dict) -> None:
    if not _envio_activo():
        return
    with _lock:
        _escribir("errores_pendientes.jsonl", _leer("errores_pendientes.jsonl") + [evento])
    threading.Thread(target=enviar_pendientes, daemon=True).start()


def _enviar(evento: dict) -> bool:
    """Devuelve True si el evento ya no debe reintentarse."""
    pedido = urllib.request.Request(
        ENVIO_URL,
        data=json.dumps(evento).encode("utf-8"),
        headers={
            "apikey": ENVIO_CLAVE,
            "Content-Type": "application/json",
            "Prefer": "return=minimal",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(pedido, timeout=TIMEOUT_ENVIO):
            return True
    except urllib.error.HTTPError as e:
        # 409: ya habia llegado en un intento anterior. 400: la tabla no lo
        # acepta y reintentarlo trabaria los siguientes.
        return e.code in (400, 409)
    except OSError:
        return False


def enviar_pendientes() -> None:
    """Envia la cola en orden y conserva lo que no se pudo enviar."""
    try:
        with _lock:
            pendientes = _leer("errores_pendientes.jsonl")
            while pendientes and _enviar(pendientes[0]):
                pendientes.pop(0)
                _escribir("errores_pendientes.jsonl", pendientes)
    except Exception:
        pass


class _Captura(logging.Handler):
    """Recibe los errores no controlados que Streamlit informa en su log."""

    def emit(self, record: logging.LogRecord) -> None:
        if record.exc_info and record.exc_info[1]:
            registrar(record.exc_info[1])


def activar() -> None:
    """Conecta el registro una vez por proceso e informa la version en uso."""
    global _activado
    with _lock:
        if _activado:
            return
        _activado = True
    logging.getLogger("streamlit.error_util").addHandler(_Captura(logging.WARNING))
    try:
        # Si la ultima actualizacion no se instalo, el motivo viaja aca.
        _encolar(_evento("inicio", detalle=(updater.ultimo_error() or "")[:300]))
    except Exception:
        pass
