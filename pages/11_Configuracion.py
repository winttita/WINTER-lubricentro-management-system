import os

import streamlit as st

import database as db
import tickets as tk
from sesion import requerir_login
from style import flash_aviso, flash_error, flash_exito, inject_global_css, mostrar_flash

st.set_page_config(page_title="Configuración", layout="wide")
inject_global_css()
requerir_login()
mostrar_flash()

st.title("Configuración")

es_admin = st.session_state.user_rol == "admin"

# --- Impresora ---
st.subheader("Impresora térmica")
impresoras = tk.obtener_impresoras_disponibles()
guardada = db.get_config("impresora")
if guardada and guardada not in impresoras:
    st.warning(f"La impresora elegida (\"{guardada}\") no está instalada en esta PC.")
if impresoras:
    elegida = st.selectbox("Impresora para los tickets", [None] + impresoras,
                           index=impresoras.index(guardada) + 1 if guardada in impresoras else 0,
                           format_func=lambda i: i or "La predeterminada de Windows", key="conf_impresora")
    if elegida != (guardada if guardada in impresoras else None):
        db.set_config("impresora", elegida)
        flash_exito("Impresora guardada.")
        st.rerun()
    c1, c2 = st.columns(2)
    if c1.button("Imprimir prueba"):
        if not tk.imprimir_prueba():
            flash_error("No se pudo imprimir. Revisá que la impresora esté conectada y encendida.")
        flash_exito("Prueba enviada a la impresora.")
        st.rerun()
    if c2.button("Abrir cajón de dinero"):
        if not tk.abrir_cajon():
            flash_error("No se pudo abrir el cajón.")
        flash_exito("Orden de apertura enviada.")
        st.rerun()
else:
    st.warning("No se detectaron impresoras. Conectá la impresora e instalá su driver.")

if not es_admin:
    st.info("Usuarios y respaldos los maneja un administrador.")
    st.stop()

st.divider()

# --- Usuarios ---
st.subheader("Usuarios")
ROLES = {
    'admin': "Administrador: todo, incluso usuarios y respaldos",
    'supervisor': "Supervisor: vende, ajusta stock y anula operaciones",
    'operador': "Operador: vende y cobra",
}
with st.expander("Agregar usuario"):
    version = st.session_state.setdefault("usuario_form", 0)
    with st.form(f"nuevo_usuario_{version}"):
        c1, c2 = st.columns(2)
        nombre = c1.text_input("Nombre y apellido *")
        username = c2.text_input("Usuario para ingresar *")
        password = c1.text_input("Contraseña *", type="password")
        rol = c2.selectbox("Rol", list(ROLES), index=2, format_func=ROLES.get)
        if st.form_submit_button("Agregar usuario", type="primary"):
            ok, error = db.crear_usuario(username, password, nombre, rol)
            if not ok:
                flash_error(error)
            st.session_state.usuario_form += 1
            flash_exito(f"Usuario {username.strip()} creado.")
            st.rerun()

for uid, u_username, u_nombre, u_rol, u_activo in db.get_usuarios():
    with st.expander(f"{u_nombre} ({u_username}) - {u_rol}{'' if u_activo else ' - inactivo'}"):
        c1, c2, c3 = st.columns([2, 3, 1], vertical_alignment="bottom")
        nuevo_nombre = c1.text_input("Nombre", value=u_nombre, key=f"un_{uid}")
        nuevo_rol = c2.selectbox("Rol", list(ROLES), index=list(ROLES).index(u_rol), format_func=ROLES.get,
                                 key=f"ur_{uid}")
        activo = c3.checkbox("Activo", value=bool(u_activo), key=f"ua_{uid}")
        if st.button("Guardar", key=f"us_{uid}"):
            ok, error = db.actualizar_usuario(uid, nuevo_nombre, nuevo_rol, activo)
            if not ok:
                flash_error(error)
            if uid == st.session_state.user_id:
                st.session_state.user_nombre = nuevo_nombre.strip()
                st.session_state.user_rol = nuevo_rol
            flash_exito("Usuario actualizado.")
            st.rerun()
        if uid != st.session_state.user_id:
            c4, c5 = st.columns([3, 1], vertical_alignment="bottom")
            clave = c4.text_input("Nueva contraseña", type="password", key=f"up_{uid}")
            if c5.button("Cambiar contraseña", key=f"upb_{uid}"):
                motivo = db.validar_password_nueva(clave)
                if motivo:
                    flash_error(motivo)
                if not db.cambiar_password(uid, clave):
                    flash_error("No se pudo cambiar la contraseña.")
                flash_exito(f"Contraseña de {u_username} actualizada.")
                st.rerun()

st.divider()

# --- Respaldos ---
st.subheader("Respaldos")
st.caption("El sistema guarda un respaldo por día y conserva los últimos 30 en esta PC. "
           "Configurá también una carpeta externa: si se rompe el disco, es la única copia que queda.")

carpeta = st.text_input("Carpeta externa (pendrive, OneDrive o Google Drive)",
                        value=db.get_config("carpeta_respaldo", ""), placeholder=r"Ej: E:\Respaldos",
                        key="conf_carpeta")
if st.button("Guardar carpeta"):
    db.set_config("carpeta_respaldo", carpeta.strip().strip('"'))
    if not carpeta.strip():
        flash_aviso("Sin carpeta externa: los respaldos quedan solo en esta PC.")
        st.rerun()
    ruta = db.backup_db()
    if db.copiar_backup_externo(os.path.basename(ruta)):
        flash_exito("Carpeta guardada. Ya hay un respaldo copiado ahí.")
    else:
        flash_aviso("La carpeta se guardó, pero ahora no se puede escribir en ella. Revisá que exista.")
    st.rerun()

if st.button("Crear respaldo ahora"):
    ruta = db.backup_db()
    if not ruta:
        flash_error("No se pudo crear el respaldo.")
    if db.copiar_backup_externo(os.path.basename(ruta)) is False:
        flash_aviso("El respaldo se creó en esta PC, pero no se pudo copiar a la carpeta externa.")
    flash_exito("Respaldo creado.")
    st.rerun()

respaldos = {b["nombre"]: b for b in db.listar_backups()}
if respaldos:
    with st.expander(f"Restaurar un respaldo ({len(respaldos)} disponibles)"):
        st.warning("Restaurar reemplaza todos los datos actuales por los del respaldo. "
                   "Antes se guarda una copia de los datos actuales, por si hay que volver.")
        nombre_respaldo = st.selectbox(
            "Respaldo", list(respaldos), key="conf_respaldo",
            format_func=lambda n: f"{respaldos[n]['fecha']:%d/%m/%Y %H:%M} - {respaldos[n]['bytes'] / 1024:,.0f} KB")
        confirmado = st.checkbox("Entiendo que se pierde lo cargado después de esa fecha", key="conf_restaurar")
        if st.button("Restaurar", type="primary", disabled=not confirmado):
            ok, error = db.restaurar_backup(nombre_respaldo)
            if not ok:
                flash_error(error)
            flash_exito("Respaldo restaurado. Ingresá de nuevo.")
            st.rerun()
