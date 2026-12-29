import os

import streamlit as st

import errores

LOGO_FILENAME = "centro_automotor.png"


def get_logo_path():
    """Devuelve la ruta absoluta del logo si existe, o None.

    Busca en el directorio de trabajo actual y en el directorio de este
    modulo (cubre el layout empaquetado donde el png queda junto al exe).
    """
    candidates = [
        os.path.join(os.getcwd(), LOGO_FILENAME),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), LOGO_FILENAME),
    ]
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate
    return None


def inject_global_css():
    """Inyecta CSS para ocultar el mensaje 'Press Enter to submit form' de Streamlit.

    Todas las pantallas la llaman al inicio, por eso tambien activa el registro
    de errores.
    """
    errores.activar()
    st.markdown("""
    <style>
    /* Ocultar 'Press Enter to submit form' en formularios */
    div[data-testid="stForm"] small { display: none !important; }
    /* Streamlit 1.30+ usa .st-emotion-cache-* */
    .st-emotion-cache-1v0p1ee, .st-emotion-cache-ll22cq { display: none !important; }
    </style>
    """, unsafe_allow_html=True)


def _flash(tipo, mensaje):
    st.session_state.setdefault("flash", []).append((tipo, mensaje))


def flash_exito(mensaje):
    """Guarda un mensaje de exito para mostrar en el proximo render."""
    _flash("success", mensaje)
    st.toast(mensaje)


def flash_aviso(mensaje):
    """Guarda una advertencia para mostrar en el proximo render."""
    _flash("warning", mensaje)


def flash_error(mensaje):
    """Guarda un mensaje de error y fuerza el rerun para mostrarlo.

    No usar dentro de un callback de widget: ahi alcanza con flash_error_callback.
    """
    _flash("error", mensaje)
    st.rerun()


def flash_error_callback(mensaje):
    """Igual que flash_error, para callbacks (Streamlit ya vuelve a ejecutar la pagina)."""
    _flash("error", mensaje)


def mostrar_flash():
    """Muestra los mensajes pendientes y los limpia.

    El contenedor existe siempre: si apareciera y desapareciera con el mensaje, los
    elementos de abajo cambiarían de lugar y los desplegables abiertos se cerrarían.
    """
    with st.container():
        for tipo, mensaje in st.session_state.pop("flash", []):
            {"success": st.success, "warning": st.warning, "error": st.error}[tipo](mensaje)


def etiquetas_clientes(clientes):
    """Devuelve {id: etiqueta}. Si hay nombres repetidos agrega telefono y numero."""
    nombres = [c[1].strip().casefold() for c in clientes]
    etiquetas = {}
    for c in clientes:
        etiqueta = c[1]
        if nombres.count(c[1].strip().casefold()) > 1:
            etiqueta += f" - {c[2] or 'sin tel.'} (N.º {c[0]})"
        if len(c) > 4 and not c[4]:
            etiqueta += " (inactivo)"
        etiquetas[c[0]] = etiqueta
    return etiquetas
