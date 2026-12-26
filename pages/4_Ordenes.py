import streamlit as st

import database as db
import fechas
from sesion import es_encargado, requerir_login
from style import (
    etiquetas_clientes, flash_aviso, flash_error, flash_error_callback, flash_exito,
    inject_global_css, mostrar_flash,
)
from tickets import metodo_pago_nombre

st.set_page_config(page_title="Órdenes de Servicio", layout="wide")
inject_global_css()
requerir_login()
mostrar_flash()

st.title("Órdenes de Servicio")

METODOS = ["efectivo", "tarjeta", "transferencia", "cuenta_corriente"]

clientes = db.get_clientes()
vehiculos = db.get_vehiculos()
servicios = {s[0]: s for s in db.get_servicios()}
productos = {p[0]: p for p in db.get_productos()}

# Cada fila guarda el id y la cantidad (y el precio, en productos). Nada se agrega solo.
st.session_state.setdefault("orden_servicios", [])
st.session_state.setdefault("orden_productos", [])
st.session_state.orden_servicios = [i for i in st.session_state.orden_servicios if i['id'] in servicios]
st.session_state.orden_productos = [i for i in st.session_state.orden_productos if i['id'] in productos]


def agregar_servicio():
    sid = st.session_state.ord_nuevo_servicio
    st.session_state.ord_nuevo_servicio = None
    if sid is None:
        return
    fila = next((i for i in st.session_state.orden_servicios if i['id'] == sid), None)
    if fila:
        fila['cantidad'] += 1
    else:
        st.session_state.orden_servicios.append({'id': sid, 'cantidad': 1})


def agregar_producto():
    pid = st.session_state.ord_nuevo_producto
    st.session_state.ord_nuevo_producto = None
    if pid is None:
        return
    p = productos[pid]
    stock = float(p[7] or 0)
    if stock <= 0:
        flash_error_callback(f"\"{p[2]}\" no tiene stock.")
        return
    fila = next((i for i in st.session_state.orden_productos if i['id'] == pid), None)
    if fila:
        fila['cantidad'] += 1.0
    else:
        st.session_state.orden_productos.append(
            {'id': pid, 'cantidad': min(1.0, stock), 'precio': float(p[10] or 0)})


def actualizar(lista, item_id, campo, clave):
    for fila in st.session_state[lista]:
        if fila['id'] == item_id:
            fila[campo] = st.session_state[clave]


def quitar(lista, item_id):
    st.session_state[lista] = [i for i in st.session_state[lista] if i['id'] != item_id]


# =============================================================================
# Nueva orden
# =============================================================================
st.subheader("Nueva Orden de Servicio")

if not clientes:
    st.warning("No hay clientes cargados. Agregalos desde Gestión primero.")
elif not vehiculos:
    st.warning("No hay vehículos cargados. Agregalos desde Gestión primero.")
else:
    etiquetas = etiquetas_clientes(clientes)
    col_cli, col_veh = st.columns(2)
    with col_cli:
        cliente_id = st.selectbox("Cliente *", list(etiquetas), format_func=etiquetas.get, index=None,
                                  placeholder="Elegí un cliente", key="ord_cliente")
    with col_veh:
        del_cliente = {v[0]: f"{v[2]} - {v[3] or ''} {v[4] or ''} ({v[5] or '-'})"
                       for v in vehiculos if v[1] == cliente_id}
        vehiculo_id = st.selectbox("Vehículo *", list(del_cliente), format_func=del_cliente.get,
                                   placeholder="Este cliente no tiene vehículos" if cliente_id else "Elegí un cliente",
                                   key=f"ord_vehiculo_{cliente_id}")

    problemas = []

    st.markdown("#### Servicios")
    st.selectbox("Agregar servicio", list(servicios), index=None, key="ord_nuevo_servicio",
                 format_func=lambda i: f"{servicios[i][1]} - ${servicios[i][2]:,.2f}",
                 placeholder="Escribí para buscar", on_change=agregar_servicio)
    total_servicios = 0.0
    for fila in st.session_state.orden_servicios:
        s = servicios[fila['id']]
        clave = f"ord_sc_{fila['id']}"
        st.session_state[clave] = int(fila['cantidad'])
        c1, c2, c3, c4 = st.columns([4, 1.2, 1.2, 0.8], vertical_alignment="bottom")
        c1.write(s[1])
        c2.number_input("Cant.", min_value=1, step=1, key=clave, on_change=actualizar,
                        args=("orden_servicios", fila['id'], 'cantidad', clave))
        subtotal = round(fila['cantidad'] * s[2], 2)
        total_servicios += subtotal
        c3.write(f"${subtotal:,.2f}")
        c4.button("Quitar", key=f"ord_sdel_{fila['id']}", on_click=quitar,
                  args=("orden_servicios", fila['id']))

    st.markdown("#### Productos")
    st.selectbox("Agregar producto", list(productos), index=None, key="ord_nuevo_producto",
                 format_func=lambda i: f"{productos[i][2]} - Stock: {productos[i][7] or 0:g}"
                                       f" - ${productos[i][10] or 0:,.2f} - {productos[i][1] or 'sin código'}",
                 placeholder="Escribí el nombre o el código", on_change=agregar_producto)
    total_productos = 0.0
    for fila in st.session_state.orden_productos:
        p = productos[fila['id']]
        es_entero = p[6] != 'Fraccionable'
        clave_c, clave_p = f"ord_pc_{fila['id']}", f"ord_pp_{fila['id']}"
        st.session_state[clave_c] = int(fila['cantidad']) if es_entero else float(fila['cantidad'])
        st.session_state[clave_p] = float(fila['precio'])
        c1, c2, c3, c4, c5 = st.columns([3, 1.2, 1.4, 1.2, 0.8], vertical_alignment="bottom")
        c1.write(p[2])
        c2.number_input("Cant.", min_value=1 if es_entero else 0.01, step=1 if es_entero else 0.5,
                        key=clave_c, on_change=actualizar,
                        args=("orden_productos", fila['id'], 'cantidad', clave_c))
        c3.number_input("Precio", min_value=0.0, step=100.0, key=clave_p, on_change=actualizar,
                        args=("orden_productos", fila['id'], 'precio', clave_p))
        subtotal = round(fila['cantidad'] * fila['precio'], 2)
        total_productos += subtotal
        c4.write(f"${subtotal:,.2f}")
        c5.button("Quitar", key=f"ord_pdel_{fila['id']}", on_click=quitar,
                  args=("orden_productos", fila['id']))
        if fila['cantidad'] > (p[7] or 0):
            problemas.append(f"Stock insuficiente de \"{p[2]}\": hay {p[7] or 0:g}.")

    st.divider()
    col_t1, col_t2, col_t3 = st.columns(3)
    col_t1.metric("Total servicios", f"${total_servicios:,.2f}")
    col_t2.metric("Total productos", f"${total_productos:,.2f}")
    col_t3.metric("TOTAL", f"${total_servicios + total_productos:,.2f}")

    metodo = st.selectbox("Cobro", [db.ORDEN_PENDIENTE] + METODOS, format_func=metodo_pago_nombre,
                          key="ord_metodo", help="Pendiente: se cobra más tarde, desde la lista de abajo.")

    for problema in problemas:
        st.error(problema)
    vacia = not st.session_state.orden_servicios and not st.session_state.orden_productos
    if st.button("Confirmar Orden", type="primary", width="stretch", disabled=bool(problemas)):
        if cliente_id is None or vehiculo_id is None:
            flash_error("Seleccioná cliente y vehículo.")
        if vacia:
            flash_error("Agregá al menos un servicio o un producto.")
        orden_id, error = db.crear_orden(
            cliente_id, vehiculo_id,
            [{'servicio_id': i['id'], 'cantidad': i['cantidad']} for i in st.session_state.orden_servicios],
            [{'producto_id': i['id'], 'cantidad': i['cantidad'], 'precio_unitario': i['precio']}
             for i in st.session_state.orden_productos],
            metodo, st.session_state.user_id,
        )
        if orden_id is None:
            flash_error(error)
        st.session_state.orden_servicios = []
        st.session_state.orden_productos = []
        flash_exito(f"Orden #{orden_id} creada por \\${total_servicios + total_productos:,.2f}.")
        if metodo in db.METODOS_COBRO and not db.get_caja_abierta():
            flash_aviso("La caja está cerrada: el cobro no quedó asentado en ninguna caja.")
        st.rerun()

st.divider()

# =============================================================================
# Pendientes de cobro
# =============================================================================
pendientes = db.get_ordenes(limit=200, estado_pago=db.ORDEN_PENDIENTE)
if pendientes:
    st.subheader(f"Pendientes de cobro ({len(pendientes)})")
    for o in pendientes:
        c1, c2, c3 = st.columns([4, 2, 1], vertical_alignment="bottom")
        c1.write(f"**#{o[0]}** - {o[5] or '-'} - {o[6] or '-'} - \\${o[4]:,.2f}")
        metodo_cobro = c2.selectbox("Método", METODOS, format_func=metodo_pago_nombre, key=f"cobro_m_{o[0]}")
        if c3.button("Cobrar", key=f"cobro_b_{o[0]}", width="stretch"):
            ok, error = db.cobrar_orden(o[0], metodo_cobro, st.session_state.user_id)
            if not ok:
                flash_error(error)
            flash_exito(f"Orden #{o[0]} cobrada.")
            if metodo_cobro in db.METODOS_COBRO and not db.get_caja_abierta():
                flash_aviso("La caja está cerrada: el cobro no quedó asentado en ninguna caja.")
            st.rerun()
    st.divider()

# =============================================================================
# Historial de órdenes
# =============================================================================
st.subheader("Historial de Órdenes")

ordenes = {o[0]: o for o in db.get_ordenes(limit=100)}
if not ordenes:
    st.info("No hay órdenes de servicio registradas.")
    st.stop()


def estado_orden(o):
    if o[8] == 'anulada':
        return "Anulada"
    return metodo_pago_nombre(o[7]) if o[7] else "Cobro no registrado"


st.dataframe([{
    "N.º": o[0],
    "Fecha": fechas.formatear_fecha_hora(o[1]) or "-",
    "Cliente": o[5] or "-",
    "Vehículo": o[6] or "-",
    "Productos": f"${o[2] or 0:,.2f}",
    "Servicios": f"${o[3] or 0:,.2f}",
    "Total": f"${o[4] or 0:,.2f}",
    "Cobro": estado_orden(o),
} for o in ordenes.values()], width="stretch", hide_index=True)

orden_sel = st.selectbox("Ver detalle de orden", list(ordenes), index=None, placeholder="Elegí una orden",
                         format_func=lambda i: f"#{i} - {ordenes[i][5] or '-'} - {ordenes[i][6] or '-'}",
                         key="ord_detalle")
if orden_sel:
    for d in db.get_orden_detalle(orden_sel):
        st.write(f"- {d[5] or d[6]} x{d[3]:g} a \\${d[4]:,.2f} = \\${d[3] * d[4]:,.2f}")
    if ordenes[orden_sel][8] != 'anulada' and es_encargado():
        motivo = st.text_input("Motivo de anulación", key=f"motivo_o_{orden_sel}")
        if st.button("Anular orden", key=f"anular_o_{orden_sel}", disabled=not motivo.strip()):
            ok, error = db.anular_orden(orden_sel, motivo, st.session_state.user_id)
            if not ok:
                flash_error(error)
            flash_exito(f"Orden #{orden_sel} anulada. Se devolvió el stock y se revirtió el cobro.")
            if ordenes[orden_sel][7] in db.METODOS_COBRO and not db.get_caja_abierta():
                flash_aviso("La caja está cerrada: la devolución del dinero no quedó asentada.")
            st.rerun()
