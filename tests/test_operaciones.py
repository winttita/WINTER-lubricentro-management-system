"""Reglas de negocio: caja, anulaciones, órdenes, cuenta corriente, compras, usuarios y respaldos."""
import os
import sqlite3
from datetime import datetime, timedelta

import pytest


def item(pid, cantidad, precio):
    return {"producto_id": pid, "cantidad": cantidad, "precio_unitario": precio}


def stock(db, pid):
    return next(p[7] for p in db.get_productos() if p[0] == pid)


def vender(db, metodo="efectivo", cliente=None, items=None, **kw):
    venta_id, _, error = db.crear_venta(cliente, "ticket", items or [item(1, 2, 1000)], metodo, 1, **kw)
    assert venta_id, error
    return venta_id


# --- Caja ---

def test_solo_el_efectivo_suma_al_cajon(local):
    caja = local.abrir_caja(500, 1)
    vender(local, "efectivo")
    vender(local, "tarjeta")
    vender(local, "transferencia")
    vender(local, "cuenta_corriente", cliente=1)
    assert local.get_caja_abierta()[2] == 2500
    assert local.get_resumen_caja(caja) == {"efectivo": 2000, "tarjeta": 2000, "transferencia": 2000}


def test_pago_de_cuenta_corriente_entra_en_caja(local):
    vender(local, "cuenta_corriente", cliente=1)
    caja = local.abrir_caja(0, 1)
    assert local.registrar_pago_cc(1, 1500, "efectivo", "", 1)
    assert local.get_caja_abierta()[2] == 1500
    assert local.get_resumen_caja(caja)["efectivo"] == 1500
    assert local.get_cuenta_corriente_cliente(1) == 500


# --- Descuento y anulación de ventas ---

def test_descuento(local):
    venta_id = vender(local, descuento_pct=10)
    v = local.get_venta_completa(venta_id)["venta"]
    assert (v[7], v[16]) == (1800, 200)


@pytest.mark.parametrize("metodo", ["efectivo", "tarjeta", "cuenta_corriente"])
def test_anular_venta_revierte_todo(local, metodo):
    local.abrir_caja(100, 1)
    venta_id = vender(local, metodo, cliente=1)
    assert local.anular_venta(venta_id, "error de carga", 1) == (True, None)
    assert stock(local, 1) == 10
    assert local.get_caja_abierta()[2] == 100
    assert local.get_cuenta_corriente_cliente(1) == 0
    assert local.get_ventas_pendientes_cc(1) == []
    assert local.get_reporte_ventas_detallado() == []
    assert local.get_reporte_ingresos_egresos()[0] == []
    ok, error = local.anular_venta(venta_id, "otra vez", 1)
    assert not ok and error
    assert stock(local, 1) == 10


# --- Órdenes ---

def crear_orden(db, metodo, cantidad=2):
    return db.crear_orden(1, 1, [{"servicio_id": 1, "cantidad": 1}], [item(1, cantidad, 1000)], metodo, 1)


def test_orden_pendiente_se_cobra_una_sola_vez(local):
    orden_id, error = crear_orden(local, local.ORDEN_PENDIENTE)
    assert orden_id, error
    assert stock(local, 1) == 8
    local.abrir_caja(0, 1)
    assert local.cobrar_orden(orden_id, "efectivo", 1)[0]
    assert local.get_caja_abierta()[2] == 5000
    assert not local.cobrar_orden(orden_id, "efectivo", 1)[0]
    assert local.get_caja_abierta()[2] == 5000


def test_orden_sin_stock_no_deja_nada_a_medias(local):
    orden_id, error = crear_orden(local, "efectivo", cantidad=99)
    assert orden_id is None and "stock" in error.lower()
    assert local.get_ordenes() == []
    assert stock(local, 1) == 10


def test_orden_a_cuenta_corriente_y_anulacion(local):
    orden_id, _ = crear_orden(local, "cuenta_corriente")
    assert local.get_cuenta_corriente_cliente(1) == 5000
    assert local.get_ventas_pendientes_cc(1)[0][0] == f"O{orden_id}"
    assert local.anular_orden(orden_id, "se arrepintió", 1)[0]
    assert local.get_cuenta_corriente_cliente(1) == 0
    assert stock(local, 1) == 10


# --- Cuenta corriente ---

def test_los_pendientes_suman_el_saldo(local):
    primera = vender(local, "cuenta_corriente", cliente=1)
    segunda = vender(local, "cuenta_corriente", cliente=1, items=[item(2, 1, 500)])
    # Paga de más la segunda: lo que sobra cancela la más vieja.
    local.registrar_pago_cc_con_ventas(1, 700, "efectivo", "", 1, venta_ids=[segunda])
    pendientes = local.get_ventas_pendientes_cc(1)
    assert [(p[0], p[6]) for p in pendientes] == [(primera, 1800)]
    assert local.get_cuenta_corriente_cliente(1) == 1800


# --- Compras ---

@pytest.mark.parametrize("modo, total", [("sumar", 121), ("incluido", 100), ("sin_iva", 100)])
def test_iva_de_la_compra(local, modo, total):
    local.crear_compra(1, [item(1, 1, 100)], "", modo)
    assert local.get_compras()[0][4] == pytest.approx(total)
    assert local.get_reporte_ingresos_egresos()[1][0][2] == pytest.approx(total)


# --- Búsquedas ---

@pytest.mark.parametrize("termino, esperado", [
    ("779001", 1), ("sintetico", 1), ("ACEITE 5w30", 1), ("aceite", None), ("nada", None),
])
def test_resolver_producto(local, termino, esperado):
    encontrado = local.resolver_producto(termino)
    assert (encontrado[0] if encontrado else None) == esperado


# --- Fechas ---

def test_una_venta_de_la_noche_cuenta_en_el_dia_local(local):
    venta_id = vender(local)
    hoy = datetime.now().replace(hour=23, minute=30, second=0, microsecond=0)
    utc = hoy.astimezone().astimezone(tz=__import__("datetime").timezone.utc)
    with sqlite3.connect(local.DB_NAME) as conn:
        conn.execute("UPDATE ventas SET creado_en = ? WHERE id = ?", (utc.strftime("%Y-%m-%d %H:%M:%S"), venta_id))
    dia = hoy.date().isoformat()
    siguiente = (hoy.date() + timedelta(days=1)).isoformat()
    assert len(local.get_ventas(fecha_desde=dia, fecha_hasta=dia)) == 1
    assert len(local.get_reporte_ventas_detallado(dia, dia)) == 1
    assert local.get_ventas(fecha_desde=siguiente, fecha_hasta=siguiente) == []


# --- Usuarios y sesiones ---

def test_siempre_queda_un_administrador(local):
    ok, error = local.actualizar_usuario(1, "Admin", "operador", True)
    assert not ok and "administrador" in error
    assert local.crear_usuario("ana", "clave-larga", "Ana", "admin") == (True, None)
    assert local.actualizar_usuario(1, "Admin", "operador", True) == (True, None)


@pytest.mark.parametrize("password", ["", "corta", "winter1234"])
def test_contrasenas_que_no_sirven(local, password):
    assert local.validar_password_nueva(password)


def test_sesion_guarda_el_carrito_y_se_cierra(local):
    token = local.crear_sesion(1)
    local.guardar_carrito(token, [{"producto_id": 1, "cantidad": 3.0}])
    assert local.obtener_sesion(token)["carrito"] == [{"producto_id": 1, "cantidad": 3.0}]
    with sqlite3.connect(local.DB_NAME) as conn:
        assert token not in str(conn.execute("SELECT * FROM sesiones").fetchall())
    local.cambiar_password(1, "clave-nueva")
    assert local.obtener_sesion(token) is None
    assert local.obtener_sesion(None) is None


# --- Respaldos ---

def test_restaurar_respaldo(local):
    nombre = os.path.basename(local.backup_db())
    vender(local)
    antes = len(local.listar_backups())
    # Los nombres llevan el segundo: se renombra para no pisar el primero.
    os.rename(os.path.join(local.BACKUP_DIR, nombre),
              os.path.join(local.BACKUP_DIR, "lubricentro_backup_20200101_000000.db"))
    assert local.restaurar_backup("lubricentro_backup_20200101_000000.db") == (True, None)
    assert stock(local, 1) == 10
    assert local.get_ventas() == []
    assert len(local.listar_backups()) == antes + 1, "guarda una copia de lo que había"
    assert local.restaurar_backup("../otro.db")[0] is False


def test_respaldo_externo(local, tmp_path):
    nombre = os.path.basename(local.backup_db())
    assert local.copiar_backup_externo(nombre) is None
    local.set_config("carpeta_respaldo", str(tmp_path / "pendrive"))
    assert local.copiar_backup_externo(nombre) is False
    (tmp_path / "pendrive").mkdir()
    assert local.copiar_backup_externo(nombre) is True
    assert os.listdir(tmp_path / "pendrive") == [nombre]


def test_se_puede_vender_el_ultimo_resto_de_un_producto_suelto(local):
    local.add_producto("S1", "Suelto", "", 1, 1, "Fraccionable", 0, 10, 100, stock_inicial=0.3)
    pid = next(p[0] for p in local.get_productos() if p[1] == "S1")
    for _ in range(3):
        vender(local, items=[item(pid, 0.1, 100)])
    assert stock(local, pid) == 0


def test_se_puede_vender_todo_el_stock_en_dos_renglones(local):
    local.add_producto("S1", "Suelto", "", 1, 1, "Fraccionable", 0, 10, 100, stock_inicial=0.3)
    pid = next(p[0] for p in local.get_productos() if p[1] == "S1")
    vender(local, items=[item(pid, 0.1, 100), item(pid, 0.2, 100)])
    assert stock(local, pid) == 0
