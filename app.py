import os
import time

import streamlit as st

import database as db
import fechas
import style
import errores
import updater
from sesion import cerrar_sesion, renovar_sesion_tras_cambio_de_password, requerir_login

st.set_page_config(page_title="Centro Automotor WINTER", page_icon="🔧", layout="wide")
style.inject_global_css()
requerir_login()
style.mostrar_flash()

SEGUNDOS_ENTRE_CONSULTAS = 3600


@st.cache_data(ttl=SEGUNDOS_ENTRE_CONSULTAS, show_spinner=False)
def buscar_actualizacion():
    """Consulta GitHub una vez por hora. Devuelve (info, error)."""
    try:
        return updater.check_for_update(), None
    except updater.UpdateError as e:
        return None, str(e)


def instalar_actualizacion(info):
    """Descarga y prepara la versión nueva, y cierra la app para que el launcher la instale."""
    asset = updater.find_asset({"assets": info["assets"]})
    if not asset:
        style.flash_error("La versión publicada todavía no tiene el archivo de instalación. "
                          "Probá en unos minutos.")
    with st.status("Preparando la actualización...", expanded=True) as estado:
        barra = st.progress(0.0)

        def progreso(descargado, total):
            total = total or asset.get("size")
            if total:
                barra.progress(min(descargado / total, 1.0),
                               text=f"{descargado / 1024 / 1024:.0f} de {total / 1024 / 1024:.0f} MB")

        try:
            db.backup_db()
            updater.preparar_actualizacion(asset, info["latest_version"], progreso,
                                           lambda texto: estado.update(label=texto))
        except (updater.UpdateError, OSError) as e:
            errores.registrar(e)
            estado.update(label="No se pudo actualizar", state="error")
            st.error(f"{e}. El sistema sigue funcionando con la versión actual.")
            return
        estado.update(label="Instalando la versión nueva", state="complete")
    st.success("El sistema se cierra y se vuelve a abrir solo, en otra pestaña, en uno o dos minutos. "
               "No apagues la PC. Después podés cerrar esta pestaña.")
    time.sleep(3)  # da tiempo a que el navegador muestre el mensaje
    os._exit(0)


# Un respaldo por día. Si falla, la app abre igual y avisa.
try:
    db.backup_diario()
    respaldo_ok = True
except Exception as e:
    errores.registrar(e)
    respaldo_ok = False
    st.warning(f"No se pudo crear el respaldo de hoy: {e}")
if respaldo_ok and st.session_state.user_rol == "admin":
    respaldos = db.listar_backups()
    if respaldos and db.copiar_backup_externo(respaldos[0]["nombre"]) is False:
        st.warning("No se pudo copiar el respaldo a la carpeta externa. "
                   "Revisá que el pendrive o la carpeta estén disponibles, en Configuración.")

logo = style.get_logo_path()
if logo:
    st.image(logo, width=300)
st.title("Centro Automotor WINTER")
st.markdown(f"Bienvenido, **{st.session_state.user_nombre}**")

with st.sidebar:
    st.markdown(f"**{st.session_state.user_nombre}**")
    st.caption(f"Rol: {st.session_state.user_rol}")
    if st.button("Cerrar sesión", width="stretch"):
        cerrar_sesion()
        st.rerun()

    with st.expander("Cambiar contraseña"):
        with st.form("change_password_form", clear_on_submit=True):
            actual = st.text_input("Contraseña actual", type="password", key="curr_pw")
            nueva = st.text_input("Nueva contraseña", type="password", key="new_pw")
            repetida = st.text_input("Confirmar nueva contraseña", type="password", key="conf_pw")
            if st.form_submit_button("Cambiar", width="stretch"):
                motivo = db.validar_password_nueva(nueva)
                if not actual or not nueva or not repetida:
                    st.error("Completá todos los campos.")
                elif nueva != repetida:
                    st.error("Las contraseñas nuevas no coinciden.")
                elif motivo:
                    st.error(motivo)
                elif db.verificar_login(st.session_state.user_username, actual) is None:
                    st.error("La contraseña actual es incorrecta.")
                elif db.cambiar_password(st.session_state.user_id, nueva):
                    renovar_sesion_tras_cambio_de_password()
                    style.flash_exito("Contraseña actualizada correctamente.")
                    st.rerun()
                else:
                    st.error("Error al actualizar la contraseña.")

    st.divider()
    st.caption(f"Versión {updater.APP_VERSION}")
    info, error = buscar_actualizacion()
    error_instalacion = updater.ultimo_error()
    if error_instalacion:
        st.error(f"La última actualización no se instaló. {error_instalacion}")
    if info:
        st.warning(f"Actualización disponible: **v{info['latest_version']}**")
        if not updater.instalable():
            st.markdown(f"[Ver la versión nueva]({info['release_url']})")
        elif st.button("Actualizar ahora", type="primary", width="stretch"):
            instalar_actualizacion(info)
    elif error:
        st.caption("No se pudo consultar si hay actualizaciones. Revisá la conexión a internet.")
    else:
        st.caption("Tenés la última versión.")
    if not info and st.button("Buscar actualizaciones", width="stretch"):
        buscar_actualizacion.clear()
        st.rerun()

if not db.get_caja_abierta():
    st.info("La caja está cerrada. Abrila desde Caja antes de empezar a vender.")

st.divider()

productos = db.get_productos()
col1, col2, col3 = st.columns(3)
col1.metric("Productos activos", len(productos))
col2.metric("Valor del inventario (precio de venta)",
            f"${sum((p[10] or 0) * (p[7] or 0) for p in productos):,.2f}")
col3.metric("Productos en stock crítico", sum(1 for p in productos if (p[7] or 0) <= (p[8] or 0)))

st.divider()

st.subheader("Últimos movimientos de stock")
movimientos = db.get_movimientos(limit=5)
if movimientos:
    # m: (id, producto_id, tipo, cantidad, fecha, motivo, producto_nombre)
    st.dataframe([{
        "Fecha": fechas.formatear_fecha_hora(m[4]),
        "Producto": m[6],
        "Tipo": m[2].replace("_", " ").capitalize(),
        "Cantidad": m[3],
        "Motivo": m[5] or "-",
    } for m in movimientos], width="stretch", hide_index=True)
else:
    st.info("No hay movimientos recientes.")

st.divider()

st.subheader("Secciones")
st.markdown("""
- **Ventas**: punto de venta, historial, reimpresión y anulación
- **Caja**: apertura, movimientos y cierre del día
- **Órdenes**: órdenes de servicio y cobro de pendientes
- **Cuenta Corriente**: saldos y pagos de clientes
- **Productos** y **Stock**: alta de productos, inventario, ajustes y aumentos de precio
- **Compras**: compras a proveedores
- **Reportes** y **Lista de Precios**
- **Gestión**: clientes, vehículos, proveedores y servicios
- **Configuración**: impresora, usuarios y respaldos
""")
