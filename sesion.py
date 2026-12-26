"""Inicio de sesión compartido por todas las páginas.

Streamlit pierde st.session_state al recargar el navegador. Para no cerrar la
sesión con F5 se guarda un token en una cookie y su hash en la base de datos.
"""
import json

import streamlit as st

import database as db
import style

COOKIE = "lubricentro_sesion"


def _escribir_cookie(valor, segundos):
    cookie = f"{COOKIE}={valor}; path=/; max-age={segundos}; SameSite=Strict"
    st.html(f"<script>document.cookie = {json.dumps(cookie)};</script>",
            unsafe_allow_javascript=True)


def _cargar_usuario(user, token=None):
    st.session_state.logged_in = True
    st.session_state.user_id = user["user_id"]
    st.session_state.user_nombre = user["nombre"]
    st.session_state.user_rol = user["rol"]
    st.session_state.user_username = user["username"]
    st.session_state.token = token


def _limpiar_usuario():
    for clave in ("logged_in", "user_id", "user_nombre", "user_rol", "user_username", "token",
                  "debe_cambiar_password", "venta_items"):
        st.session_state.pop(clave, None)


def _abrir_sesion(user):
    token = db.crear_sesion(user["user_id"])
    _cargar_usuario(user, token)
    st.session_state.cookie_pendiente = (token, int(db.DURACION_SESION.total_seconds()))


def cerrar_sesion():
    db.cerrar_sesion(st.session_state.get("token"))
    _limpiar_usuario()
    st.session_state.cookie_pendiente = ("", 0)


def es_encargado():
    """Admin y supervisor pueden ajustar stock y anular operaciones."""
    return st.session_state.get("user_rol") in ("admin", "supervisor")


def renovar_sesion_tras_cambio_de_password():
    """Cambiar la contraseña cierra todas las sesiones: abre una nueva para esta pantalla."""
    _abrir_sesion({
        "user_id": st.session_state.user_id,
        "nombre": st.session_state.user_nombre,
        "rol": st.session_state.user_rol,
        "username": st.session_state.user_username,
    })


def _mostrar_login():
    logo = style.get_logo_path()
    if logo:
        st.image(logo, width=250)
    st.markdown("## Centro Automotor WINTER")
    st.markdown("### Iniciar sesión")
    style.mostrar_flash()
    st.divider()

    col_login, _ = st.columns([2, 3])
    with col_login:
        with st.form("login_form"):
            username = st.text_input("Usuario")
            password = st.text_input("Contraseña", type="password")
            if st.form_submit_button("Ingresar", type="primary", width="stretch"):
                if not username or not password:
                    st.error("Ingresá usuario y contraseña.")
                    return
                user = db.verificar_login(username.strip(), password)
                if user is None:
                    st.error("Credenciales incorrectas o usuario inactivo.")
                    return
                if password == db.PASSWORD_INICIAL:
                    # Sin sesión guardada hasta que elija una contraseña propia.
                    _cargar_usuario(user)
                    st.session_state.debe_cambiar_password = True
                else:
                    _abrir_sesion(user)
                st.rerun()


def _mostrar_cambio_obligatorio():
    st.markdown("## Elegí una contraseña nueva")
    st.info("La contraseña inicial es pública. Para seguir usando el sistema hay que cambiarla.")
    with st.form("cambio_obligatorio"):
        nueva = st.text_input("Nueva contraseña", type="password")
        repetida = st.text_input("Repetir contraseña", type="password")
        if st.form_submit_button("Guardar y continuar", type="primary"):
            motivo = db.validar_password_nueva(nueva)
            if nueva != repetida:
                st.error("Las contraseñas no coinciden.")
            elif motivo:
                st.error(motivo)
            elif db.cambiar_password(st.session_state.user_id, nueva):
                st.session_state.debe_cambiar_password = False
                renovar_sesion_tras_cambio_de_password()
                st.rerun()
            else:
                st.error("No se pudo guardar la contraseña.")


def requerir_login():
    """Detiene la página si no hay un usuario identificado."""
    db.asegurar_esquema()

    if st.session_state.get("cookie_pendiente"):
        _escribir_cookie(*st.session_state.pop("cookie_pendiente"))

    token = st.session_state.get("token")
    if token and db.obtener_sesion(token) is None:
        # Venció, o un administrador desactivó al usuario.
        _limpiar_usuario()

    if not st.session_state.get("logged_in"):
        token = st.context.cookies.get(COOKIE)
        guardada = db.obtener_sesion(token)
        if guardada is None:
            _mostrar_login()
            st.stop()
        _cargar_usuario(guardada, token)
        st.session_state.venta_items = guardada["carrito"]

    if st.session_state.get("debe_cambiar_password"):
        _mostrar_cambio_obligatorio()
        st.stop()
