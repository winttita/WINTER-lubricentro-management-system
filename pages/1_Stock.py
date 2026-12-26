import sqlite3
import streamlit as st
import database as db
import fechas
from sesion import es_encargado, requerir_login
from style import inject_global_css, mostrar_flash, flash_exito, flash_error

st.set_page_config(page_title="Stock", layout="wide")
inject_global_css()
requerir_login()
mostrar_flash()

st.title("Stock")

tab_stock, tab_mov, tab_adj, tab_precios = st.tabs(["Stock Actual", "Movimientos", "Ajustes", "Aumento de Precios"])


# =============================================================================
# Tab 1: Stock Actual
# =============================================================================
with tab_stock:
    st.subheader("Inventario actual")

    busqueda = st.text_input("Buscar producto", placeholder="Nombre o código de barras...", key="stock_search")

    inventario = db.get_reporte_inventario()
    productos = db.get_productos()

    if not productos:
        st.info("No hay productos cargados.")
    else:
        codigos = {p[0]: p[1] or "" for p in productos}
        if busqueda.strip():
            por_nombre = {p[0] for p in db.buscar_productos_por_nombre(busqueda)}
            codigo = busqueda.strip().casefold()
            inventario = [i for i in inventario if i[0] in por_nombre or codigo in codigos[i[0]].casefold()]

        st.metric("Productos activos", len(inventario))

        data = []
        total_unidades = 0
        valor_costo_total = 0.0
        valor_venta_total = 0.0
        for i in inventario:
            pid, nombre, stock_actual, stock_minimo, precio_costo, precio_venta, categoria, valor_costo, valor_venta = i
            total_unidades += stock_actual
            valor_costo_total += valor_costo or 0
            valor_venta_total += valor_venta or 0
            critico = "Sí" if stock_actual <= stock_minimo else ""
            data.append({
                "Código": codigos.get(pid) or "-",
                "Nombre": nombre,
                "Categoría": categoria or "-",
                "Stock Actual": stock_actual,
                "Stock Mínimo": stock_minimo,
                "Precio Costo": f"${precio_costo or 0:,.2f}",
                "Precio Venta": f"${precio_venta or 0:,.2f}",
                "Valor Costo": f"${valor_costo or 0:,.2f}",
                "Valor Venta": f"${valor_venta or 0:,.2f}",
                "Stock Crítico": critico,
            })

        c1, c2, c3 = st.columns(3)
        c1.metric("Total unidades en stock", f"{total_unidades:.0f}")
        c2.metric("Valor al costo", f"${valor_costo_total:,.2f}")
        c3.metric("Valor a la venta", f"${valor_venta_total:,.2f}")

        st.dataframe(data, width="stretch", hide_index=True)

        bajos = [d for d in data if d["Stock Crítico"]]
        if bajos:
            st.warning(f"{len(bajos)} productos en stock crítico (igual o por debajo del mínimo).")


# =============================================================================
# Tab 2: Movimientos
# =============================================================================
with tab_mov:
    st.subheader("Historial de Movimientos de Stock")

    col1, col2, col3 = st.columns(3)
    with col1:
        fecha_desde = st.date_input("Desde", value=None, format="DD/MM/YYYY", key="mov_fd")
    with col2:
        fecha_hasta = st.date_input("Hasta", value=None, format="DD/MM/YYYY", key="mov_fh")
    with col3:
        nombres_prod = {p[0]: p[2] for p in productos}
        filtro_prod = st.selectbox("Producto", [None] + list(nombres_prod),
                                   format_func=lambda pid: nombres_prod.get(pid, "Todos"), key="mov_prod")

    tipo_filtro = st.selectbox("Tipo", ["Todos", "compra", "venta", "ajuste", "devolucion", "uso_interno"], key="mov_tipo")

    conn = db.get_connection()
    query = """SELECT m.id, m.producto_id, m.tipo, m.cantidad, m.fecha, m.motivo, p.nombre
               FROM movimientos_stock m
               JOIN productos p ON m.producto_id = p.id
               WHERE 1=1"""
    params = []

    if fecha_desde:
        query += " AND date(m.fecha) >= date(?)"
        params.append(fecha_desde.strftime("%Y-%m-%d"))
    if fecha_hasta:
        query += " AND date(m.fecha) <= date(?)"
        params.append(fecha_hasta.strftime("%Y-%m-%d"))
    if filtro_prod is not None:
        query += " AND m.producto_id = ?"
        params.append(filtro_prod)
    if tipo_filtro != "Todos":
        query += " AND m.tipo = ?"
        params.append(tipo_filtro)

    query += " ORDER BY m.fecha DESC LIMIT 200"

    movimientos = conn.execute(query, params).fetchall()
    conn.close()

    if movimientos:
        total_entradas = sum(m[3] for m in movimientos if m[2] in ('compra', 'devolucion') and m[3] > 0)
        total_salidas = sum(m[3] for m in movimientos if m[2] in ('venta', 'uso_interno') and m[3] > 0)
        total_ajustes = sum(m[3] for m in movimientos if m[2] == 'ajuste')

        c1, c2, c3 = st.columns(3)
        c1.metric("Entradas (Compras/Dev)", f"{total_entradas:.2f}")
        c2.metric("Salidas (Ventas/Uso)", f"{total_salidas:.2f}")
        c3.metric("Ajustes netos", f"{total_ajustes:+.2f}")

        st.divider()

        data = []
        for m in movimientos:
            if m[4]:
                fecha_str = fechas.formatear_fecha_hora(m[4])
            else:
                fecha_str = ""
            data.append({
                "Fecha": fecha_str,
                "Producto": m[6],
                "Tipo": m[2].capitalize(),
                "Cantidad": m[3],
                "Motivo": m[5] or "-"
            })
        st.dataframe(data, width="stretch", hide_index=True)
    else:
        st.info("No hay movimientos con los filtros seleccionados.")


# =============================================================================
# Tab 3: Ajustes
# =============================================================================
with tab_adj:
    st.subheader("Ajustes de Stock")
    st.caption("Solo administradores y supervisores pueden hacer ajustes. Motivo obligatorio.")

    prod_opts_adj = {p[0]: f"{p[2]} - Stock: {p[7] or 0:g}" for p in productos}
    prod_ids_adj = list(prod_opts_adj.keys())

    if not es_encargado():
        st.error("No tenés permisos para hacer ajustes de stock.")
    elif not productos:
        st.info("No hay productos cargados.")
    else:
        prod_sel = st.selectbox("Producto", options=prod_ids_adj, format_func=lambda pid: prod_opts_adj[pid], key="adj_prod")
        producto_id = prod_sel
        prod_info = next((p for p in productos if p[0] == producto_id), None)
        stock_actual = float(prod_info[7]) if prod_info else 0.0
        st.info(f"Stock actual: **{stock_actual:g}**")

        with st.form("ajuste_form"):
            stock_nuevo = st.number_input("Nuevo stock", min_value=0.0, value=stock_actual, step=1.0,
                                          key=f"adj_nuevo_{producto_id}_{stock_actual}")
            motivo = st.text_area("Motivo *", placeholder="Ej: Rotura, merma, inventario físico, error de carga...", height=100, key="adj_motivo")

            submitted = st.form_submit_button("Aplicar Ajuste", type="primary")
            if submitted:
                if not motivo.strip():
                    flash_error("El motivo es obligatorio.")
                else:
                    diff = stock_nuevo - stock_actual
                    if diff == 0:
                        flash_error("El stock no cambió.")
                    else:
                        try:
                            ok = db.crear_ajuste_stock(producto_id, stock_nuevo, motivo.strip(), st.session_state.user_id)
                        except sqlite3.IntegrityError:
                            ok = None
                        if ok:
                            flash_exito(f"Ajuste aplicado correctamente: de {stock_actual:g} a {stock_nuevo:g} ({diff:+g})")
                            st.rerun()
                        else:
                            flash_error("Error al aplicar ajuste.")

    st.divider()

    st.subheader("Historial de Ajustes")
    col_f1, col_f2, col_f3 = st.columns(3)
    with col_f1:
        fd = st.date_input("Desde", value=None, format="DD/MM/YYYY", key="adj_fd")
    with col_f2:
        fh = st.date_input("Hasta", value=None, format="DD/MM/YYYY", key="adj_fh")
    with col_f3:
        prod_filtro = st.selectbox("Filtrar producto", ["Todos"] + prod_ids_adj, format_func=lambda pid: prod_opts_adj.get(pid, "Todos") if pid != "Todos" else "Todos", key="adj_filtro_prod")

    if st.button("Buscar ajustes", key="adj_btn"):
        fd_str = fd.strftime("%Y-%m-%d") if fd else None
        fh_str = fh.strftime("%Y-%m-%d") if fh else None
        pid = prod_filtro if prod_filtro != "Todos" else None

        ajustes = db.get_ajustes_stock(limit=100, fecha_desde=fd_str, fecha_hasta=fh_str, producto_id=pid)

        if ajustes:
            data = []
            for a in ajustes:
                fecha_str = fechas.formatear_fecha_hora(a[7]) if a[7] else ""
                data.append({
                    "Fecha": fecha_str,
                    "Producto": a[8],
                    "Stock Ant.": a[2],
                    "Stock Nvo.": a[3],
                    "Diferencia": a[4],
                    "Motivo": a[5],
                    "Usuario": a[9]
                })
            st.dataframe(data, width="stretch", hide_index=True)
        else:
            st.info("No hay ajustes con esos filtros.")

with tab_precios:
    st.subheader("Aumento de Precios")
    proveedores = db.get_proveedores()
    prov_dict = {p[1]: p[0] for p in proveedores}
    if not proveedores:
        st.warning("No hay proveedores cargados.")
    else:
        modo = st.radio("Modalidad", ["General", "Parcial"], horizontal=True)
        prov_sel = st.selectbox("Proveedor", list(prov_dict.keys()), key="aum_prov")

        if modo == "General":
            porcentaje = st.number_input("Porcentaje de aumento (%)", min_value=0.0, step=0.5, format="%.1f", key="aum_pct_gen")
            if st.button("Aplicar a todos los productos", type="primary"):
                if porcentaje <= 0:
                    flash_error("Ingrese un porcentaje mayor a 0.")
                else:
                    try:
                        ok = db.aumentar_precios_proveedor(prov_dict[prov_sel], porcentaje)
                    except sqlite3.IntegrityError:
                        ok = False
                    if ok:
                        flash_exito(f"Aumento del {porcentaje}% aplicado a todos los productos de {prov_sel}.")
                        st.rerun()
                    else:
                        flash_error("Error al aplicar aumento.")

        else:
            busqueda = st.text_input("Buscar productos", placeholder="Ej: elaion, aceite, filtro...", key="aum_busqueda")
            productos_prov = db.get_productos_por_proveedor(
                prov_dict[prov_sel],
                busqueda if busqueda else None
            )
            if not productos_prov:
                st.info("No hay productos para este proveedor con ese filtro.")
            else:
                st.write(f"Productos encontrados: {len(productos_prov)}")
                seleccionados = []
                for pid, pnombre, pprecio, pstock in productos_prov:
                    if st.checkbox(f"{pnombre} - \\${pprecio:,.2f} - Stock: {pstock:g}", key=f"aum_chk_{pid}"):
                        seleccionados.append(pid)

                porcentaje = st.number_input("Porcentaje de aumento (%)", min_value=0.0, step=0.5, format="%.1f", key="aum_pct_par")
                if st.button("Aplicar a seleccionados", type="primary"):
                    if not seleccionados:
                        flash_error("Seleccione al menos un producto.")
                    elif porcentaje <= 0:
                        flash_error("Ingrese un porcentaje mayor a 0.")
                    else:
                        try:
                            cant = db.aumentar_precios_por_lista(seleccionados, porcentaje)
                        except sqlite3.IntegrityError:
                            cant = 0
                        if cant > 0:
                            flash_exito(f"Aumento del {porcentaje}% aplicado a {cant} producto(s).")
                            st.rerun()
                        else:
                            flash_error("Error al aplicar aumento.")
