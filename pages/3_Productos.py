import sqlite3

import streamlit as st

import database as db
from sesion import requerir_login
from style import (
    flash_aviso, flash_error, flash_error_callback, flash_exito, inject_global_css, mostrar_flash,
)

st.set_page_config(page_title="Gestión de Productos", layout="wide")
inject_global_css()
requerir_login()
mostrar_flash()

st.title("Productos")

UNIDADES = ["Entero", "Fraccionable"]
MAX_LISTADO = 50

categorias = {c[0]: c[1] for c in db.get_categorias()}
proveedores = {p[0]: p[1] for p in db.get_proveedores()}
productos = db.get_productos()
inactivos = db.get_productos_inactivos()


def motivo_codigo_duplicado(codigo, producto_id=None):
    """Explica qué producto ya usa ese código, o None si está libre."""
    codigo = (codigo or "").strip()
    if not codigo:
        return None
    for p in productos:
        if p[1] == codigo and p[0] != producto_id:
            return f"El código {codigo} ya lo usa \"{p[2]}\"."
    for p in inactivos:
        if p[1] == codigo and p[0] != producto_id:
            return (f"El código {codigo} es de \"{p[2]}\", que está desactivado. "
                    "Reactivalo desde Productos desactivados, al final de esta página.")
    return None


def avisar_precio(nombre, costo, venta):
    if venta <= 0:
        flash_aviso(f"\"{nombre}\" quedó sin precio de venta: no se va a poder vender.")
    elif venta < costo:
        flash_aviso(f"El precio de venta de \"{nombre}\" es menor que el costo.")


def generar_codigo(clave):
    st.session_state[clave] = db.proximo_codigo_fraccionado()


def cambiar_activo(producto_id, nombre, activo):
    if db.set_producto_activo(producto_id, activo):
        flash_exito(f"\"{nombre}\" {'reactivado' if activo else 'desactivado'}.")
    else:
        flash_error_callback("No se pudo cambiar el estado del producto.")


# --- Categorías ---
with st.expander("Categorías", expanded=not categorias):
    with st.form("add_cat", clear_on_submit=True):
        cat_nombre = st.text_input("Nueva categoría")
        if st.form_submit_button("Agregar"):
            if not cat_nombre.strip():
                flash_error("Escribí el nombre de la categoría.")
            if not db.add_categoria(cat_nombre):
                flash_error("Esa categoría ya existe.")
            flash_exito("Categoría agregada correctamente.")
            st.rerun()
    for cat_id, nombre_cat in categorias.items():
        c1, c2 = st.columns([4, 1])
        c1.write(nombre_cat)
        if c2.button("Eliminar", key=f"del_cat_{cat_id}"):
            conn = db.get_connection()
            try:
                conn.execute("DELETE FROM categorias WHERE id=?", (cat_id,))
                conn.commit()
            except sqlite3.IntegrityError:
                flash_error("No se puede eliminar: hay productos usando esta categoría.")
            finally:
                conn.close()
            flash_exito("Categoría eliminada correctamente.")
            st.rerun()

if not categorias:
    st.warning("No hay categorías cargadas. Agregá una para poder cargar productos.")
if not proveedores:
    st.warning("No hay proveedores cargados. Agregá uno desde Gestión para poder cargar productos.")

# --- Nuevo producto ---
if categorias and proveedores:
    st.subheader("Nuevo producto")
    # Cambiar la clave de los campos después de guardar los deja vacíos.
    version = st.session_state.setdefault("prod_form", 0)
    clave_codigo = f"prod_codigo_{version}"
    col_cod, col_gen = st.columns([3, 1], vertical_alignment="bottom")
    with col_cod:
        codigo = st.text_input("Código de barras (escanear)", key=clave_codigo)
    with col_gen:
        st.button("Generar código F (sin barras)", key="gen_codigo_f", on_click=generar_codigo,
                  args=(clave_codigo,), width="stretch")
    duplicado = motivo_codigo_duplicado(codigo)
    if duplicado:
        st.error(duplicado)

    with st.form(f"nuevo_producto_{version}"):
        col1, col2 = st.columns(2)
        with col1:
            nombre = st.text_input("Nombre *")
            tipo_unidad = st.selectbox("Tipo de unidad", UNIDADES)
        with col2:
            categoria = st.selectbox("Categoría", list(categorias), format_func=categorias.get)
            proveedor = st.selectbox("Proveedor", list(proveedores), format_func=proveedores.get)
        descripcion = st.text_area("Descripción")
        col3, col4, col5, col6 = st.columns(4)
        stock_minimo = col3.number_input("Stock mínimo", min_value=0.0)
        precio_costo = col4.number_input("Precio costo", min_value=0.0)
        precio_venta = col5.number_input("Precio venta", min_value=0.0)
        stock_inicial = col6.number_input("Stock inicial", min_value=0.0)

        if st.form_submit_button("Guardar producto", type="primary"):
            if not nombre.strip():
                flash_error("El nombre es obligatorio.")
            if duplicado:
                flash_error(duplicado)
            if tipo_unidad == "Entero" and not stock_inicial.is_integer():
                flash_error("Un producto entero no puede tener stock con decimales.")
            try:
                ok = db.add_producto(codigo, nombre, descripcion, categoria, proveedor, tipo_unidad,
                                     stock_minimo, precio_costo, precio_venta, stock_inicial=stock_inicial)
            except sqlite3.IntegrityError:
                ok = False
            if not ok:
                flash_error("No se pudo guardar el producto. Revisá los datos.")
            st.session_state.prod_form += 1
            flash_exito(f"Producto \"{nombre.strip()}\" agregado correctamente.")
            avisar_precio(nombre.strip(), precio_costo, precio_venta)
            st.rerun()

st.divider()

# --- Listado con edición ---
st.subheader("Listado de productos")
busqueda = st.text_input("Buscar", placeholder="Nombre o código", key="prod_buscar")
if busqueda.strip():
    ids = {p[0] for p in db.buscar_productos_por_nombre(busqueda)}
    termino = busqueda.strip().casefold()
    listado = [p for p in productos if p[0] in ids or termino in (p[1] or "").casefold()]
else:
    listado = productos
if not listado:
    st.info("No hay productos para mostrar.")
elif len(listado) > MAX_LISTADO:
    st.caption(f"Se muestran {MAX_LISTADO} de {len(listado)} productos. Usá el buscador para ver el resto.")

for p in listado[:MAX_LISTADO]:
    # p: id, cod_bar, nombre, desc, cat_id, prov_id, tipo_uni, stock, stock_min, costo, venta, activo, cat, prov
    pid = p[0]
    with st.expander(f"{p[2]} - {p[12] or 'Sin categoría'} - Stock: {p[7] or 0:g} - \\${p[10] or 0:,.2f}"):
        col1, col2 = st.columns(2)
        with col1:
            new_nombre = st.text_input("Nombre", value=p[2], key=f"nom_{pid}")
            st.session_state.setdefault(f"cb_{pid}", p[1] or "")
            new_cod_bar = st.text_input("Código de barras", key=f"cb_{pid}")
            st.button("Generar código F", key=f"gen_f_{pid}", on_click=generar_codigo, args=(f"cb_{pid}",))
            new_tipo = st.selectbox("Tipo de unidad", UNIDADES, index=UNIDADES.index(p[6]), key=f"tu_{pid}")
            new_cat = st.selectbox("Categoría", list(categorias), format_func=categorias.get,
                                   index=list(categorias).index(p[4]) if p[4] in categorias else None,
                                   key=f"cat_{pid}")
        with col2:
            new_desc = st.text_area("Descripción", value=p[3] or "", key=f"desc_{pid}")
            new_prov = st.selectbox("Proveedor", list(proveedores), format_func=proveedores.get,
                                    index=list(proveedores).index(p[5]) if p[5] in proveedores else None,
                                    key=f"prov_{pid}")
            new_stock_min = st.number_input("Stock mínimo", value=float(p[8] or 0), min_value=0.0, key=f"sm_{pid}")
            new_costo = st.number_input("Precio costo", value=float(p[9] or 0), min_value=0.0, key=f"pc_{pid}")
            new_venta = st.number_input("Precio venta", value=float(p[10] or 0), min_value=0.0, key=f"pv_{pid}")

        c1, c2 = st.columns(2)
        if c1.button("Guardar cambios", key=f"save_{pid}", type="primary"):
            if not new_nombre.strip():
                flash_error("El nombre es obligatorio.")
            motivo = motivo_codigo_duplicado(new_cod_bar, pid)
            if motivo:
                flash_error(motivo)
            if not db.update_producto(pid, new_cod_bar, new_nombre, new_desc, new_cat, new_prov, new_tipo,
                                      new_stock_min, new_costo, new_venta):
                flash_error("No se pudo actualizar el producto.")
            flash_exito(f"\"{new_nombre.strip()}\" actualizado correctamente.")
            avisar_precio(new_nombre.strip(), new_costo, new_venta)
            st.rerun()
        c2.button("Desactivar", key=f"del_{pid}", on_click=cambiar_activo, args=(pid, p[2], False))

# --- Desactivados ---
if inactivos:
    with st.expander(f"Productos desactivados ({len(inactivos)})"):
        for pid, codigo_in, nombre_in, stock_in in inactivos:
            c1, c2 = st.columns([4, 1])
            c1.write(f"{nombre_in} - {codigo_in or 'sin código'} - Stock: {stock_in or 0:g}")
            c2.button("Reactivar", key=f"react_{pid}", on_click=cambiar_activo, args=(pid, nombre_in, True))
