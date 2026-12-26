"""Secuencias mezcladas de operaciones, generadas con Hypothesis.

Después de cada paso, el stock, la caja y la deuda tienen que coincidir con un
modelo exacto en centésimos. Las pruebas de una sola operación no detectan los
errores que aparecen al combinar ventas, órdenes, compras, pagos y anulaciones.
"""
import os
import tempfile

import pytest
from hypothesis import HealthCheck, settings, strategies as st
from hypothesis.stateful import Bundle, RuleBasedStateMachine, consumes, invariant, multiple, precondition, rule

import database

CENTESIMOS = st.integers(min_value=1, max_value=600)
PRECIO = st.integers(min_value=0, max_value=5_000_000)
METODO = st.sampled_from(["efectivo", "tarjeta", "transferencia", "cuenta_corriente"])
PRODUCTO = st.sampled_from([1, 2])
CLIENTE = 1
USUARIO = 1


class Negocio(RuleBasedStateMachine):
    """El modelo guarda cantidades e importes como enteros: centésimos y centavos."""

    ventas = Bundle("ventas")
    ordenes = Bundle("ordenes")
    pendientes = Bundle("pendientes")
    compras = Bundle("compras")

    def __init__(self):
        super().__init__()
        self._original = database.DB_NAME
        self._dir = tempfile.TemporaryDirectory()
        database.DB_NAME = os.path.join(self._dir.name, "lubricentro.db")
        database.init_db()
        database.add_categoria("Aceites")
        database.add_proveedor("Proveedor", "", "", "Contado")
        for i in (1, 2):
            assert database.add_producto(f"P{i}", f"Suelto {i}", "", 1, 1, "Fraccionable", 0, 1, 1,
                                         stock_inicial=5)
        database.add_cliente("Ana", "", "")
        database.add_vehiculo(CLIENTE, "AA000AA", "Fiat", "Uno", 2010)
        self.stock = {1: 500, 2: 500}
        self.caja = None
        self.deuda = 0

    def teardown(self):
        database.DB_NAME = self._original
        self._dir.cleanup()

    def _cobrar(self, total, metodo):
        if metodo == "cuenta_corriente":
            self.deuda += total
        elif metodo == "efectivo" and self.caja is not None:
            self.caja += total

    @staticmethod
    def _item(producto, cantidad, precio):
        return {"producto_id": producto, "cantidad": cantidad / 100, "precio_unitario": precio / 100}

    @rule(target=ventas, producto=PRODUCTO, cantidad=CENTESIMOS, precio=PRECIO, metodo=METODO)
    def vender(self, producto, cantidad, precio, metodo):
        item = self._item(producto, cantidad, precio)
        venta_id, _, error = database.crear_venta(CLIENTE, "ticket", [item], metodo, USUARIO)
        if cantidad > self.stock[producto]:
            assert venta_id is None and error
            return multiple()
        assert venta_id, error
        total = round(database.get_venta_completa(venta_id)["venta"][7] * 100)
        assert abs(total - cantidad * precio / 100) <= 1
        self.stock[producto] -= cantidad
        self._cobrar(total, metodo)
        return venta_id, producto, cantidad, total, metodo

    @rule(venta=consumes(ventas))
    def anular_venta(self, venta):
        venta_id, producto, cantidad, total, metodo = venta
        assert database.anular_venta(venta_id, "prueba", USUARIO) == (True, None)
        assert not database.anular_venta(venta_id, "prueba", USUARIO)[0]
        self.stock[producto] += cantidad
        self._cobrar(-total, metodo)

    def _crear_orden(self, producto, cantidad, precio, metodo):
        orden_id, error = database.crear_orden(CLIENTE, 1, [], [self._item(producto, cantidad, precio)],
                                               metodo, USUARIO)
        if cantidad > self.stock[producto]:
            assert orden_id is None and error
            return None
        assert orden_id, error
        self.stock[producto] -= cantidad
        total = round(next(o[4] for o in database.get_ordenes(limit=1000) if o[0] == orden_id) * 100)
        return orden_id, producto, cantidad, total

    @rule(target=ordenes, producto=PRODUCTO, cantidad=CENTESIMOS, precio=PRECIO, metodo=METODO)
    def crear_orden_cobrada(self, producto, cantidad, precio, metodo):
        orden = self._crear_orden(producto, cantidad, precio, metodo)
        if orden is None:
            return multiple()
        self._cobrar(orden[3], metodo)
        return (*orden, metodo)

    @rule(target=pendientes, producto=PRODUCTO, cantidad=CENTESIMOS, precio=PRECIO)
    def crear_orden_pendiente(self, producto, cantidad, precio):
        orden = self._crear_orden(producto, cantidad, precio, database.ORDEN_PENDIENTE)
        return multiple() if orden is None else orden

    @rule(target=ordenes, orden=consumes(pendientes), metodo=METODO)
    def cobrar_orden(self, orden, metodo):
        assert database.cobrar_orden(orden[0], metodo, USUARIO) == (True, None)
        assert not database.cobrar_orden(orden[0], metodo, USUARIO)[0]
        self._cobrar(orden[3], metodo)
        return (*orden, metodo)

    @rule(orden=st.one_of(consumes(ordenes), consumes(pendientes)))
    def anular_orden(self, orden):
        assert database.anular_orden(orden[0], "prueba", USUARIO) == (True, None)
        self.stock[orden[1]] += orden[2]
        if len(orden) == 5:
            self._cobrar(-orden[3], orden[4])

    @rule(target=compras, producto=PRODUCTO, cantidad=CENTESIMOS, precio=PRECIO)
    def comprar(self, producto, cantidad, precio):
        compra_id = database.crear_compra(1, [self._item(producto, cantidad, precio)])
        assert compra_id
        self.stock[producto] += cantidad
        return compra_id, producto, cantidad

    @rule(target=compras, compra=consumes(compras))
    def anular_compra(self, compra):
        compra_id, producto, cantidad = compra
        alcanza = cantidad <= self.stock[producto]
        assert database.anular_compra(compra_id) is alcanza
        if not alcanza:
            return compra
        self.stock[producto] -= cantidad
        return multiple()

    @rule(monto=st.integers(min_value=1, max_value=10_000_000),
          metodo=st.sampled_from(["efectivo", "tarjeta", "transferencia"]))
    def pagar_cuenta_corriente(self, monto, metodo):
        assert database.registrar_pago_cc(CLIENTE, monto / 100, metodo, "", USUARIO)
        self.deuda -= monto
        self._cobrar(monto, metodo)

    @precondition(lambda self: self.caja is None)
    @rule(saldo=PRECIO)
    def abrir_caja(self, saldo):
        assert database.abrir_caja(saldo / 100, USUARIO)
        self.caja = saldo

    @precondition(lambda self: self.caja is not None)
    @rule()
    def cerrar_caja(self):
        caja = database.get_caja_abierta()
        assert database.cerrar_caja(caja[0], caja[2], USUARIO)
        self.caja = None

    @invariant()
    def coincide_con_el_modelo(self):
        stock = {p[0]: p[7] for p in database.get_productos()}
        assert stock == {p: c / 100 for p, c in self.stock.items()}
        caja = database.get_caja_abierta()
        assert (caja[2] if caja else None) == (None if self.caja is None else self.caja / 100)
        assert database.get_cuenta_corriente_cliente(CLIENTE) == pytest.approx(self.deuda / 100, abs=0.001)


TestNegocio = Negocio.TestCase
TestNegocio.settings = settings(max_examples=40, stateful_step_count=25, deadline=None,
                                suppress_health_check=list(HealthCheck))
