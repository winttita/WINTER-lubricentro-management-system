"""Los tests nunca deben tocar la base ni los respaldos reales del usuario."""
import os
import tempfile

import pytest

_datos = tempfile.mkdtemp(prefix="lubricentro_tests_")
os.environ["XDG_DATA_HOME"] = _datos
os.environ["APPDATA"] = _datos


@pytest.fixture
def local(tmp_path, monkeypatch):
    """Base nueva y vacía en una carpeta temporal. Devuelve el módulo database."""
    import database
    monkeypatch.setattr(database, "DB_NAME", str(tmp_path / "lubricentro.db"))
    monkeypatch.setattr(database, "BACKUP_DIR", str(tmp_path / "backups"))
    database.init_db()
    database.add_categoria("Aceites")
    database.add_proveedor("Proveedor", "", "", "Contado")
    database.add_producto("779001", "Aceite Sintético 5W30", "", 1, 1, "Entero", 2, 100, 1000, stock_inicial=10)
    database.add_producto("779002", "Filtro de aire", "", 1, 1, "Entero", 2, 50, 500, stock_inicial=10)
    database.add_producto("F0001", "Aceite suelto", "", 1, 1, "Fraccionable", 1, 10, 200, stock_inicial=5.5)
    database.add_producto("779004", "Sin precio", "", 1, 1, "Entero", 1, 10, 0, stock_inicial=5)
    database.add_cliente("Ana", "111", "")
    database.add_vehiculo(1, "AA000AA", "Fiat", "Uno", 2010)
    database.add_servicio("Cambio de aceite", 3000)
    return database
