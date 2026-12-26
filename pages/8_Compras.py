import streamlit as st

import database as db
import fechas
from sesion import es_encargado, requerir_login
from style import (
    flash_aviso, flash_error, flash_error_callback, flash_exito, inject_global_css, mostrar_flash,
)

st.set_page_config(page_title="Compras", layout="wide")
inject_global_css()
requerir_login()
mostrar_flash()

st.title("Compras a Proveedores")

proveedores = {p[0]: p[1] for p in db.get_proveedores()}
productos = {p[0]: p for p in db.get_productos()}

MODOS_IVA = {
    'sumar': "Sin IVA: sumar 21%",
    'incluido': "Ya incluyen IVA",
    'sin_iva': "Compra sin IVA (factura C o sin discriminar)",
}

st.session_state.setdefault("compra_filas", [])
st.session_state.compra_filas = [f for f in st.session_state.compra_filas if f['id'] in productos]


def agregar(producto_id):
    fila = next((f for f in st.session_state.compra_filas if f['id'] == producto_id), None)
    if fila:
        fila['cantidad'] += 1.0
    else:
        st.session_state.compra_filas.append(
            {'id': producto_id, 'cantidad': 1.0, 'precio': float(productos[producto_id][9] or 0)})


def escanear():
    codigo = st.session_state.compra_codigo_scan.strip()
    st.session_state.compra_codigo_scan = ""
    if not codigo:
        return
    p = db.buscar_producto_por_codigo(codigo)
    if p:
        agregar(p[0])
    else:
        flash_error_callback(f"No se encontró un producto con el código \"{codigo}\".")


def elegir():
    producto_id = st.session_state.compra_nuevo
    st.session_state.compra_nuevo = None
    if producto_id is not None:
        agregar(producto_id)


def actualizar(producto_id, campo, clave):
    for fila in st.session_state.compra_filas:
        if fila['id'] == producto_id:
            fila[campo] = float(st.session_state[clave])


def quitar(producto_id):
    st.session_state.compra_filas = [f for f in st.session_state.compra_filas if f['id'] != producto_id]


if not proveedores:
    st.warning("No hay proveedores cargados. Agregalos desde Gestión primero.")
if not productos:
    st.warning("No hay productos cargados. Agregalos desde Productos primero.")

if proveedores and productos:
    st.subheader("Nueva Compra")
    col_prov, col_iva = st.columns(2)
    with col_prov:
        proveedor_id = st.selectbox("Proveedor", list(proveedores), format_func=proveedores.get, key="compra_prov")
    with col_iva:
        modo_iva = st.selectbox("Los precios que cargás", list(MODOS_IVA), format_func=MODOS_IVA.get, key="compra_iva")

    col_scan, col_sel = st.columns(2)
    with col_scan:
        st.text_input("Código de barras (escanear)", key="compra_codigo_scan", on_change=escanear)
    with col_sel:
        st.selectbox("Agregar producto", list(productos), index=None, key="compra_nuevo", on_change=elegir,
                     format_func=lambda i: f"{productos[i][2]} - Stock: {productos[i][7] or 0:g}",
                     placeholder="Escribí para buscar")

    filas = st.session_state.compra_filas
    if not filas:
        st.info("Todavía no agregaste productos.")
    neto = 0.0
    for fila in filas:
        p = productos[fila['id']]
        clave_c, clave_p = f"compra_c_{fila['id']}", f"compra_p_{fila['id']}"
        st.session_state[clave_c] = fila['cantidad']
        st.session_state[clave_p] = fila['precio']
        c1, c2, c3, c4, c5 = st.columns([3, 1.2, 1.4, 1.2, 0.8], vertical_alignment="bottom")
        c1.write(f"{p[2]}  \nCosto actual: \\${p[9] or 0:,.2f}")
        c2.number_input("Cant.", min_value=0.0, step=1.0, key=clave_c, on_change=actualizar,
                        args=(fila['id'], 'cantidad', clave_c))
        c3.number_input("Precio Unit.", min_value=0.0, step=100.0, key=clave_p, on_change=actualizar,
                        args=(fila['id'], 'precio', clave_p))
        subtotal = round(fila['cantidad'] * fila['precio'], 2)
        neto += subtotal
        c4.write(f"${subtotal:,.2f}")
        c5.button("Quitar", key=f"compra_del_{fila['id']}", on_click=quitar, args=(fila['id'],))

    if filas:
        total = round(neto * (1 + db.IVA_TASA), 2) if modo_iva == 'sumar' else round(neto, 2)
        st.metric("Total de la compra", f"${total:,.2f}")

    if st.session_state.pop("compra_limpiar_obs", False):
        st.session_state.compra_obs = ""
    observaciones = st.text_area("Observaciones", placeholder="Opcional", key="compra_obs")

    if st.button("Confirmar Compra", type="primary", width="stretch"):
        if not filas:
            flash_error("Agregá al menos un producto.")
        incompletas = [productos[f['id']][2] for f in filas if f['cantidad'] <= 0 or f['precio'] <= 0]
        if incompletas:
            flash_error(f"Completá cantidad y precio de: {', '.join(incompletas)}.")
        fraccionadas = [productos[f['id']][2] for f in filas
                        if productos[f['id']][6] != 'Fraccionable' and not f['cantidad'].is_integer()]
        if fraccionadas:
            flash_error(f"Se compran por unidad entera: {', '.join(fraccionadas)}.")
        compra_id = db.crear_compra(
            proveedor_id,
            [{'producto_id': f['id'], 'cantidad': f['cantidad'], 'precio_unitario': f['precio']} for f in filas],
            observaciones, modo_iva,
        )
        if not compra_id:
            flash_error("Error al registrar la compra.")
        subieron = [
            f"{productos[f['id']][2]} (costo \\${productos[f['id']][9] or 0:,.2f} a \\${f['precio']:,.2f}, "
            f"venta \\${productos[f['id']][10] or 0:,.2f})"
            for f in filas if f['precio'] > (productos[f['id']][9] or 0)
        ]
        st.session_state.compra_filas = []
        st.session_state.compra_limpiar_obs = True
        flash_exito(f"Compra #{compra_id} registrada correctamente.")
        if subieron:
            flash_aviso("Subió el costo y el precio de venta no cambió. Revisalo en Productos: "
                        + "; ".join(subieron) + ".")
        st.rerun()

st.divider()

st.subheader("Historial de Compras")
compras = db.get_compras()
if not compras:
    st.info("No hay compras registradas.")

for c in compras:
    anulada = c[6] == "anulada"
    with st.expander(f"#{c[0]} - {c[2]} - \\${c[4]:,.2f} - {fechas.formatear_fecha_hora(c[3])}"
                     f" - {'Anulada' if anulada else 'Confirmada'}"):
        if c[5]:
            st.write(f"**Observaciones:** {c[5]}")
        for d in db.get_detalle_compra(c[0]):
            st.write(f"- {d[2]} x{d[4]:g} a \\${d[5]:,.2f} = \\${d[6]:,.2f}")
        if not anulada and es_encargado():
            confirmar = st.checkbox("Quiero anular esta compra", key=f"conf_anular_{c[0]}")
            if st.button("Anular compra", key=f"anular_{c[0]}", disabled=not confirmar):
                if not db.anular_compra(c[0]):
                    flash_error("No se puede anular: parte de esa mercadería ya se vendió o se usó.")
                flash_exito(f"Compra #{c[0]} anulada. Stock revertido.")
                st.rerun()
