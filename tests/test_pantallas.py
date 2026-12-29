"""Uso de cada pantalla como lo haría una persona, con una base temporal."""
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import tickets
import updater

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def abrir(local, monkeypatch, tmp_path):
    st.cache_data.clear()
    monkeypatch.setattr(updater, "check_for_update", lambda: None)
    monkeypatch.setattr(tickets, "imprimir_comprobante", lambda texto: True)
    monkeypatch.setattr(tickets, "COMPROBANTES_DIR", str(tmp_path / "comprobantes"))

    def _abrir(pagina, rol="admin", **estado):
        at = AppTest.from_file(str(ROOT / pagina), default_timeout=30)
        for clave, valor in {"logged_in": True, "user_id": 1, "user_nombre": "Admin",
                             "user_username": "admin", "user_rol": rol, **estado}.items():
            at.session_state[clave] = valor
        return ejecutar(at)
    return _abrir


def ejecutar(elemento):
    at = elemento.run()
    assert not at.exception, at.exception[0].message
    return at


def boton(at, texto):
    return next(b for b in at.button if b.label == texto)


def exitos(at):
    return " ".join(e.value for e in at.success)


def errores(at):
    return " ".join(e.value for e in at.error)


PAGINAS = ["app.py"] + sorted(f"pages/{p.name}" for p in (ROOT / "pages").glob("*.py"))


@pytest.mark.parametrize("pagina", PAGINAS)
@pytest.mark.parametrize("rol", ["admin", "operador"])
def test_todas_las_pantallas_abren(abrir, pagina, rol):
    abrir(pagina, rol)


@pytest.mark.parametrize("pagina", PAGINAS)
def test_sin_sesion_pide_ingresar(local, pagina):
    at = ejecutar(AppTest.from_file(str(ROOT / pagina), default_timeout=30))
    assert [t.label for t in at.text_input] == ["Usuario", "Contraseña"]


def test_primer_ingreso_obliga_a_cambiar_la_contrasena(local, monkeypatch):
    monkeypatch.setattr(updater, "check_for_update", lambda: None)
    at = ejecutar(AppTest.from_file(str(ROOT / "app.py"), default_timeout=30))
    at.text_input[0].input("admin")
    at.text_input[1].input("winter1234")
    at = ejecutar(boton(at, "Ingresar").click())
    assert "Elegí una contraseña nueva" in " ".join(m.value for m in at.markdown)
    for campo in at.text_input:
        campo.input("clave-propia")
    at = ejecutar(boton(at, "Guardar y continuar").click())
    assert at.title[0].value == "Centro Automotor WINTER"
    assert local.obtener_sesion(at.session_state.token)["username"] == "admin"


def test_usuario_desactivado_pierde_la_sesion(abrir, local):
    local.crear_usuario("ana", "clave-larga", "Ana", "operador")
    token = local.crear_sesion(2)
    at = abrir("pages/7_Ventas.py", user_id=2, token=token)
    local.actualizar_usuario(2, "Ana", "operador", False)
    assert [t.label for t in ejecutar(at).text_input] == ["Usuario", "Contraseña"]


# --- Botón de actualización ---

@pytest.mark.parametrize("falla", [None, "La descarga se cortó"])
def test_boton_actualizar(abrir, local, monkeypatch, falla):
    import os
    import time
    cierres, pedidos = [], []

    def preparar(asset, version, progreso, etapa):
        pedidos.append((asset["name"], version))
        etapa("Descargando...")
        progreso(50, 100)
        if falla:
            raise updater.UpdateError(falla)

    at = abrir("app.py")
    monkeypatch.setattr(updater, "check_for_update", lambda: {
        "latest_version": "9.9.9", "release_url": "https://example.com",
        "assets": [{"name": "LubricentroWinter.zip", "size": 100}]})
    monkeypatch.setattr(updater, "instalable", lambda: True)
    monkeypatch.setattr(updater, "preparar_actualizacion", preparar)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    monkeypatch.setattr(os, "_exit", cierres.append)
    at = ejecutar(boton(at, "Buscar actualizaciones").click())
    respaldos = len(local.listar_backups())
    at = ejecutar(boton(at, "Actualizar ahora").click())
    assert pedidos == [("LubricentroWinter.zip", "9.9.9")]
    assert cierres == ([] if falla else [0])
    assert (falla in errores(at)) if falla else ("se vuelve a abrir solo" in exitos(at))
    assert len(local.listar_backups()) >= respaldos


# --- Ventas ---

def escanear(at, texto):
    return ejecutar(at.text_input(key="venta_busqueda").input(texto))


def test_venta_con_escaner(abrir, local):
    at = abrir("pages/7_Ventas.py")
    at = escanear(at, "779001")
    assert at.text_input(key="venta_busqueda").value == ""
    at = escanear(at, "779001")
    at = escanear(at, "779002")
    assert next(m.value for m in at.metric if m.label == "Total") == "$2,500.00"
    at = ejecutar(at.number_input(key="vc_2").set_value(3))
    assert next(m.value for m in at.metric if m.label == "Total") == "$3,500.00"
    at = ejecutar(at.button(key="vdel_2").click())
    at = ejecutar(at.number_input(key="venta_descuento").set_value(10.0))
    at = ejecutar(at.number_input(key="venta_recibido").set_value(2000.0))
    assert next(m.value for m in at.metric if m.label == "Vuelto") == "$200.00"
    at = ejecutar(boton(at, "Confirmar Venta").click())
    assert "Venta confirmada" in exitos(at)
    assert at.session_state.venta_items == []
    assert local.get_ventas()[0][7] == 1800
    # La venta siguiente arranca sin el descuento ni el recibido de la anterior.
    at = escanear(at, "779001")
    assert at.number_input(key="venta_descuento").value == 0
    assert at.number_input(key="venta_recibido").value == 0


def test_busqueda_con_varios_resultados(abrir):
    at = escanear(abrir("pages/7_Ventas.py"), "aceite")
    assert at.session_state.venta_items == []
    at = ejecutar(at.selectbox(key="venta_candidato").select(3))
    at = ejecutar(at.button(key="venta_agregar_btn").click())
    assert at.session_state.venta_items == [{"producto_id": 3, "cantidad": 1.0}]


@pytest.mark.parametrize("termino, mensaje", [("779004", "no tiene precio"), ("zzz", "No se encontró")])
def test_producto_que_no_se_puede_vender(abrir, termino, mensaje):
    at = escanear(abrir("pages/7_Ventas.py"), termino)
    assert mensaje in errores(at)
    assert at.session_state.venta_items == []


def test_no_se_vende_mas_que_el_stock(abrir, local):
    at = escanear(abrir("pages/7_Ventas.py"), "779001")
    at = ejecutar(at.number_input(key="vc_1").set_value(11))
    assert "Stock insuficiente" in errores(at)
    assert boton(at, "Confirmar Venta").disabled


def test_recargar_la_pagina_conserva_el_carrito(abrir, local):
    token = local.crear_sesion(1)
    at = escanear(abrir("pages/7_Ventas.py", token=token), "779001")
    assert local.obtener_sesion(token)["carrito"] == at.session_state.venta_items


def test_anular_venta(abrir, local):
    local.crear_venta(None, "ticket", [{"producto_id": 1, "cantidad": 1, "precio_unitario": 1000}], "efectivo", 1)
    assert not [b for b in abrir("pages/7_Ventas.py", "operador").button if b.label == "Anular venta"]
    at = abrir("pages/7_Ventas.py")
    at = ejecutar(at.text_input(key="motivo_v_1").input("error"))
    at = ejecutar(at.button(key="anular_v_1").click())
    assert "Venta anulada" in exitos(at)
    assert local.get_ventas()[0][13] == "anulada"


# --- Órdenes, compras, productos, caja, cuenta corriente ---

def test_orden_pendiente_y_cobro(abrir, local):
    at = abrir("pages/4_Ordenes.py")
    at = ejecutar(at.selectbox(key="ord_cliente").select(1))
    at = ejecutar(at.selectbox(key="ord_nuevo_servicio").select(1))
    at = ejecutar(at.selectbox(key="ord_nuevo_producto").select(2))
    at = ejecutar(at.selectbox(key="ord_nuevo_producto").select(1))
    assert at.number_input(key="ord_pp_1").value == 1000
    at = ejecutar(at.button(key="ord_pdel_2").click())
    at = ejecutar(boton(at, "Confirmar Orden").click())
    assert "Orden #1 creada" in exitos(at)
    assert at.session_state.orden_productos == []
    assert local.get_ordenes()[0][4] == 4000
    at = ejecutar(at.button(key="cobro_b_1").click())
    assert "cobrada" in exitos(at)
    assert local.get_ordenes(estado_pago="pendiente") == []


def test_compra(abrir, local):
    at = abrir("pages/8_Compras.py")
    at = ejecutar(at.text_input(key="compra_codigo_scan").input("779001"))
    at = ejecutar(at.number_input(key="compra_p_1").set_value(0.0))
    at = ejecutar(boton(at, "Confirmar Compra").click())
    assert "Completá cantidad y precio" in errores(at)
    at = ejecutar(at)  # AppTest deja elementos repetidos después de un st.rerun()
    at = ejecutar(at.number_input(key="compra_p_1").set_value(150.0))
    at = ejecutar(boton(at, "Confirmar Compra").click())
    assert "registrada" in exitos(at)
    assert "Subió el costo" in " ".join(w.value for w in at.warning)
    assert at.session_state.compra_filas == []
    assert len(local.get_compras()) == 1


def test_producto_nuevo_y_codigo_f(abrir, local):
    at = abrir("pages/3_Productos.py")
    at = ejecutar(at.button(key="gen_codigo_f").click())
    assert at.text_input(key="prod_codigo_0").value == "F0002"
    next(t for t in at.text_input if t.label == "Nombre *").input("Grasa")
    at = ejecutar(boton(at, "Guardar producto").click())
    assert "agregado" in exitos(at)
    assert at.text_input(key="prod_codigo_1").value == ""
    at = ejecutar(at.button(key="gen_f_1").click())
    assert at.text_input(key="cb_1").value == "F0003"


def test_codigo_de_un_producto_desactivado(abrir, local):
    at = ejecutar(abrir("pages/3_Productos.py").button(key="del_1").click())
    at = ejecutar(at.text_input(key="prod_codigo_0").input("779001"))
    assert "desactivado" in errores(at)
    at = ejecutar(at.button(key="react_1").click())
    assert len(local.get_productos()) == 4


def test_cierre_de_caja_muestra_la_diferencia(abrir, local):
    caja = local.abrir_caja(1000, 1)
    at = abrir("pages/8_Caja.py")
    assert boton(at, "Cerrar caja").disabled
    at = ejecutar(at.number_input(key=f"contado_{caja}").set_value(900.0))
    assert "Faltan \\$100.00" in " ".join(w.value for w in at.warning)
    at = ejecutar(boton(at, "Cerrar caja").click())
    assert local.get_caja_abierta() is None


def test_cliente_desactivado_con_deuda_puede_pagar(abrir, local):
    local.crear_venta(1, "ticket", [{"producto_id": 1, "cantidad": 1, "precio_unitario": 1000}], "cuenta_corriente", 1)
    local.desactivar_cliente(1)
    at = ejecutar(abrir("pages/2_Cuenta_Corriente.py").selectbox(key="cc_cliente").select(1))
    at = ejecutar(at.checkbox(key="chk_pag_1").check())
    at = ejecutar(boton(at, "Registrar pago").click())
    assert "registrado" in exitos(at)
    assert local.get_cuenta_corriente_cliente(1) == 0


def test_reporte_cuenta_cada_venta_una_vez(abrir, local):
    local.crear_venta(None, "ticket", [{"producto_id": 1, "cantidad": 1, "precio_unitario": 1000},
                                       {"producto_id": 2, "cantidad": 1, "precio_unitario": 500}], "efectivo", 1)
    at = abrir("pages/9_Reportes.py")
    assert next(m.value for m in at.metric if m.label == "Total vendido") == "$1,500.00"


def test_ajuste_de_stock_sigue_al_producto_elegido(abrir, local):
    at = abrir("pages/1_Stock.py")
    at = ejecutar(at.selectbox(key="adj_prod").select(3))
    assert at.number_input(key="adj_nuevo_3_5.5").value == 5.5


# --- Tickets ---

def test_el_ticket_entra_en_el_papel():
    venta = {"tipo_comprobante": "factura_b", "punto_venta": "0001", "numero_comprobante": 7, "iva": 210.0,
             "total": 1_210_000.0, "metodo_pago": "efectivo", "creado_en": "2026-01-01 12:00:00",
             "descuento": 100.0, "recibido": 1_300_000.0}
    items = [{"producto_nombre": "Nombre larguísimo de producto " * 3, "cantidad": 12.5,
              "precio_unitario": 96_800.0, "subtotal": 1_210_000.0}]
    texto = tickets.generar_comprobante_texto(venta, items, {"nombre": "Cliente " * 10, "telefono": "1"})
    assert max(len(linea) for linea in texto.splitlines()) <= tickets.ANCHO
    assert "NO VALIDO COMO FACTURA" in texto
    assert "Vuelto:" in texto


def test_el_mensaje_no_corre_los_elementos_de_la_pantalla(abrir):
    """Si los corre, el navegador cierra los desplegables abiertos al desaparecer el mensaje."""
    sin_mensaje = abrir("pages/7_Ventas.py")
    con_mensaje = abrir("pages/7_Ventas.py", flash=[("success", "Listo"), ("warning", "Ojo")])
    assert exitos(con_mensaje) == "Listo"
    assert len(con_mensaje.main.children) == len(sin_mensaje.main.children)
