import streamlit as st

import database as db
import fechas
from sesion import requerir_login
from style import flash_error, flash_exito, inject_global_css, mostrar_flash
from tickets import metodo_pago_nombre

st.set_page_config(page_title="Caja", layout="wide")
inject_global_css()
requerir_login()
mostrar_flash()

st.title("Caja")

TIPOS = {
    'apertura': "Apertura",
    'cierre': "Cierre",
    'ajuste': "Ajuste manual",
    'ingreso_venta': "Venta",
    'cobro_orden': "Cobro de orden",
    'cobro_cc': "Cobro de cuenta corriente",
    'anulacion': "Anulación",
}

usuario_id = st.session_state.user_id
caja = db.get_caja_abierta()

if caja:
    caja_id, saldo_inicial, saldo_actual, apertura = caja[:4]

    st.success(f"Caja #{caja_id} abierta desde el {fechas.formatear_fecha_hora(apertura)}")
    resumen = db.get_resumen_caja(caja_id)
    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Saldo inicial", f"${saldo_inicial:,.2f}")
    col2.metric("Cobrado en efectivo", f"${resumen['efectivo']:,.2f}")
    col3.metric("Tarjeta", f"${resumen['tarjeta']:,.2f}")
    col4.metric("Transferencia", f"${resumen['transferencia']:,.2f}")
    col5.metric("Efectivo en caja", f"${saldo_actual:,.2f}")
    st.caption("El efectivo en caja es lo que tiene que haber en el cajón. "
               "Tarjeta y transferencia se informan aparte y no suman al cajón.")
    if resumen.get('sin_metodo'):
        st.warning(f"Esta caja tiene \\${resumen['sin_metodo']:,.2f} en ventas de una versión anterior, "
                   "que no separaba por método de pago. El efectivo en caja puede incluir tarjeta o "
                   "transferencia: contá el dinero, cerrá esta caja y abrí una nueva.")

    st.divider()

    with st.expander("Registrar ingreso o retiro manual"):
        with st.form("ajuste_caja", clear_on_submit=True):
            ajuste_tipo = st.selectbox("Tipo", ["Ingreso", "Retiro"])
            monto = st.number_input("Monto", min_value=0.0, step=100.0, format="%.2f")
            observacion = st.text_input("Motivo *", placeholder="Ej: retiro para el banco, pago de flete")
            if st.form_submit_button("Registrar"):
                if monto <= 0:
                    flash_error("El monto debe ser mayor a 0.")
                if not observacion.strip():
                    flash_error("Escribí el motivo.")
                if ajuste_tipo == "Retiro":
                    if monto > saldo_actual:
                        flash_error(f"No se puede retirar más de lo que hay en caja (\\${saldo_actual:,.2f}).")
                    monto = -monto
                if not db.registrar_movimiento_caja(caja_id, 'ajuste', monto, saldo_actual,
                                                    round(saldo_actual + monto, 2), observacion.strip(),
                                                    usuario_id):
                    flash_error("Error al registrar el movimiento.")
                flash_exito("Movimiento registrado correctamente.")
                st.rerun()

    # Fuera de un formulario para que la diferencia se actualice al escribir.
    st.subheader("Cerrar caja")
    contado = st.number_input("Efectivo contado", min_value=0.0, value=None, step=100.0, format="%.2f",
                              placeholder="Contá el cajón y escribí el total", key=f"contado_{caja_id}")
    if contado is not None:
        diferencia = round(contado - saldo_actual, 2)
        if abs(diferencia) < 0.01:
            st.success("Coincide con el saldo del sistema.")
        else:
            st.warning(f"{'Sobran' if diferencia > 0 else 'Faltan'} \\${abs(diferencia):,.2f} "
                       "respecto del sistema. La diferencia queda registrada en el cierre.")
    if st.button("Cerrar caja", type="primary", disabled=contado is None):
        if not db.cerrar_caja(caja_id, contado, usuario_id):
            flash_error("No se pudo cerrar la caja.")
        flash_exito(f"Caja #{caja_id} cerrada con \\${contado:,.2f}.")
        st.rerun()
else:
    st.warning("No hay caja abierta. Las ventas que hagas ahora no quedan asentadas en ninguna caja.")
    st.subheader("Abrir caja")
    with st.form("abrir_caja"):
        saldo_inicial = st.number_input("Efectivo inicial", min_value=0.0, step=100.0, format="%.2f")
        if st.form_submit_button("Abrir caja", type="primary"):
            nuevo_id = db.abrir_caja(saldo_inicial, usuario_id)
            if not nuevo_id:
                flash_error("No se pudo abrir la caja.")
            flash_exito(f"Caja #{nuevo_id} abierta correctamente.")
            st.rerun()

st.divider()

# --- Historial ---
st.subheader("Historial de movimientos")

col_f1, col_f2 = st.columns(2)
with col_f1:
    fecha_desde = st.date_input("Desde", value="today", format="DD/MM/YYYY", key="caja_fd")
with col_f2:
    tipo = st.selectbox("Tipo de movimiento", [None] + list(TIPOS),
                        format_func=lambda t: TIPOS.get(t, "Todos"), key="caja_tipo")

movimientos = db.get_movimientos_caja(
    fecha_desde=fecha_desde.isoformat() if fecha_desde else None, tipo=tipo)
if movimientos:
    # m: (id, caja_id, tipo, monto, saldo_anterior, saldo_nuevo, observacion, creado_en, usuario, metodo)
    st.dataframe([{
        "Fecha": fechas.formatear_fecha_hora(m[7]),
        "Caja": m[1],
        "Tipo": TIPOS.get(m[2], m[2]),
        "Método": metodo_pago_nombre(m[9]) if m[9] else "-",
        "Monto": f"{'-' if m[3] < 0 else ''}${abs(m[3]):,.2f}",
        "Efectivo anterior": f"${m[4] or 0:,.2f}",
        "Efectivo nuevo": f"${m[5] or 0:,.2f}",
        "Usuario": m[8] or "-",
        "Observación": m[6] or "-",
    } for m in movimientos], width="stretch", hide_index=True)
else:
    st.info("No hay movimientos de caja para esos filtros.")
