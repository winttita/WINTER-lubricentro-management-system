"""Registro y envio de errores: que llegue lo necesario y nada del negocio."""
import json
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from streamlit.testing.v1 import AppTest

import database as db
import errores


@pytest.fixture(autouse=True)
def entorno(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_NAME", str(tmp_path / "lubricentro.db"))
    monkeypatch.setattr(errores, "_ultimos", {})
    return tmp_path


@pytest.fixture
def servidor(monkeypatch):
    recibidos, estado = [], {"codigo": 201}

    class Manejador(BaseHTTPRequestHandler):
        def do_POST(self):
            cuerpo = self.rfile.read(int(self.headers["Content-Length"]))
            if estado["codigo"] == 201:
                recibidos.append(json.loads(cuerpo))
            self.send_response(estado["codigo"])
            self.end_headers()

        def log_message(self, *args):
            pass

    http = HTTPServer(("127.0.0.1", 0), Manejador)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    monkeypatch.setattr(errores, "ENVIO_URL", f"http://127.0.0.1:{http.server_port}/eventos")
    monkeypatch.setattr(errores, "ENVIO_CLAVE", "clave")
    monkeypatch.setattr(errores, "_envio_activo", lambda: True)
    # Sin hilos: el test decide cuando se envia.
    monkeypatch.setattr(errores.threading.Thread, "start", lambda self: None)
    yield recibidos, estado
    http.shutdown()


def _lanzar(ex):
    try:
        raise ex
    except Exception as e:
        errores.registrar(e)


def test_pantalla_que_falla_queda_registrada(monkeypatch):
    def falla():
        raise KeyError("Juan Perez debe 15000")

    monkeypatch.setattr(db, "get_clientes_con_deuda", falla)
    at = AppTest.from_file("../pages/2_Cuenta_Corriente.py", default_timeout=30)
    at.session_state["logged_in"] = True
    at.run()
    assert at.exception
    [evento] = errores._leer("errores.jsonl")
    assert evento["error"] == "KeyError"
    assert "pages/2_Cuenta_Corriente.py:" in evento["traza"]
    assert "Juan Perez" not in json.dumps(evento)


def test_error_de_base_conserva_el_mensaje():
    _lanzar(sqlite3.OperationalError("no such column: cobrado"))
    assert errores._leer("errores.jsonl")[0]["detalle"] == "no such column: cobrado"


def test_falla_de_actualizacion_conserva_el_motivo():
    _lanzar(errores.updater.UpdateError("La descarga se corto"))
    assert errores._leer("errores.jsonl")[0]["detalle"] == "La descarga se corto"


def test_error_repetido_se_registra_una_vez():
    for _ in range(3):
        _lanzar(ValueError("x"))
    assert len(errores._leer("errores.jsonl")) == 1


def test_sin_conexion_queda_pendiente_y_se_envia_despues(servidor):
    recibidos, estado = servidor
    estado["codigo"] = 503
    _lanzar(ValueError("x"))
    errores.enviar_pendientes()
    assert recibidos == [] and len(errores._leer("errores_pendientes.jsonl")) == 1
    estado["codigo"] = 201
    errores.enviar_pendientes()
    assert [e["error"] for e in recibidos] == ["ValueError"]
    assert errores._leer("errores_pendientes.jsonl") == []


@pytest.mark.parametrize("codigo", [400, 409])
def test_evento_rechazado_o_repetido_no_traba_la_cola(servidor, codigo):
    _, estado = servidor
    estado["codigo"] = codigo
    _lanzar(ValueError("x"))
    errores.enviar_pendientes()
    assert errores._leer("errores_pendientes.jsonl") == []


def test_copia_de_desarrollo_no_envia(entorno, monkeypatch):
    monkeypatch.setattr(errores, "ENVIO_URL", "http://127.0.0.1:9/x")
    monkeypatch.setattr(errores, "ENVIO_CLAVE", "clave")
    _lanzar(ValueError("x"))
    assert not (entorno / "errores_pendientes.jsonl").exists()


def test_registro_que_no_se_puede_escribir_no_interrumpe(monkeypatch):
    monkeypatch.setattr(db, "DB_NAME", "/ruta/inexistente/lubricentro.db")
    _lanzar(ValueError("x"))
