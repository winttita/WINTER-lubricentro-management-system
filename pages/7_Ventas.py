import logging

import streamlit as st

import database as db
import fechas
import tickets as tk
from sesion import es_encargado, requerir_login
from style import (
    etiquetas_clientes, flash_aviso, flash_error, flash_error_callback, flash_exito,
    inject_global_css, mostrar_flash,
)

logging.basicConfig(level=logging.INFO, filename='impresora.log')

st.set_page_config(page_title="Ventas", layout="wide")
inject_global_css()
requerir_login()
mostrar_flash()

st.title("Ventas - Punto de Venta")

productos = db.get_productos()
clientes = db.get_clientes()
prod_lookup = {p[0]: p for p in productos}
etiquetas = etiquetas_clientes(clientes)

if not productos:
    st.warning("No hay productos cargados. Agregalos desde Productos primero.")
    st.stop()

# El carrito guarda solo producto y cantidad: precio y stock se leen siempre de la base.
# Se descartan los productos que se desactivaron mientras estaban en el carrito.
carrito = [it for it in st.session_state.get("venta_items", []) if it['producto_id'] in prod_lookup]
st.session_state.venta_items = carrito


def guardar_carrito():
    db.guardar_carrito(st.session_state.get("token"), st.session_state.venta_items)


def agregar_al_carrito(producto_id):
    p = prod_lookup.get(producto_id)
    if p is None:
        return
    nombre, stock, precio = p[2], float(p[7] or 0), float(p[10] or 0)
    item = next((it for it in st.session_state.venta_items if it['producto_id'] == producto_id), None)
    cantidad = (item['cantidad'] if item else 0.0) + 1.0
    if precio <= 0:
        flash_error_callback(f"\"{nombre}\" no tiene precio de venta. Cargalo desde Productos.")
    elif stock <= 0:
        flash_error_callback(f"\"{nombre}\" no tiene stock.")
    elif cantidad > stock and (item or stock >= 1):
        flash_error_callback(f"Stock insuficiente de \"{nombre}\": hay {stock:g}.")
    elif item:
        item['cantidad'] = cantidad
        guardar_carrito()
    else:
        # Un producto fraccionable puede tener menos de una unidad en stock.
        st.session_state.venta_items.append({'producto_id': producto_id, 'cantidad': min(1.0, stock)})
        guardar_carrito()


def buscar():
    """Al escanear o apretar Enter: agrega si hay un único producto y limpia el campo."""
    termino = st.session_state.venta_busqueda.strip()
    st.session_state.venta_busqueda = ""
    st.session_state.venta_termino = ""
    if not termino:
        return
    encontrado = db.resolver_producto(termino)
    if encontrado:
        agregar_al_carrito(encontrado[0])
    elif db.buscar_productos_por_nombre(termino):
        st.session_state.venta_termino = termino
    else:
        flash_error_callback(f"No se encontró ningún producto con \"{termino}\".")


def agregar_candidato():
    agregar_al_carrito(st.session_state.venta_candidato)
    st.session_state.venta_termino = ""


def cambiar_cantidad(producto_id):
    for item in st.session_state.venta_items:
        if item['producto_id'] == producto_id:
            item['cantidad'] = float(st.session_state[f"vc_{producto_id}"])
    guardar_carrito()


def quitar(producto_id):
    st.session_state.venta_items = [
        it for it in st.session_state.venta_items if it['producto_id'] != producto_id
    ]
    guardar_carrito()


def imprimir_venta(venta_id, recibido=None):
    """Genera e imprime el comprobante de una venta con sus datos guardados."""
    try:
        completa = db.get_venta_completa(venta_id)
        if not completa:
            logging.error("No existe la venta %s", venta_id)
            return False
        v = completa['venta']
        venta = {
            'tipo_comprobante': v[2], 'punto_venta': v[3], 'numero_comprobante': v[4],
            'subtotal': v[5], 'iva': v[6], 'total': v[7], 'metodo_pago': v[8],
            'creado_en': str(v[10] or ""), 'estado': v[15], 'descuento': v[16], 'recibido': recibido,
        }
        items = [{
            'producto_nombre': it[5], 'cantidad': it[2], 'precio_unitario': it[3], 'subtotal': it[4],
        } for it in completa['items']]
        cliente = {'nombre': v[11], 'telefono': v[12], 'email': v[13]} if v[1] else None
        texto = tk.generar_comprobante_texto(venta, items, cliente)
        tk.guardar_comprobante_archivo(texto, venta, v[2])
        return tk.imprimir_comprobante(texto)
    except Exception:
        logging.exception("Error al imprimir la venta %s", venta_id)
        return False


# --- Nueva venta ---
st.subheader("Nueva Venta")

col_cli, col_mp = st.columns(2)
with col_cli:
    cliente_id = st.selectbox(
        "Cliente", [None] + list(etiquetas),
        format_func=lambda cid: etiquetas.get(cid, "Consumidor Final"), key="venta_cliente"
    )
with col_mp:
    metodo_pago = st.selectbox(
        "Método de pago", ["efectivo", "tarjeta", "transferencia", "cuenta_corriente"],
        format_func=tk.metodo_pago_nombre, key="venta_metodo"
    )

st.text_input(
    "Buscar producto (escaneá el código, o escribí el nombre y apretá Enter)",
    key="venta_busqueda", on_change=buscar
)

termino = st.session_state.get("venta_termino")
if termino:
    candidatos = {p[0]: p for p in db.buscar_productos_por_nombre(termino)}
    if candidatos:
        col_cand, col_btn = st.columns([4, 1], vertical_alignment="bottom")
        with col_cand:
            st.selectbox(
                f"{len(candidatos)} productos coinciden con \"{termino}\"", list(candidatos),
                format_func=lambda pid: f"{candidatos[pid][2]} - ${candidatos[pid][10] or 0:,.2f}"
                                        f" - Stock: {candidatos[pid][7] or 0:g}",
                key="venta_candidato"
            )
        with col_btn:
            st.button("Agregar", on_click=agregar_candidato, width="stretch", key="venta_agregar_btn")

st.markdown("#### Carrito")
problemas = []
bruto = 0.0
if not carrito:
    st.info("El carrito está vacío.")

for item in carrito:
    pid = item['producto_id']
    p = prod_lookup[pid]
    precio, stock, es_entero = float(p[10] or 0), float(p[7] or 0), p[6] != 'Fraccionable'
    clave = f"vc_{pid}"
    st.session_state[clave] = int(item['cantidad']) if es_entero else float(item['cantidad'])
    c1, c2, c3, c4, c5 = st.columns([3, 1.2, 1, 1, 0.8], vertical_alignment="bottom")
    c1.write(p[2])
    c2.number_input(
        "Cant.", min_value=1 if es_entero else 0.01, step=1 if es_entero else 0.5,
        key=clave, on_change=cambiar_cantidad, args=(pid,)
    )
    subtotal = round(item['cantidad'] * precio, 2)
    bruto += subtotal
    c3.write(f"${precio:,.2f}")
    c4.write(f"${subtotal:,.2f}")
    c5.button("Quitar", key=f"vdel_{pid}", on_click=quitar, args=(pid,), width="stretch")
    if item['cantidad'] > stock:
        problemas.append(f"Stock insuficiente de \"{p[2]}\": hay {stock:g}.")
    if precio <= 0:
        problemas.append(f"\"{p[2]}\" no tiene precio de venta.")

for problema in problemas:
    st.error(problema)

if carrito:
    if st.session_state.pop("venta_limpiar", False):
        st.session_state.venta_descuento = 0.0
        st.session_state.venta_recibido = 0.0
    col_desc, col_rec, col_imp = st.columns(3, vertical_alignment="bottom")
    with col_desc:
        descuento_pct = st.number_input("Descuento (%)", min_value=0.0, max_value=100.0, step=5.0,
                                        key="venta_descuento")
    descuento = round(bruto * descuento_pct / 100, 2)
    total = round(bruto - descuento, 2)
    recibido = 0.0
    if metodo_pago == "efectivo":
        with col_rec:
            recibido = st.number_input("Recibido ($)", min_value=0.0, step=100.0, key="venta_recibido")
    with col_imp:
        imprimir_ticket = st.checkbox("Imprimir ticket", value=True, key="venta_imprimir")

    col_t1, col_t2, col_t3 = st.columns(3)
    col_t1.metric("Descuento", f"${descuento:,.2f}")
    col_t2.metric("Total", f"${total:,.2f}")
    if recibido:
        if recibido < total:
            col_t3.metric("Falta", f"${total - recibido:,.2f}")
        else:
            col_t3.metric("Vuelto", f"${recibido - total:,.2f}")

    if st.button("Confirmar Venta", type="primary", width="stretch", disabled=bool(problemas)):
        items = [{
            'producto_id': it['producto_id'],
            'cantidad': it['cantidad'],
            'precio_unitario': float(prod_lookup[it['producto_id']][10]),
        } for it in carrito]
        venta_id, numero, error = db.crear_venta(
            cliente_id, "ticket", items, metodo_pago, st.session_state.user_id,
            descuento_pct=descuento_pct
        )
        if not venta_id:
            flash_error(error or "Error al procesar la venta.")
        st.session_state.venta_items = []
        st.session_state.venta_limpiar = True
        guardar_carrito()
        mensaje = f"Venta confirmada: ticket {numero:08d} por ${total:,.2f}."
        if recibido > total:
            mensaje += f" Vuelto: ${recibido - total:,.2f}."
        flash_exito(mensaje.replace("$", "\\$"))
        if metodo_pago in db.METODOS_COBRO and not db.get_caja_abierta():
            flash_aviso("La caja está cerrada: esta venta no quedó asentada en ninguna caja.")
        if imprimir_ticket and not imprimir_venta(venta_id, recibido or None):
            flash_aviso("No se pudo imprimir el ticket. Podés reimprimirlo desde el historial.")
        st.rerun()

st.divider()

# --- Historial de Ventas ---
st.subheader("Historial de Ventas")

col_f1, col_f2, col_f3 = st.columns(3)
with col_f1:
    fecha_desde = st.date_input("Desde", value="today", key="hist_fd", format="DD/MM/YYYY")
with col_f2:
    fecha_hasta = st.date_input("Hasta", value="today", key="hist_fh", format="DD/MM/YYYY")
with col_f3:
    TODOS, FINAL = "todos", "final"
    etiquetas_hist = etiquetas_clientes(db.get_clientes(incluir_inactivos=True))
    filtro = st.selectbox(
        "Cliente", [TODOS, FINAL] + list(etiquetas_hist),
        format_func=lambda f: {TODOS: "Todos", FINAL: "Consumidor Final"}.get(f) or etiquetas_hist[f],
        key="hist_cli"
    )

ventas = db.get_ventas(
    limit=100,
    fecha_desde=fecha_desde.isoformat() if fecha_desde else None,
    fecha_hasta=fecha_hasta.isoformat() if fecha_hasta else None,
    cliente_id=filtro if filtro not in (TODOS, FINAL) else None,
    only_consumidor_final=filtro == FINAL,
)
if not ventas:
    st.info("No hay ventas para esos filtros.")

for v in ventas:
    vid, anulada = v[0], v[13] == 'anulada'
    titulo = f"{v[3]}-{v[4]:08d} - {v[11] or 'Consumidor Final'} - ${v[7]:,.2f} - {'Anulada' if anulada else 'Confirmada'}"
    with st.expander(titulo.replace("$", "\\$")):
        st.write(f"**Fecha:** {fechas.formatear_fecha_hora(v[10])}")
        st.write(f"**Comprobante:** {v[2].replace('_', ' ').upper()} {v[3]}-{v[4]:08d}")
        st.write(f"**Método de pago:** {tk.metodo_pago_nombre(v[8])}")
        st.write(f"**Usuario:** {v[12]}")
        for it in db.get_venta_detalle(vid):
            st.write(f"- {it[5]} x{it[2]:g} a \\${it[3]:,.2f} = \\${it[4]:,.2f}")
        if v[14]:
            st.write(f"**Descuento:** \\${v[14]:,.2f}")
        if v[6]:
            st.write(f"**IVA incluido:** \\${v[6]:,.2f}")
        st.write(f"**Total:** \\${v[7]:,.2f}")

        if st.button("Reimprimir", key=f"reimp_{vid}"):
            if imprimir_venta(vid):
                flash_exito("Comprobante enviado a la impresora.")
                st.rerun()
            else:
                flash_error("No se pudo imprimir. Revisá la impresora en Gestión.")
        if anulada:
            st.write(f"**Motivo de anulación:** {v[15] or '-'}")
        elif es_encargado():
            motivo = st.text_input("Motivo de anulación", key=f"motivo_v_{vid}")
            if st.button("Anular venta", key=f"anular_v_{vid}", disabled=not motivo.strip()):
                ok, error = db.anular_venta(vid, motivo, st.session_state.user_id)
                if not ok:
                    flash_error(error)
                flash_exito("Venta anulada. Se devolvió el stock y se revirtió el cobro.")
                if v[8] in db.METODOS_COBRO and not db.get_caja_abierta():
                    flash_aviso("La caja está cerrada: la devolución del dinero no quedó asentada.")
                st.rerun()
