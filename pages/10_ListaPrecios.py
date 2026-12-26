import streamlit as st
import database as db
import pandas as pd
from datetime import datetime
from lista_precios_pdf import generar_pdf
from sesion import requerir_login
from style import inject_global_css, get_logo_path

st.set_page_config(page_title="Lista de Precios", layout="wide")
inject_global_css()
requerir_login()

st.title("Lista de Precios")
st.caption("Productos activos con stock. Precios de venta. Actualizada automáticamente.")

productos = db.get_precios_para_lista()

if not productos:
    st.info("No hay productos con stock disponible para listar.")
    st.stop()


# --- Helper: agrupar por proveedor ---
def agrupar_por_proveedor(rows):
    grupos = {}
    for r in rows:
        prov = r[0] or "Sin proveedor"
        grupos.setdefault(prov, []).append(r)
    return grupos


# --- Vista previa en pantalla ---
grupos = agrupar_por_proveedor(productos)

col_info1, col_info2 = st.columns(2)
with col_info1:
    st.metric("Productos en lista", len(productos))
with col_info2:
    st.metric("Proveedores", len(grupos))

st.divider()

for proveedor, items in grupos.items():
    with st.expander(f"{proveedor} ({len(items)} productos)", expanded=False):
        data = []
        for p in items:
            data.append({
                "Código": p[2] or "-",
                "Producto": p[1],
                "Categoría": p[5] or "-",
                "Precio Venta": p[3],
                "Stock": p[4],
            })
        df = pd.DataFrame(data)
        st.dataframe(df, width="stretch", hide_index=True)

st.divider()

# --- Generación y descarga del PDF ---
pdf_bytes = generar_pdf(productos, get_logo_path())
fecha_archivo = datetime.now().strftime("%Y%m%d")

st.download_button(
    label="Descargar PDF",
    data=pdf_bytes,
    file_name=f"lista_precios_{fecha_archivo}.pdf",
    mime="application/pdf",
    width="stretch",
)
st.success(f"PDF generado: {len(productos)} productos de {len(grupos)} proveedores.")
