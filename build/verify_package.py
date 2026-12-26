"""
Verifica un paquete de release ya extraido: abre cada pantalla de la app.

Uso (con el Python del propio paquete):
    runtime/python.exe build/verify_package.py <directorio del paquete>

Ejecuta app.py y todas las paginas usando solo los archivos del paquete, con
una base de datos temporal. Devuelve 1 si alguna pantalla lanza una excepcion.
"""
import os
import sys
import tempfile
import time
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 2:
        print("Uso: verify_package.py <directorio del paquete>")
        return 2
    root = Path(sys.argv[1]).resolve()
    app_dir = root / "app"

    # Base temporal: nunca se usan los datos reales del usuario.
    data_dir = tempfile.mkdtemp(prefix="lubricentro_verify_")
    os.environ["APPDATA"] = data_dir
    os.environ["XDG_DATA_HOME"] = data_dir
    # La verificacion no debe figurar como un uso real del sistema.
    os.environ["LUBRICENTRO_SIN_ENVIO"] = "1"

    # Mismas rutas de importacion que `python -m streamlit run app/app.py`.
    sys.path[0] = str(root)
    sys.path.insert(0, str(app_dir))
    os.chdir(data_dir)

    import database as db
    from streamlit.testing.v1 import AppTest

    if app_dir not in Path(db.__file__).resolve().parents:
        print(f"database.py no se cargo desde el paquete: {db.__file__}")
        return 1

    # Datos minimos para que las paginas no se detengan por falta de carga.
    db.init_db()
    db.add_categoria("Prueba")
    db.add_proveedor("Prueba", "", "", "Contado")
    db.add_producto("1", "Prueba", "", 1, 1, "Entero", 1, 1, 2, stock_inicial=5)
    db.add_cliente("Prueba", "", "")
    db.add_vehiculo(1, "AA000AA", "", "", 2020)
    db.add_servicio("Prueba", 1)

    pages = sorted((app_dir / "pages").glob("*.py"))
    if not pages:
        print("El paquete no contiene paginas.")
        return 1

    fallas = 0
    for script in [app_dir / "app.py", *pages]:
        at = AppTest.from_file(str(script), default_timeout=60)
        at.session_state["logged_in"] = True
        at.session_state["user_id"] = 1
        at.session_state["user_nombre"] = "Prueba"
        at.session_state["user_username"] = "admin"
        at.session_state["user_rol"] = "admin"
        # Evita la consulta a GitHub durante la verificacion.
        at.session_state["_update_check_cache"] = {"info": None, "timestamp": time.time()}
        at.run()
        if at.exception:
            fallas += 1
            print(f"FALLA {script.name}: {at.exception[0].message}")
        else:
            print(f"OK    {script.name}")

    print(f"{len(pages) + 1 - fallas} de {len(pages) + 1} pantallas abren correctamente.")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
