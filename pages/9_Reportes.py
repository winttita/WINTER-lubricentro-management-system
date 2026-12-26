from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

import database as db
import fechas
from sesion import requerir_login
from style import inject_global_css
from tickets import metodo_pago_nombre

st.set_page_config(page_title="Reportes", layout="wide")
inject_global_css()
requerir_login()

st.title("Reportes")

hoy = datetime.now().date()
PERIODOS = {
    "Hoy": hoy,
    "Últimos 7 días": hoy - timedelta(days=6),
    "Últimos 30 días": hoy - timedelta(days=29),
    "Este mes": hoy.replace(day=1),
    "Todo": None,
}
st.sidebar.header("Filtros")
periodo = st.sidebar.selectbox("Período", list(PERIODOS), key="rep_periodo")
desde = PERIODOS[periodo]
fd = desde.isoformat() if desde else None
fh = hoy.isoformat() if desde else None

DINERO = st.column_config.NumberColumn(format="$ %.2f")


def tabla(df, dinero=()):
    st.dataframe(df, width="stretch", hide_index=True,
                 column_config={columna: DINERO for columna in dinero})


tab_ventas, tab_inventario, tab_ingr_egr, tab_cc = st.tabs(
    ["Ventas", "Inventario", "Ingresos y egresos", "Cuenta corriente"])

with tab_ventas:
    st.subheader(f"Ventas - {periodo}")
    st.caption("No incluye ventas anuladas ni órdenes de servicio.")
    filas = db.get_reporte_ventas_detallado(fecha_desde=fd, fecha_hasta=fh)
    if filas:
        # f: (id, fecha, tipo, punto_venta, numero, subtotal, iva, total, metodo, cliente,
        #     producto_id, producto, cantidad, precio, subtotal_item)
        # Hay una fila por producto: el total de cada venta se cuenta una sola vez.
        ventas = {f[0]: f for f in filas}
        c1, c2, c3 = st.columns(3)
        c1.metric("Ventas", len(ventas))
        c2.metric("Unidades vendidas", f"{sum(f[12] for f in filas):g}")
        c3.metric("Total vendido", f"${sum(v[7] for v in ventas.values()):,.2f}")

        por_metodo = {}
        for v in ventas.values():
            por_metodo[v[8]] = por_metodo.get(v[8], 0) + v[7]
        st.markdown("#### Por método de pago")
        tabla(pd.DataFrame([{"Método": metodo_pago_nombre(m), "Total": t} for m, t in por_metodo.items()]), ["Total"])

        st.markdown("#### Detalle por producto vendido")
        tabla(pd.DataFrame([{
            "Fecha": fechas.formatear_fecha_hora(f[1]),
            "Comprobante": f"{f[2].replace('_', ' ').upper()} {f[3]}-{f[4]:08d}",
            "Cliente": f[9] or "Consumidor Final",
            "Producto": f[11],
            "Cantidad": f[12],
            "Precio": f[13],
            "Subtotal": f[14],
            "Método": metodo_pago_nombre(f[8]),
            "Total de la venta": f[7],
        } for f in filas]), ["Precio", "Subtotal", "Total de la venta"])
    else:
        st.info("No hay ventas en el período seleccionado.")

with tab_inventario:
    st.subheader("Inventario actual")
    inventario = db.get_reporte_inventario()
    if inventario:
        df = pd.DataFrame(inventario, columns=[
            "ID", "Nombre", "Stock actual", "Stock mínimo", "Precio costo", "Precio venta",
            "Categoría", "Valor costo", "Valor venta",
        ]).drop(columns="ID")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Productos activos", len(df))
        c2.metric("Unidades en stock", f"{df['Stock actual'].sum():g}")
        c3.metric("Valor al costo", f"${df['Valor costo'].sum():,.2f}")
        c4.metric("Valor a la venta", f"${df['Valor venta'].sum():,.2f}")
        tabla(df, ["Precio costo", "Precio venta", "Valor costo", "Valor venta"])
        st.markdown("#### Productos en stock crítico")
        bajos = df[df["Stock actual"] <= df["Stock mínimo"]][["Nombre", "Stock actual", "Stock mínimo"]]
        if bajos.empty:
            st.success("Todos los productos están por encima del stock mínimo.")
        else:
            tabla(bajos)
    else:
        st.info("No hay productos activos.")

with tab_ingr_egr:
    st.subheader(f"Ingresos y egresos - {periodo}")
    ingresos, egresos = db.get_reporte_ingresos_egresos(fecha_desde=fd, fecha_hasta=fh)
    total_ingresos = sum(i[1] or 0 for i in ingresos)
    total_egresos = sum(e[2] or 0 for e in egresos)
    balance = total_ingresos - total_egresos
    c1, c2, c3 = st.columns(3)
    c1.metric("Ingresos", f"${total_ingresos:,.2f}")
    c2.metric("Egresos", f"${total_egresos:,.2f}")
    c3.metric("Balance", f"{'-' if balance < 0 else ''}${abs(balance):,.2f}")
    st.caption("Incluye lo vendido a cuenta corriente y las órdenes pendientes de cobro, aunque todavía no "
               "se hayan cobrado. Los egresos son las compras a proveedores con IVA.")

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("#### Ingresos (ventas y órdenes de servicio)")
        if ingresos:
            tabla(pd.DataFrame([{"Fecha": fechas.formatear_fecha_hora(i[2]), "Concepto": i[0], "Monto": i[1]}
                                for i in ingresos]), ["Monto"])
        else:
            st.info("Sin ingresos en el período.")
    with col2:
        st.markdown("#### Egresos (compras de stock)")
        if egresos:
            tabla(pd.DataFrame([{"Fecha": fechas.formatear_fecha_hora(e[3]), "Producto": e[0],
                                 "Cantidad": e[1], "Monto": e[2]} for e in egresos]), ["Monto"])
        else:
            st.info("Sin egresos en el período.")

with tab_cc:
    st.subheader("Clientes con deuda")
    deudores = db.get_clientes_con_deuda()
    if deudores:
        tabla(pd.DataFrame([{
            "Cliente": d[1], "Teléfono": d[2] or "-", "Deuda": d[4], "Días sin movimientos": d[5] or 0,
            "Último movimiento": fechas.formatear_fecha_hora(d[6]),
        } for d in deudores]), ["Deuda"])
        st.caption("El detalle de cada cliente está en Cuenta Corriente.")
    else:
        st.info("No hay clientes con deuda.")
