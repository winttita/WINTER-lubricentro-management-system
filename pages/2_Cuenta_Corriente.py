import streamlit as st

import database as db
import fechas
from sesion import requerir_login
from style import (
    etiquetas_clientes, flash_aviso, flash_error, flash_exito, inject_global_css, mostrar_flash,
)
from tickets import metodo_pago_nombre

st.set_page_config(page_title="Cuenta Corriente", layout="wide")
inject_global_css()
requerir_login()
mostrar_flash()

st.title("Cuenta Corriente")

# --- Resumen general ---
# d: (id, nombre, telefono, email, deuda_total, dias_sin_movimientos, ultimo_movimiento)
deudores = db.get_clientes_con_deuda()

c1, c2, c3 = st.columns(3)
c1.metric("Clientes con deuda", len(deudores))
c2.metric("Deuda total", f"${sum(d[4] for d in deudores):,.2f}")
c3.metric("Mayor deuda", f"${deudores[0][4] if deudores else 0:,.2f}")

if deudores:
    st.dataframe([{
        "Cliente": d[1],
        "Teléfono": d[2] or "-",
        "Deuda": f"${d[4]:,.2f}",
        "Días sin movimientos": d[5] or 0,
        "Último movimiento": fechas.formatear_fecha_hora(d[6]) or "-",
    } for d in deudores], width="stretch", hide_index=True)
else:
    st.info("No hay clientes con deuda pendiente.")

st.divider()

# --- Detalle por cliente ---
st.subheader("Detalle y pagos")

# Un cliente desactivado que todavía debe tiene que poder pagar.
ids_deudores = {d[0] for d in deudores}
clientes = [c for c in db.get_clientes(incluir_inactivos=True) if c[4] or c[0] in ids_deudores]
if not clientes:
    st.info("No hay clientes cargados.")
    st.stop()

etiquetas = etiquetas_clientes(clientes)
col_sel, col_saldo = st.columns([3, 1])
with col_sel:
    cli_id = st.selectbox("Cliente", list(etiquetas), format_func=etiquetas.get, index=None,
                          placeholder="Elegí un cliente", key="cc_cliente")
if cli_id is None:
    st.stop()

saldo = round(db.get_cuenta_corriente_cliente(cli_id), 2)
col_saldo.metric("Saldo a favor" if saldo < 0 else "Debe", f"${abs(saldo):,.2f}")

# --- Registrar pago ---
with st.expander("Registrar pago", expanded=saldo > 0):
    elegidos = []
    sugerido = 0.0
    pendientes = db.get_ventas_pendientes_cc(cli_id) if saldo > 0 else []
    if pendientes:
        st.markdown("**Comprobantes pendientes**")
        st.caption("Si no marcás ninguno, el pago cancela primero la deuda más vieja.")
    for t in pendientes:
        # t: (id, tipo, punto_venta, numero, total, ya_pagado, pendiente)
        nombre = f"Orden #{t[3]}" if t[1] == 'orden' else f"{t[1].replace('_', ' ').upper()} {t[2]}-{t[3]:08d}"
        if st.checkbox(f"{nombre} - Pendiente: \\${t[6]:,.2f} de \\${t[4]:,.2f}", key=f"chk_pag_{t[0]}"):
            elegidos.append(t[0])
            sugerido += t[6]

    with st.form("pago_form", clear_on_submit=True):
        p1, p2 = st.columns(2)
        monto = p1.number_input("Monto a pagar *", min_value=0.0, value=round(sugerido, 2), step=100.0, format="%.2f")
        metodo = p2.selectbox("Método de pago", list(db.METODOS_COBRO), format_func=metodo_pago_nombre)
        observacion = st.text_input("Observación", placeholder="Ej: pago parcial, adelanto")
        if st.form_submit_button("Registrar pago", type="primary"):
            if monto <= 0:
                flash_error("El monto debe ser mayor a 0.")
            if not db.registrar_pago_cc_con_ventas(cli_id, monto, metodo, observacion,
                                                   st.session_state.user_id, venta_ids=elegidos or None):
                flash_error("Error al registrar el pago.")
            flash_exito(f"Pago de \\${monto:,.2f} registrado correctamente.")
            if monto > max(saldo, 0) + 0.005:
                flash_aviso(f"El pago supera la deuda: quedan \\${monto - saldo:,.2f} a favor del cliente.")
            if not db.get_caja_abierta():
                flash_aviso("La caja está cerrada: el cobro no quedó asentado en ninguna caja.")
            st.rerun()

# --- Movimientos ---
st.markdown("#### Movimientos")
TIPOS = {'venta': "Venta", 'orden': "Orden de servicio", 'pago': "Pago", 'anulacion': "Anulación"}


def comprobante(m):
    if m[12]:
        return f"Orden #{m[12]}"
    if m[6]:
        return f"{m[6].replace('_', ' ').upper()} {m[7]}-{m[8]:08d}"
    return "-"


def importe(monto):
    """Muestra un saldo o un movimiento con el signo delante del $."""
    return f"{'-' if monto < 0 else ''}${abs(monto):,.2f}"


movimientos = db.get_movimientos_cuenta_corriente(cli_id)
if movimientos:
    # m: (id, venta_id, monto, saldo_anterior, saldo_nuevo, creado_en, tipo_comprobante, punto_venta,
    #     numero, tipo_movimiento, metodo_pago, observacion, orden_id)
    st.dataframe([{
        "Fecha": fechas.formatear_fecha_hora(m[5]) or "-",
        "Tipo": TIPOS.get(m[9], m[9]),
        "Comprobante": comprobante(m),
        "Monto": importe(m[2]),
        "Saldo": importe(m[4]),
        "Método": metodo_pago_nombre(m[10]) if m[10] and m[9] == 'pago' else "-",
        "Observación": m[11] or "-",
    } for m in movimientos], width="stretch", hide_index=True)
else:
    st.info("Este cliente no tiene movimientos en cuenta corriente.")
