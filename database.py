import sqlite3
import os
import sys
import logging
import math
import json
from datetime import datetime, timedelta
import shutil
import hashlib
import secrets
import unicodedata

# Adapter for datetime -> ISO 8081 string to avoid deprecation warning in Python 3.12+
sqlite3.register_adapter(datetime, lambda val: val.isoformat())

# --- Resolución de rutas de datos de usuario -------------------------------
#
# La DB y los backups viven FUERA del directorio de instalación, en una
# carpeta de datos de usuario por SO. Esto evita que `tar -xf` durante una
# actualización pise la DB del usuario si el zip trae por error un archivo
# `lubricentro.db` de ejemplo.
#
# Contrato: DB_NAME y BACKUP_DIR son strings (rutas absolutas). Si un test
# o debug quiere usar otra ruta, hace monkeypatch/assigna DB_NAME directamente;
# get_connection() y backup_db() los respetan.
DATA_DIR_NAME = "LubricentroWinter"


def _user_data_dir() -> str:
    """Devuelve el directorio de datos de usuario (absoluto) por SO.

    Windows: %APPDATA%\\LubricentroWinter
    macOS:   ~/Library/Application Support/LubricentroWinter
    Linux:   $XDG_DATA_HOME/LubricentroWinter o ~/.local/share/LubricentroWinter
    """
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, DATA_DIR_NAME)
    if sys.platform == "darwin":
        return os.path.expanduser(f"~/Library/Application Support/{DATA_DIR_NAME}")
    # Linux / otros
    xdg = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(xdg, DATA_DIR_NAME)


def _resolve_data_paths() -> tuple[str, str]:
    """Calcula DB_NAME y BACKUP_DIR absolutos. Crea el dir si no existe.
    Devuelve (db_name, backup_dir)."""
    data_dir = _user_data_dir()
    os.makedirs(data_dir, exist_ok=True)
    db_name = os.path.join(data_dir, "lubricentro.db")
    backup_dir = os.path.join(data_dir, "backups")
    return db_name, backup_dir


DB_NAME, BACKUP_DIR = _resolve_data_paths()


def _migrate_legacy_db_location() -> None:
    """Mueve lubricantro.db (y backups/) desde el directorio del script/app
    (legacy) al nuevo dir de datos de usuario. Idempotente: solo mueve si
    el destino no existe. Llamado desde init_db() al primer arranque.
    No mueve si DB_NAME fue monkey-patched (tests/debug).
    """
    try:
        resolved_db, resolved_backup = _resolve_data_paths()
    except Exception:
        return
    if DB_NAME != resolved_db:
        # Alguien (test/debug) sobrescribió DB_NAME — no migrar.
        return
    # Directorio legacy: junto al script database.py (que está en ROOT del
    # paquete) o junto al .exe empaquetado. En ambos casos dirname(__file__).
    legacy_dir = os.path.dirname(os.path.abspath(__file__))
    legacy_db = os.path.join(legacy_dir, "lubricentro.db")
    legacy_backups = os.path.join(legacy_dir, "backups")
    try:
        if os.path.exists(legacy_db) and not os.path.exists(resolved_db):
            shutil.move(legacy_db, resolved_db)
            logging.warning(
                "DB migrada de %s a %s", legacy_db, resolved_db
            )
        # Mover también backups/ legacy si existe y no hay backups nuevos
        if os.path.isdir(legacy_backups) and not os.path.isdir(resolved_backup):
            shutil.move(legacy_backups, resolved_backup)
    except OSError as e:
        logging.warning("Migración de DB legacy falló (no crítico): %s", e)


# Tasa de IVA configurable (Argentina: 21%).
IVA_TASA = 0.21

# Tipos de comprobante válidos para ventas.
TIPOS_COMPROBANTE_VALIDOS = {'factura_a', 'factura_b', 'factura_c', 'ticket'}

# Métodos de pago válidos.
METODOS_PAGO_VALIDOS = {'efectivo', 'tarjeta', 'transferencia', 'cuenta_corriente'}

# Métodos en los que entra dinero en el momento. Solo el efectivo cambia el saldo de caja.
METODOS_COBRO = ('efectivo', 'tarjeta', 'transferencia')

# Una orden puede quedar pendiente y cobrarse al entregar el vehículo.
ORDEN_PENDIENTE = 'pendiente'

ROLES_VALIDOS = ('admin', 'supervisor', 'operador')

# Clave del usuario admin inicial. Es pública: la app obliga a cambiarla.
PASSWORD_INICIAL = "winter1234"
PASSWORD_LARGO_MINIMO = 6

# Decimales con los que se guarda el stock.
DECIMALES_CANTIDAD = 6

DURACION_SESION = timedelta(hours=12)

TIPOS_MOVIMIENTO_CAJA = (
    'apertura', 'cierre', 'ajuste', 'ingreso_venta', 'cobro_orden', 'cobro_cc', 'anulacion',
)

def _redondear_cantidad(valor):
    """Quita el residuo de la suma binaria (0.3 - 0.1 - 0.1 = 0.0999...).
    Sin esto, el último resto de un producto suelto figura como insuficiente."""
    return round(valor, DECIMALES_CANTIDAD)


def _num_finito(valor):
    """Valida que valor sea un numero finito (rechaza NaN, Inf y no numericos)."""
    try:
        return math.isfinite(float(valor))
    except (ValueError, TypeError):
        return False

def normalizar_texto(texto):
    """Devuelve el texto en minúsculas y sin acentos, para comparar búsquedas."""
    if texto is None:
        return ""
    descompuesto = unicodedata.normalize("NFKD", str(texto))
    return "".join(c for c in descompuesto if not unicodedata.combining(c)).casefold().strip()


def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.create_function("norm", 1, normalizar_texto, deterministic=True)
    # Enable foreign key constraints
    conn.execute("PRAGMA foreign_keys = ON")
    # Configurar busy_timeout para evitar "database is locked" bajo concurrencia
    conn.execute("PRAGMA busy_timeout = 10000")
    return conn

def _version_esquema():
    """Versión del esquema de la base actual, o None si la base está vacía."""
    if not os.path.exists(DB_NAME) or os.path.getsize(DB_NAME) == 0:
        return None
    conn = get_connection()
    try:
        tablas = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if 'productos' not in tablas:
            return None
        if '_schema_version' not in tablas:
            return 0
        return conn.execute("SELECT MAX(version) FROM _schema_version").fetchone()[0] or 0
    finally:
        conn.close()


def _agregar_columnas(conn, tabla, columnas):
    """Agrega a una tabla las columnas que todavía no tiene."""
    existentes = {r[1] for r in conn.execute(f"PRAGMA table_info({tabla})")}
    for nombre, definicion in columnas.items():
        if nombre not in existentes:
            conn.execute(f"ALTER TABLE {tabla} ADD COLUMN {nombre} {definicion}")
    conn.commit()


def _migrar_movimientos_caja(conn):
    """Agrega metodo_pago y los tipos nuevos. SQLite no permite cambiar un CHECK:
    hay que recrear la tabla. Todo ocurre en una transacción."""
    columnas = {r[1] for r in conn.execute("PRAGMA table_info(movimientos_caja)")}
    if 'metodo_pago' in columnas:
        return
    conn.commit()
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("ALTER TABLE movimientos_caja RENAME TO movimientos_caja_old")
        conn.execute(_SQL_MOVIMIENTOS_CAJA)
        conn.execute("""
            INSERT INTO movimientos_caja (id, caja_id, tipo, monto, saldo_anterior, saldo_nuevo,
                                          observacion, creado_en, usuario_id)
            SELECT id, caja_id, tipo, monto, saldo_anterior, saldo_nuevo,
                   observacion, creado_en, usuario_id
            FROM movimientos_caja_old
        """)
        conn.execute("DROP TABLE movimientos_caja_old")
        conn.commit()
    except Exception:
        conn.rollback()
        raise


_SQL_MOVIMIENTOS_CAJA = f"""
    CREATE TABLE IF NOT EXISTS movimientos_caja (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        caja_id INTEGER NOT NULL,
        tipo TEXT NOT NULL CHECK(tipo IN ({', '.join(repr(t) for t in TIPOS_MOVIMIENTO_CAJA)})),
        monto REAL NOT NULL,
        saldo_anterior REAL NOT NULL,
        saldo_nuevo REAL NOT NULL,
        observacion TEXT,
        creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        usuario_id INTEGER NOT NULL,
        metodo_pago TEXT,
        FOREIGN KEY (caja_id) REFERENCES caja(id),
        FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
    )
"""

VERSION_ESQUEMA = 3

_esquema_listo = set()


def asegurar_esquema():
    """Ejecuta init_db una sola vez por proceso y por base."""
    if DB_NAME not in _esquema_listo:
        init_db()
        _esquema_listo.add(DB_NAME)


def init_db():
    _migrate_legacy_db_location()
    version_previa = _version_esquema()
    if version_previa is not None and version_previa < VERSION_ESQUEMA:
        # La base ya tiene datos y se va a migrar: guardar una copia antes.
        backup_db()
    conn = get_connection()
    cursor = conn.cursor()
    
    # 1. Categorías
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS categorias (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL UNIQUE
        )
    """)
    
    # 2. Proveedores
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS proveedores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            contacto TEXT,
            telefono TEXT,
            condiciones_pago TEXT CHECK(condiciones_pago IN (
                'Contado', 
                'Cuenta Corriente (7 días)', 
                'Cuenta Corriente (15 días)', 
                'Cuenta Corriente (30 días)', 
                'Otro'
            ))
        )
    """)
    
    # 3. Productos
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS productos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo_barras TEXT UNIQUE,
            nombre TEXT NOT NULL,
            descripcion TEXT,
            categoria_id INTEGER,
            proveedor_id INTEGER,
            tipo_unidad TEXT CHECK(tipo_unidad IN ('Entero', 'Fraccionable')),
            stock_actual REAL DEFAULT 0,
            stock_minimo REAL DEFAULT 0,
            precio_costo REAL DEFAULT 0,
            precio_venta REAL DEFAULT 0,
            activo INTEGER DEFAULT 1,
            FOREIGN KEY (categoria_id) REFERENCES categorias(id),
            FOREIGN KEY (proveedor_id) REFERENCES proveedores(id)
        )
    """)
    
    # Migracion: eliminar codigo_interno de productos (v0.5.0)
    # SQLite no permite DROP COLUMN en columnas con restricciones UNIQUE.
    # Recreamos la tabla sin la columna.
    cursor.execute("PRAGMA table_info(productos)")
    columns = [row[1] for row in cursor.fetchall()]
    if 'codigo_interno' in columns:
        cursor.execute("PRAGMA foreign_keys = OFF")
        cursor.execute("""
            CREATE TABLE productos_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                codigo_barras TEXT UNIQUE,
                nombre TEXT NOT NULL,
                descripcion TEXT,
                categoria_id INTEGER,
                proveedor_id INTEGER,
                tipo_unidad TEXT CHECK(tipo_unidad IN ('Entero', 'Fraccionable')),
                stock_actual REAL DEFAULT 0,
                stock_minimo REAL DEFAULT 0,
                precio_costo REAL DEFAULT 0,
                precio_venta REAL DEFAULT 0,
                activo INTEGER DEFAULT 1,
                FOREIGN KEY (categoria_id) REFERENCES categorias(id),
                FOREIGN KEY (proveedor_id) REFERENCES proveedores(id)
            )
        """)
        cursor.execute("""
            INSERT INTO productos_new (id, codigo_barras, nombre, descripcion, categoria_id, proveedor_id,
                                       tipo_unidad, stock_actual, stock_minimo, precio_costo, precio_venta, activo)
            SELECT id, codigo_barras, nombre, descripcion, categoria_id, proveedor_id,
                   tipo_unidad, stock_actual, stock_minimo, precio_costo, precio_venta, activo
            FROM productos
        """)
        cursor.execute("DROP TABLE productos")
        cursor.execute("ALTER TABLE productos_new RENAME TO productos")
        cursor.execute("PRAGMA foreign_keys = ON")
        conn.commit()

    # 4. Catalogo Proveedor
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS catalogo_proveedor (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            producto_id INTEGER,
            proveedor_id INTEGER,
            precio_costo_proveedor REAL,
            FOREIGN KEY (producto_id) REFERENCES productos(id),
            FOREIGN KEY (proveedor_id) REFERENCES proveedores(id)
        )
    """)
    
    # 5. Clientes
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS clientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            telefono TEXT,
            email TEXT
        )
    """)
    
    # 6. Vehículos
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS vehiculos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_id INTEGER,
            patente TEXT NOT NULL UNIQUE,
            marca TEXT,
            modelo TEXT,
            anio INTEGER,
            FOREIGN KEY (cliente_id) REFERENCES clientes(id)
        )
    """)
    
    # 7. Servicios
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS servicios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            precio REAL NOT NULL
        )
    """)
    
    # 8. Movimientos Stock
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS movimientos_stock (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            producto_id INTEGER,
            tipo TEXT CHECK(tipo IN ('compra', 'venta', 'ajuste', 'devolucion', 'uso_interno')),
            cantidad REAL NOT NULL,
            fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            motivo TEXT,
            FOREIGN KEY (producto_id) REFERENCES productos(id)
        )
    """)
    
    # 9. Ordenes de Servicio
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ordenes_servicio (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            cliente_id INTEGER,
            vehiculo_id INTEGER,
            total_productos REAL,
            total_servicios REAL,
            total_final REAL,
            FOREIGN KEY (cliente_id) REFERENCES clientes(id),
            FOREIGN KEY (vehiculo_id) REFERENCES vehiculos(id)
        )
    """)
    
    # 10. Orden Detalle
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS orden_detalle (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            orden_id INTEGER,
            producto_id INTEGER,
            servicio_id INTEGER,
            cantidad REAL,
            precio_unitario REAL,
            FOREIGN KEY (orden_id) REFERENCES ordenes_servicio(id),
            FOREIGN KEY (producto_id) REFERENCES productos(id),
            FOREIGN KEY (servicio_id) REFERENCES servicios(id)
        )
    """)
    
    # 11. Usuarios
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            nombre TEXT NOT NULL,
            rol TEXT NOT NULL DEFAULT 'operador',
            activo INTEGER DEFAULT 1,
            creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # 12. Ajustes Stock
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ajustes_stock (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            producto_id INTEGER NOT NULL,
            stock_anterior REAL NOT NULL,
            stock_nuevo REAL NOT NULL,
            diferencia REAL NOT NULL,
            motivo TEXT NOT NULL,
            usuario_id INTEGER NOT NULL,
            creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (producto_id) REFERENCES productos(id),
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        )
    """)
    
    # 13. Ventas
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ventas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_id INTEGER NULL,
            tipo_comprobante TEXT NOT NULL,
            punto_venta TEXT NOT NULL DEFAULT '0001',
            numero_comprobante INTEGER NOT NULL,
            subtotal REAL NOT NULL,
            iva REAL NOT NULL DEFAULT 0,
            total REAL NOT NULL,
            metodo_pago TEXT NOT NULL,
            usuario_id INTEGER NOT NULL,
            creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (cliente_id) REFERENCES clientes(id),
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id),
            UNIQUE(punto_venta, tipo_comprobante, numero_comprobante)
        )
    """)
    
    # 14. Venta Items
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS venta_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            venta_id INTEGER NOT NULL,
            producto_id INTEGER NOT NULL,
            cantidad REAL NOT NULL,
            precio_unitario REAL NOT NULL,
            subtotal REAL NOT NULL,
            FOREIGN KEY (venta_id) REFERENCES ventas(id),
            FOREIGN KEY (producto_id) REFERENCES productos(id)
        )
    """)
    
    # 15. Cuenta Corriente
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cuenta_corriente (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_id INTEGER NOT NULL,
            venta_id INTEGER,
            monto REAL NOT NULL,
            saldo_anterior REAL NOT NULL,
            saldo_nuevo REAL NOT NULL,
            tipo_movimiento TEXT NOT NULL DEFAULT 'venta',
            metodo_pago TEXT,
            observacion TEXT,
            usuario_id INTEGER,
            ventas_imputadas TEXT,
            creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (cliente_id) REFERENCES clientes(id),
            FOREIGN KEY (venta_id) REFERENCES ventas(id),
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        )
    """)

    # 16. Compras a proveedores
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS compras (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            proveedor_id INTEGER NOT NULL,
            fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            total REAL NOT NULL DEFAULT 0,
            observaciones TEXT,
            estado TEXT NOT NULL DEFAULT 'confirmada',
            FOREIGN KEY (proveedor_id) REFERENCES proveedores(id)
        )
    """)

    # 17. Detalle de Compras
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS detalle_compras (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            compra_id INTEGER NOT NULL,
            producto_id INTEGER NOT NULL,
            cantidad REAL NOT NULL,
            precio_unitario REAL NOT NULL,
            subtotal REAL NOT NULL,
            FOREIGN KEY (compra_id) REFERENCES compras(id),
            FOREIGN KEY (producto_id) REFERENCES productos(id)
        )
    """)

    conn.commit()

    # Seed: usuario admin por defecto (si no existe ninguno)
    exists = conn.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
    if exists == 0:
        hashed = hash_password(PASSWORD_INICIAL)
        conn.execute("""
            INSERT INTO usuarios (username, password_hash, nombre, rol)
            VALUES (?, ?, ?, ?)
        """, ("admin", hashed, "Administrador", "admin"))
        conn.commit()

    # Migración: agregar columna iva a compras si no existe (para BDs existentes)
    cols = [r[1] for r in conn.execute("PRAGMA table_info(compras)").fetchall()]
    if 'iva' not in cols:
        conn.execute("ALTER TABLE compras ADD COLUMN iva REAL NOT NULL DEFAULT 0")
        conn.commit()

    # Migración: cuenta_corriente - agregar tipo_movimiento, metodo_pago
    cols_cc = [r[1] for r in conn.execute("PRAGMA table_info(cuenta_corriente)").fetchall()]
    if 'tipo_movimiento' not in cols_cc:
        conn.execute("ALTER TABLE cuenta_corriente ADD COLUMN tipo_movimiento TEXT NOT NULL DEFAULT 'venta'")
        conn.commit()
    if 'metodo_pago' not in cols_cc:
        conn.execute("ALTER TABLE cuenta_corriente ADD COLUMN metodo_pago TEXT")
        conn.commit()
    if 'observacion' not in cols_cc:
        conn.execute("ALTER TABLE cuenta_corriente ADD COLUMN observacion TEXT")
        conn.commit()
    if 'usuario_id' not in cols_cc:
        conn.execute("ALTER TABLE cuenta_corriente ADD COLUMN usuario_id INTEGER REFERENCES usuarios(id)")
        conn.commit()
    if 'ventas_imputadas' not in cols_cc:
        # CSV de venta_ids a las que aplica un pago (ej: "1,3,5")
        conn.execute("ALTER TABLE cuenta_corriente ADD COLUMN ventas_imputadas TEXT")
        conn.commit()

    # Migración: soft delete de clientes - agregar columna activo
    cols_clientes = [r[1] for r in conn.execute("PRAGMA table_info(clientes)").fetchall()]
    if 'activo' not in cols_clientes:
        conn.execute("ALTER TABLE clientes ADD COLUMN activo INTEGER DEFAULT 1")
        conn.commit()

    # Nueva tabla caja para manejo de caja
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS caja (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            saldo_inicial REAL NOT NULL,
            saldo_actual REAL NOT NULL,
            fecha_apertura TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            fecha_cierre TIMESTAMP,
            usuario_id INTEGER NOT NULL,
            abierta INTEGER DEFAULT 1,
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        );
    """)

    # Movimientos de caja
    cursor.execute(_SQL_MOVIMIENTOS_CAJA)
    _migrar_movimientos_caja(conn)

    # Anulaciones, descuentos y cobro de órdenes
    _agregar_columnas(conn, "ventas", {
        "estado": "TEXT NOT NULL DEFAULT 'confirmada'",
        "descuento": "REAL NOT NULL DEFAULT 0",
        "motivo_anulacion": "TEXT",
    })
    _agregar_columnas(conn, "ordenes_servicio", {
        "metodo_pago": "TEXT",
        "estado": "TEXT NOT NULL DEFAULT 'confirmada'",
        "motivo_anulacion": "TEXT",
        "usuario_id": "INTEGER REFERENCES usuarios(id)",
    })
    _agregar_columnas(conn, "cuenta_corriente", {
        "orden_id": "INTEGER REFERENCES ordenes_servicio(id)",
    })

    # Configuración de la instalación (impresora, carpeta de respaldo)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS configuracion (
            clave TEXT PRIMARY KEY,
            valor TEXT
        )
    """)

    # Sesiones abiertas: permiten recuperar usuario y carrito al recargar la página
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sesiones (
            token_hash TEXT PRIMARY KEY,
            usuario_id INTEGER NOT NULL,
            expira_en TIMESTAMP NOT NULL,
            carrito TEXT,
            FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        )
    """)

    # Schema versioning: tabla de control para migraciones futuras.
    # Version 2 = caja y movimientos_caja.
    # Version 3 = anulaciones, descuentos, cobro de ordenes, configuracion y sesiones.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS _schema_version (
            version INTEGER PRIMARY KEY,
            applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    row = conn.execute("SELECT MAX(version) FROM _schema_version").fetchone()
    if row[0] is None:
        conn.execute("INSERT INTO _schema_version (version) VALUES (?)", (VERSION_ESQUEMA,))
    elif row[0] < VERSION_ESQUEMA:
        conn.execute("UPDATE _schema_version SET version = ?, applied_at = CURRENT_TIMESTAMP",
                     (VERSION_ESQUEMA,))
    conn.commit()

    conn.close()

def backup_db():
    if not os.path.exists(BACKUP_DIR):
        os.makedirs(BACKUP_DIR)
    
    if os.path.exists(DB_NAME):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = os.path.join(BACKUP_DIR, f"lubricentro_backup_{timestamp}.db")
        # Se escribe con otro nombre y se renombra al final: un corte de luz a
        # mitad de la copia no deja un respaldo incompleto que parezca valido.
        tmp_path = backup_path + ".tmp"
        # Usar la API de backup de SQLite para evitar copia de DB viva
        try:
            src = sqlite3.connect(DB_NAME)
            dst = sqlite3.connect(tmp_path)
            src.backup(dst)
            dst.close()
            src.close()
        except Exception:
            # Fallback a shutil.copy2 si la API de backup falla
            shutil.copy2(DB_NAME, tmp_path)
        os.replace(tmp_path, backup_path)
        return backup_path
    return None

def cleanup_old_backups(max_backups=10):
    """Elimina los backups más antiguos, conservando solo los últimos max_backups."""
    if not os.path.exists(BACKUP_DIR):
        return
    backups = []
    for f in os.listdir(BACKUP_DIR):
        path = os.path.join(BACKUP_DIR, f)
        if f.startswith("lubricentro_backup_") and f.endswith(".db"):
            backups.append((os.path.getmtime(path), path))
    backups.sort(reverse=True)  # más recientes primero
    for _, path in backups[max_backups:]:
        try:
            os.remove(path)
        except OSError:
            pass


def backup_diario():
    """Crea un respaldo si todavia no hay uno de hoy y conserva los ultimos 30.

    Streamlit vuelve a ejecutar app.py en cada interaccion: sin este control,
    unos pocos clics reemplazan todos los respaldos anteriores.
    Si hay una carpeta externa configurada, copia ahi el respaldo del dia.
    Devuelve la ruta del respaldo creado, o None si ya existia el de hoy.
    """
    prefijo = f"lubricentro_backup_{datetime.now():%Y%m%d}_"
    de_hoy = [b["nombre"] for b in listar_backups() if b["nombre"].startswith(prefijo)]
    ruta = None
    if not de_hoy:
        ruta = backup_db()
        cleanup_old_backups(max_backups=30)
        if ruta:
            de_hoy = [os.path.basename(ruta)]
    if de_hoy:
        copiar_backup_externo(de_hoy[0])
    return ruta


def listar_backups():
    """Respaldos disponibles, del mas nuevo al mas viejo."""
    if not os.path.isdir(BACKUP_DIR):
        return []
    respaldos = []
    for nombre in os.listdir(BACKUP_DIR):
        if nombre.startswith("lubricentro_backup_") and nombre.endswith(".db"):
            info = os.stat(os.path.join(BACKUP_DIR, nombre))
            respaldos.append({
                "nombre": nombre,
                "fecha": datetime.fromtimestamp(info.st_mtime),
                "bytes": info.st_size,
            })
    return sorted(respaldos, key=lambda b: (b["fecha"], b["nombre"]), reverse=True)


def copiar_backup_externo(nombre):
    """Copia un respaldo a la carpeta externa configurada, si no esta ya.

    Devuelve None si no hay carpeta configurada, True si la copia esta y False
    si no se pudo copiar (por ejemplo, un pendrive desconectado).
    """
    carpeta = get_config("carpeta_respaldo")
    if not carpeta:
        return None
    destino = os.path.join(carpeta, nombre)
    try:
        if not os.path.isdir(carpeta):
            return False
        if not os.path.exists(destino):
            shutil.copy2(os.path.join(BACKUP_DIR, nombre), destino + ".tmp")
            os.replace(destino + ".tmp", destino)
        return True
    except OSError as e:
        logging.warning("No se pudo copiar el respaldo a %s: %s", carpeta, e)
        return False


def restaurar_backup(nombre):
    """Reemplaza la base actual por un respaldo. Antes guarda una copia de la actual.

    Devuelve (ok, error).
    """
    if nombre not in {b["nombre"] for b in listar_backups()}:
        return False, "El respaldo no existe"
    origen = os.path.join(BACKUP_DIR, nombre)
    try:
        src = sqlite3.connect(origen)
        try:
            if src.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                return False, "El respaldo está dañado"
            tablas = {r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            if not {"productos", "ventas", "usuarios"} <= tablas:
                return False, "El archivo no es un respaldo del sistema"
            backup_db()
            dst = sqlite3.connect(DB_NAME)
            try:
                src.backup(dst)
            finally:
                dst.close()
        finally:
            src.close()
        init_db()
        return True, None
    except (sqlite3.Error, OSError) as e:
        return False, f"No se pudo restaurar: {e}"


# --- Configuración ---

def get_config(clave, defecto=None):
    conn = get_connection()
    try:
        row = conn.execute("SELECT valor FROM configuracion WHERE clave = ?", (clave,)).fetchone()
        return row[0] if row and row[0] else defecto
    except sqlite3.OperationalError:
        return defecto  # la tabla todavía no existe
    finally:
        conn.close()


def set_config(clave, valor):
    conn = get_connection()
    try:
        conn.execute("""
            INSERT INTO configuracion (clave, valor) VALUES (?, ?)
            ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor
        """, (clave, valor))
        conn.commit()
    finally:
        conn.close()


# --- Autenticación ---

def hash_password(password: str) -> str:
    """Genera un hash scrypt con salt de la contraseña.
    
    Formato: scrypt$N$r$p$salt$hash (hex)
    """
    import secrets
    salt = secrets.token_bytes(16)
    # scrypt params: N=16384, r=8, p=1 (memory ~16MB)
    hash_bytes = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${salt.hex()}${hash_bytes.hex()}"


def _verify_password(password: str, stored_hash: str) -> bool:
    """Verifica una contraseña contra un hash almacenado.
    
    Soporta:
    - scrypt$N$r$p$salt$hash (nuevo formato)
    - SHA-256 hex (formato legacy, sin salt)
    """
    if stored_hash.startswith("scrypt$"):
        try:
            _, n_str, r_str, p_str, salt_hex, hash_hex = stored_hash.split("$")
            n, r, p = int(n_str), int(r_str), int(p_str)
            salt = bytes.fromhex(salt_hex)
            expected_hash = bytes.fromhex(hash_hex)
            computed = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=len(expected_hash))
            return secrets.compare_digest(computed, expected_hash)
        except (ValueError, IndexError):
            return False
    else:
        # Legacy SHA-256 sin salt
        return hashlib.sha256(password.encode("utf-8")).hexdigest() == stored_hash


def verificar_login(username: str, password: str):
    """
    Verifica credenciales de usuario.
    
    Devuelve un dict con user_id, nombre, rol si el login es exitoso.
    Devuelve None si el usuario no existe, la contraseña es incorrecta,
    o el usuario está inactivo.
    """
    conn = get_connection()
    row = conn.execute(
        "SELECT id, username, password_hash, nombre, rol, activo FROM usuarios WHERE username = ?",
        (username,)
    ).fetchone()
    conn.close()

    if row is None:
        return None

    user_id, uname, stored_hash, nombre, rol, activo = row

    if not activo:
        return None

    if stored_hash == "FORCE_CHANGE":
        # Contraseña no configurada: ninguna clave verifica
        return None

    if not _verify_password(password, stored_hash):
        return None

    # Si el hash es legacy (SHA-256 sin salt), migrar a scrypt automáticamente
    if not stored_hash.startswith("scrypt$"):
        try:
            new_hash = hash_password(password)
            conn = get_connection()
            conn.execute("UPDATE usuarios SET password_hash = ? WHERE id = ?", (new_hash, user_id))
            conn.commit()
            conn.close()
        except Exception:
            pass

    return {
        "user_id": user_id,
        "username": uname,
        "nombre": nombre,
        "rol": rol,
    }


def cambiar_password(user_id: int, new_password: str) -> bool:
    """
    Actualiza la contraseña de un usuario y cierra sus sesiones guardadas.
    
    Devuelve True si se actualizó correctamente, False si el usuario no existe.
    """
    if not new_password:
        return False
    hashed = hash_password(new_password)
    conn = get_connection()
    try:
        cur = conn.execute(
            "UPDATE usuarios SET password_hash = ? WHERE id = ?",
            (hashed, user_id)
        )
        conn.execute("DELETE FROM sesiones WHERE usuario_id = ?", (user_id,))
        conn.commit()
        return cur.rowcount > 0
    except sqlite3.Error:
        conn.rollback()
        return False
    finally:
        conn.close()


def validar_password_nueva(password):
    """Devuelve el motivo por el que una contraseña no sirve, o None si es válida."""
    if len(password or "") < PASSWORD_LARGO_MINIMO:
        return f"La contraseña debe tener al menos {PASSWORD_LARGO_MINIMO} caracteres."
    if password == PASSWORD_INICIAL:
        return "Esa es la contraseña inicial del sistema y es pública. Elegí otra."
    return None


# --- Usuarios ---

def get_usuarios():
    """Devuelve tuplas (id, username, nombre, rol, activo)."""
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT id, username, nombre, rol, activo FROM usuarios ORDER BY nombre"
        ).fetchall()
    finally:
        conn.close()


def crear_usuario(username, password, nombre, rol):
    """Crea un usuario. Devuelve (ok, error)."""
    username = (username or "").strip()
    nombre = (nombre or "").strip()
    if not username or not nombre:
        return False, "Usuario y nombre son obligatorios."
    if rol not in ROLES_VALIDOS:
        return False, "Rol inválido."
    motivo = validar_password_nueva(password)
    if motivo:
        return False, motivo
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO usuarios (username, password_hash, nombre, rol) VALUES (?, ?, ?, ?)",
            (username, hash_password(password), nombre, rol)
        )
        conn.commit()
        return True, None
    except sqlite3.IntegrityError:
        return False, "Ya existe un usuario con ese nombre de acceso."
    finally:
        conn.close()


def actualizar_usuario(user_id, nombre, rol, activo):
    """Cambia nombre, rol y estado. Devuelve (ok, error).
    No permite quedarse sin ningún administrador activo."""
    nombre = (nombre or "").strip()
    if not nombre:
        return False, "El nombre es obligatorio."
    if rol not in ROLES_VALIDOS:
        return False, "Rol inválido."
    conn = get_connection()
    try:
        if rol != "admin" or not activo:
            otros = conn.execute(
                "SELECT COUNT(*) FROM usuarios WHERE rol = 'admin' AND activo = 1 AND id <> ?",
                (user_id,)
            ).fetchone()[0]
            if otros == 0:
                return False, "Tiene que quedar al menos un administrador activo."
        cur = conn.execute(
            "UPDATE usuarios SET nombre = ?, rol = ?, activo = ? WHERE id = ?",
            (nombre, rol, 1 if activo else 0, user_id)
        )
        if not activo:
            conn.execute("DELETE FROM sesiones WHERE usuario_id = ?", (user_id,))
        conn.commit()
        return (True, None) if cur.rowcount else (False, "El usuario no existe.")
    finally:
        conn.close()


# --- Sesiones ---

def _hash_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def crear_sesion(usuario_id):
    """Abre una sesión y devuelve su token. En la base solo se guarda el hash."""
    token = secrets.token_urlsafe(32)
    ahora = datetime.now()
    conn = get_connection()
    try:
        conn.execute("DELETE FROM sesiones WHERE expira_en < ?", (ahora,))
        conn.execute(
            "INSERT INTO sesiones (token_hash, usuario_id, expira_en) VALUES (?, ?, ?)",
            (_hash_token(token), usuario_id, ahora + DURACION_SESION)
        )
        conn.commit()
        return token
    finally:
        conn.close()


def obtener_sesion(token):
    """Devuelve usuario y carrito de una sesión vigente, o None."""
    if not token or not isinstance(token, str):
        return None
    conn = get_connection()
    try:
        row = conn.execute("""
            SELECT u.id, u.username, u.nombre, u.rol, s.carrito
            FROM sesiones s
            JOIN usuarios u ON s.usuario_id = u.id
            WHERE s.token_hash = ? AND s.expira_en >= ? AND u.activo = 1
        """, (_hash_token(token), datetime.now())).fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    return {
        "user_id": row[0], "username": row[1], "nombre": row[2], "rol": row[3],
        "carrito": json.loads(row[4]) if row[4] else [],
    }


def guardar_carrito(token, items):
    """Guarda el carrito de ventas en la sesión para recuperarlo al recargar."""
    if not token:
        return
    conn = get_connection()
    try:
        conn.execute("UPDATE sesiones SET carrito = ? WHERE token_hash = ?",
                     (json.dumps(items), _hash_token(token)))
        conn.commit()
    finally:
        conn.close()


def cerrar_sesion(token):
    if not token:
        return
    conn = get_connection()
    try:
        conn.execute("DELETE FROM sesiones WHERE token_hash = ?", (_hash_token(token),))
        conn.commit()
    finally:
        conn.close()


# --- Funciones de Movimientos de Stock ---
def get_movimientos(limit=10):
    conn = get_connection()
    movimientos = conn.execute("""
        SELECT m.id, m.producto_id, m.tipo, m.cantidad, m.fecha, m.motivo, p.nombre as producto_nombre
        FROM movimientos_stock m
        JOIN productos p ON m.producto_id = p.id
        ORDER BY m.fecha DESC
        LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return movimientos

def add_movimiento(producto_id, tipo, cantidad, motivo, fecha=None, conn=None):
    """
    Registra un movimiento de stock y actualiza el stock_actual del producto.
    Returns True si se realizó exitosamente, False si hay stock insuficiente u otro error.

    Si se pasa ``conn`` (una conexion sqlite3 abierta), se usa esa conexion
    en lugar de abrir una nueva. Esto es necesario cuando el caller ya tiene
    una transaccion abierta (por ejemplo crear_venta / crear_compra), porque
    SQLite bloquea una segunda conexion intentando escribir mientras la
    primera tiene una transaccion sin commitear ("database is locked").
    El caller es responsable del commit/rollback/close de su propia conexion.
    """
    # Validaciones básicas
    if producto_id is None or tipo is None or cantidad is None:
        return False
    if tipo not in ('compra', 'venta', 'ajuste', 'devolucion', 'uso_interno'):
        return False
    try:
        cantidad = float(cantidad)
    except (ValueError, TypeError):
        return False
    if not math.isfinite(cantidad):
        return False

    own_conn = conn is None
    if own_conn:
        conn = get_connection()
    try:
        # Obtener stock actual del producto
        cursor = conn.execute("SELECT stock_actual FROM productos WHERE id = ?", (producto_id,))
        row = cursor.fetchone()
        if row is None:
            return False  # producto no existe
        stock_actual = float(row[0])

        # Calcular el delta según el tipo
        if tipo in ('compra', 'devolucion'):
            delta = cantidad
        elif tipo in ('venta', 'uso_interno'):
            delta = -cantidad
        else:  # ajuste
            delta = cantidad  # cantidad puede ser positivo o negativo

        nuevo_stock = _redondear_cantidad(stock_actual + delta)
        if not math.isfinite(nuevo_stock) or nuevo_stock < 0:
            # No hay suficiente stock o el resultado no es un numero valido
            return False

        # Insertar movimiento
        if fecha is None:
            fecha = datetime.now()
        conn.execute("""
            INSERT INTO movimientos_stock (producto_id, tipo, cantidad, fecha, motivo)
            VALUES (?, ?, ?, ?, ?)
        """, (producto_id, tipo, cantidad, fecha, motivo))

        # Actualizar stock del producto
        conn.execute("UPDATE productos SET stock_actual = ? WHERE id = ?", (nuevo_stock, producto_id))

        if own_conn:
            conn.commit()
        return True
    except Exception:
        # En caso de cualquier error, hacemos rollback (solo de nuestra propia conexion)
        conn.rollback()
        return False
    finally:
        if own_conn:
            conn.close()

# --- Funciones de Clientes ---
def get_clientes(incluir_inactivos=False):
    conn = get_connection()
    if incluir_inactivos:
        clientes = conn.execute("SELECT * FROM clientes ORDER BY nombre").fetchall()
    else:
        clientes = conn.execute("SELECT * FROM clientes WHERE activo = 1 ORDER BY nombre").fetchall()
    conn.close()
    return clientes


def desactivar_cliente(cliente_id):
    """Marca un cliente como inactivo (soft delete)."""
    conn = get_connection()
    try:
        cursor = conn.execute("UPDATE clientes SET activo = 0 WHERE id = ?", (cliente_id,))
        conn.commit()
        return cursor.rowcount > 0
    except Exception:
        conn.rollback()
        return False
    finally:
        conn.close()


def reactivar_cliente(cliente_id):
    """Reactivar un cliente inactivo."""
    conn = get_connection()
    try:
        cursor = conn.execute("UPDATE clientes SET activo = 1 WHERE id = ?", (cliente_id,))
        conn.commit()
        return cursor.rowcount > 0
    except Exception:
        conn.rollback()
        return False
    finally:
        conn.close()

def add_cliente(nombre, telefono, email):
    if not nombre or not nombre.strip():
        return False
    conn = get_connection()
    try:
        conn.execute("INSERT INTO clientes (nombre, telefono, email) VALUES (?, ?, ?)",
                     (nombre.strip(), telefono, email))
        conn.commit()
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()
    return True

# --- Funciones de Vehículos ---
def get_vehiculos():
    conn = get_connection()
    vehiculos = conn.execute("""SELECT v.id, v.cliente_id, v.patente, v.marca, v.modelo, v.anio, c.nombre as cliente_nombre
                               FROM vehiculos v
                               LEFT JOIN clientes c ON v.cliente_id = c.id
                               ORDER BY v.patente""").fetchall()
    conn.close()
    return vehiculos

def add_vehiculo(cliente_id, patente, marca, modelo, anio):
    if not patente or not patente.strip():
        return False
    conn = get_connection()
    try:
        conn.execute("INSERT INTO vehiculos (cliente_id, patente, marca, modelo, anio) VALUES (?, ?, ?, ?, ?)",
                     (cliente_id, patente.strip(), marca, modelo, anio))
        conn.commit()
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()
    return True

# --- Funciones de Servicios ---
def get_servicios():
    conn = get_connection()
    servicios = conn.execute("SELECT * FROM servicios ORDER BY nombre").fetchall()
    conn.close()
    return servicios

def add_servicio(nombre, precio):
    if not nombre or not nombre.strip():
        return False
    try:
        precio = float(precio)
        if not _num_finito(precio) or precio < 0:
            return False
    except (ValueError, TypeError):
        return False
    conn = get_connection()
    try:
        conn.execute("INSERT INTO servicios (nombre, precio) VALUES (?, ?)",
                     (nombre.strip(), precio))
        conn.commit()
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()
    return True

# --- Funciones de Ordenes de Servicio ---
def get_ordenes(limit=10, estado_pago=None):
    """Órdenes, de la más nueva a la más vieja. estado_pago='pendiente' trae solo
    las que falta cobrar."""
    conn = get_connection()
    query = """SELECT o.id, o.fecha, o.total_productos, o.total_servicios, o.total_final,
                      c.nombre as cliente_nombre, v.patente as vehiculo_patente,
                      o.metodo_pago, o.estado
               FROM ordenes_servicio o
               LEFT JOIN clientes c ON o.cliente_id = c.id
               LEFT JOIN vehiculos v ON o.vehiculo_id = v.id"""
    params = []
    if estado_pago:
        query += " WHERE o.metodo_pago = ? AND o.estado = 'confirmada'"
        params.append(estado_pago)
    ordenes = conn.execute(query + " ORDER BY o.fecha DESC, o.id DESC LIMIT ?", (*params, limit)).fetchall()
    conn.close()
    return ordenes


def _registrar_cobro_orden(conn, orden_id, cliente_id, total, metodo_pago, usuario_id):
    """Asienta el cobro de una orden en caja o en cuenta corriente."""
    if metodo_pago == 'cuenta_corriente':
        _registrar_mov_cc(conn, cliente_id, total, 'orden', metodo_pago, usuario_id, orden_id=orden_id)
    else:
        _registrar_en_caja(conn, 'cobro_orden', total, metodo_pago, f'Orden #{orden_id}', usuario_id)


def crear_orden(cliente_id, vehiculo_id, servicios, productos, metodo_pago, usuario_id):
    """Crea una orden completa en una sola transacción: detalle, stock y cobro.

    servicios: lista de dicts {servicio_id, cantidad}
    productos: lista de dicts {producto_id, cantidad, precio_unitario}
    metodo_pago: uno de METODOS_PAGO_VALIDOS o ORDEN_PENDIENTE
    Devuelve (orden_id, error). Si algo falla no queda nada guardado.
    """
    if not servicios and not productos:
        return None, "La orden no puede estar vacía."
    if metodo_pago not in METODOS_PAGO_VALIDOS and metodo_pago != ORDEN_PENDIENTE:
        return None, f"Método de pago inválido: {metodo_pago}"
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cursor = conn.execute("""
            INSERT INTO ordenes_servicio (fecha, cliente_id, vehiculo_id, total_productos,
                                          total_servicios, total_final, metodo_pago, usuario_id)
            VALUES (?, ?, ?, 0, 0, 0, ?, ?)
        """, (datetime.now(), cliente_id, vehiculo_id, metodo_pago, usuario_id))
        orden_id = cursor.lastrowid

        total_servicios = 0.0
        for item in servicios:
            fila = conn.execute("SELECT nombre, precio FROM servicios WHERE id = ?",
                                (item['servicio_id'],)).fetchone()
            cantidad = item['cantidad']
            if fila is None:
                raise ValueError("Uno de los servicios ya no existe.")
            if not _num_finito(cantidad) or float(cantidad) <= 0:
                raise ValueError(f"Cantidad inválida para {fila[0]}.")
            conn.execute("""
                INSERT INTO orden_detalle (orden_id, servicio_id, cantidad, precio_unitario)
                VALUES (?, ?, ?, ?)
            """, (orden_id, item['servicio_id'], float(cantidad), fila[1]))
            total_servicios += round(float(cantidad) * fila[1], 2)

        total_productos = 0.0
        for item in productos:
            fila = conn.execute(
                "SELECT nombre, tipo_unidad, stock_actual FROM productos WHERE id = ? AND activo = 1",
                (item['producto_id'],)).fetchone()
            cantidad, precio = item['cantidad'], item['precio_unitario']
            if fila is None:
                raise ValueError("Uno de los productos ya no está disponible.")
            nombre, tipo_unidad, stock = fila
            if not _num_finito(cantidad) or float(cantidad) <= 0:
                raise ValueError(f"Cantidad inválida para {nombre}.")
            if not _num_finito(precio) or float(precio) < 0:
                raise ValueError(f"Precio inválido para {nombre}.")
            cantidad, precio = float(cantidad), float(precio)
            if tipo_unidad == 'Entero' and not cantidad.is_integer():
                raise ValueError(f"{nombre} se vende por unidad entera.")
            conn.execute("""
                INSERT INTO orden_detalle (orden_id, producto_id, cantidad, precio_unitario)
                VALUES (?, ?, ?, ?)
            """, (orden_id, item['producto_id'], cantidad, precio))
            if not add_movimiento(item['producto_id'], 'uso_interno', cantidad,
                                  f'Uso en orden de servicio #{orden_id}', conn=conn):
                raise ValueError(f"Stock insuficiente de {nombre}: hay {stock:g}.")
            total_productos += round(cantidad * precio, 2)

        total = round(total_servicios + total_productos, 2)
        conn.execute("""
            UPDATE ordenes_servicio SET total_productos = ?, total_servicios = ?, total_final = ?
            WHERE id = ?
        """, (round(total_productos, 2), round(total_servicios, 2), total, orden_id))
        if metodo_pago != ORDEN_PENDIENTE:
            _registrar_cobro_orden(conn, orden_id, cliente_id, total, metodo_pago, usuario_id)
        conn.commit()
        return orden_id, None
    except ValueError as e:
        conn.rollback()
        return None, str(e)
    except sqlite3.Error as e:
        conn.rollback()
        return None, f"Error al crear la orden: {e}"
    finally:
        conn.close()


def cobrar_orden(orden_id, metodo_pago, usuario_id):
    """Cobra una orden pendiente. Devuelve (ok, error)."""
    if metodo_pago not in METODOS_PAGO_VALIDOS:
        return False, f"Método de pago inválido: {metodo_pago}"
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        fila = conn.execute(
            "SELECT cliente_id, total_final, metodo_pago, estado FROM ordenes_servicio WHERE id = ?",
            (orden_id,)).fetchone()
        if fila is None or fila[3] == 'anulada' or fila[2] != ORDEN_PENDIENTE:
            return False, "La orden no está pendiente de cobro."
        conn.execute("UPDATE ordenes_servicio SET metodo_pago = ? WHERE id = ?", (metodo_pago, orden_id))
        _registrar_cobro_orden(conn, orden_id, fila[0], fila[1], metodo_pago, usuario_id)
        conn.commit()
        return True, None
    except sqlite3.Error as e:
        conn.rollback()
        return False, f"Error al cobrar la orden: {e}"
    finally:
        conn.close()


def anular_orden(orden_id, motivo, usuario_id):
    """Anula una orden: devuelve el stock y revierte el cobro. Devuelve (ok, error)."""
    if not motivo or not motivo.strip():
        return False, "El motivo es obligatorio."
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        fila = conn.execute(
            "SELECT cliente_id, total_final, metodo_pago, estado FROM ordenes_servicio WHERE id = ?",
            (orden_id,)).fetchone()
        if fila is None or fila[3] == 'anulada':
            return False, "La orden no existe o ya está anulada."
        items = conn.execute("""
            SELECT producto_id, cantidad FROM orden_detalle
            WHERE orden_id = ? AND producto_id IS NOT NULL
        """, (orden_id,)).fetchall()
        _revertir_operacion(conn, f'Anulación orden #{orden_id}', items, fila[0], fila[1], fila[2],
                            usuario_id, orden_id=orden_id)
        conn.execute("UPDATE ordenes_servicio SET estado = 'anulada', motivo_anulacion = ? WHERE id = ?",
                     (motivo.strip(), orden_id))
        conn.commit()
        return True, None
    except sqlite3.Error as e:
        conn.rollback()
        return False, f"Error al anular la orden: {e}"
    finally:
        conn.close()


def add_orden_servicio(cliente_id, vehiculo_id, fecha=None):
    if fecha is None:
        fecha = datetime.now()
    conn = get_connection()
    try:
        cursor = conn.execute("INSERT INTO ordenes_servicio (fecha, cliente_id, vehiculo_id, total_productos, total_servicios, total_final) VALUES (?, ?, ?, 0, 0, 0)",
                              (fecha, cliente_id, vehiculo_id))
        conn.commit()
        orden_id = cursor.lastrowid
        return orden_id
    except Exception:
        return None
    finally:
        conn.close()

def add_orden_detalle(orden_id, producto_id=None, servicio_id=None, cantidad=1, precio_unitario=None):
    try:
        cantidad = float(cantidad)
    except (ValueError, TypeError):
        return False
    if not _num_finito(cantidad) or cantidad <= 0:
        return False
    conn = get_connection()
    try:
        if producto_id is not None:
            # get product price
            prod = conn.execute("SELECT precio_venta FROM productos WHERE id = ?", (producto_id,)).fetchone()
            if prod is None:
                return False
            if precio_unitario is None:
                precio_unitario = prod[0]
            # Insert detalle
            conn.execute("INSERT INTO orden_detalle (orden_id, producto_id, servicio_id, cantidad, precio_unitario) VALUES (?, ?, ?, ?, ?)",
                         (orden_id, producto_id, None, cantidad, precio_unitario))
            # Update order totals: add to total_productos
            conn.execute("UPDATE ordenes_servicio SET total_productos = total_productos + ? WHERE id = ?", (cantidad * precio_unitario, orden_id))
            # Also create movement of tipo 'uso_interno' for stock deduction
            if not add_movimiento(producto_id, 'uso_interno', cantidad, f'Uso en orden de servicio #{orden_id}', conn=conn):
                conn.rollback()
                return False
        elif servicio_id is not None:
            serv = conn.execute("SELECT precio FROM servicios WHERE id = ?", (servicio_id,)).fetchone()
            if serv is None:
                return False
            if precio_unitario is None:
                precio_unitario = serv[0]
            conn.execute("INSERT INTO orden_detalle (orden_id, producto_id, servicio_id, cantidad, precio_unitario) VALUES (?, ?, ?, ?, ?)",
                         (orden_id, None, servicio_id, cantidad, precio_unitario))
            # Update total_servicios
            conn.execute("UPDATE ordenes_servicio SET total_servicios = total_servicios + ? WHERE id = ?", (cantidad * precio_unitario, orden_id))
        else:
            return False
        # Update total_final
        conn.execute("""UPDATE ordenes_servicio SET total_final = 
                        (SELECT COALESCE(SUM(cantidad * precio_unitario), 0) 
                         FROM orden_detalle 
                         WHERE orden_id = ?) WHERE id = ?""", (orden_id, orden_id))
        conn.commit()
        return True
    except Exception:
        conn.rollback()
        return False
    finally:
        conn.close()

def get_orden_detalle(orden_id):
    conn = get_connection()
    detalle = conn.execute("""SELECT d.id, d.producto_id, d.servicio_id, d.cantidad, d.precio_unitario,
                                   p.nombre as producto_nombre, s.nombre as servicio_nombre
                            FROM orden_detalle d
                            LEFT JOIN productos p ON d.producto_id = p.id
                            LEFT JOIN servicios s ON d.servicio_id = s.id
                            WHERE d.orden_id = ?""", (orden_id,)).fetchall()
    conn.close()
    return detalle

# --- Funciones de Categorías ---
def get_categorias():
    conn = get_connection()
    categorias = conn.execute("SELECT * FROM categorias").fetchall()
    conn.close()
    return categorias

def add_categoria(nombre):
    if not nombre or not nombre.strip():
        return False
    conn = get_connection()
    try:
        conn.execute("INSERT INTO categorias (nombre) VALUES (?)", (nombre.strip(),))
        conn.commit()
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()
    return True



# --- Funciones de Proveedores ---
def get_proveedores():
    conn = get_connection()
    proveedores = conn.execute("SELECT * FROM proveedores").fetchall()
    conn.close()
    return proveedores

def add_proveedor(nombre, contacto, telefono, condiciones_pago):
    if not nombre or not nombre.strip():
        return False
    conn = get_connection()
    try:
        conn.execute("INSERT INTO proveedores (nombre, contacto, telefono, condiciones_pago) VALUES (?, ?, ?, ?)",
                     (nombre.strip(), contacto, telefono, condiciones_pago))
        conn.commit()
    except sqlite3.IntegrityError as e:
        # CHECK constraint violations (e.g. invalid condiciones_pago) must propagate.
        # UNIQUE / NOT NULL constraint violations return False (duplicate or missing name).
        if 'CHECK constraint failed' in str(e):
            raise
        return False
    finally:
        conn.close()
    return True

# --- Funciones de Productos ---
def get_productos():
    conn = get_connection()
    productos = conn.execute("""
        SELECT p.*, c.nombre as categoria_nombre, prov.nombre as proveedor_nombre 
        FROM productos p
        LEFT JOIN categorias c ON p.categoria_id = c.id
        LEFT JOIN proveedores prov ON p.proveedor_id = prov.id
        WHERE p.activo = 1
    """).fetchall()
    conn.close()
    return productos

def buscar_producto_por_codigo(codigo):
    """Busca un producto activo por codigo de barras exacto (sin distinguir mayusculas)."""
    if not codigo:
        return None
    codigo = str(codigo).strip().lower()
    conn = get_connection()
    try:
        row = conn.execute("""
            SELECT p.*, c.nombre as categoria_nombre, prov.nombre as proveedor_nombre
            FROM productos p
            LEFT JOIN categorias c ON p.categoria_id = c.id
            LEFT JOIN proveedores prov ON p.proveedor_id = prov.id
            WHERE p.activo = 1 AND LOWER(p.codigo_barras) = ?
        """, (codigo,)).fetchone()
        return row
    finally:
        conn.close()


def buscar_productos_por_nombre(termino):
    """Busca productos activos cuyo nombre contiene todas las palabras del termino
    (sin distinguir mayusculas ni acentos)."""
    palabras = normalizar_texto(termino).split()
    if not palabras:
        return []
    conn = get_connection()
    try:
        condicion = " AND ".join("instr(norm(p.nombre), ?) > 0" for _ in palabras)
        return conn.execute(f"""
            SELECT p.*, c.nombre as categoria_nombre, prov.nombre as proveedor_nombre
            FROM productos p
            LEFT JOIN categorias c ON p.categoria_id = c.id
            LEFT JOIN proveedores prov ON p.proveedor_id = prov.id
            WHERE p.activo = 1 AND {condicion}
            ORDER BY p.nombre
        """, palabras).fetchall()
    finally:
        conn.close()


def resolver_producto(termino):
    """Resuelve un termino a un unico producto: codigo de barras exacto, nombre
    exacto o unica coincidencia parcial. Devuelve None si es ambiguo."""
    if not termino or not str(termino).strip():
        return None
    p = buscar_producto_por_codigo(termino)
    if p:
        return p
    coincidencias = buscar_productos_por_nombre(termino)
    buscado = normalizar_texto(termino)
    exactas = [c for c in coincidencias if normalizar_texto(c[2]) == buscado]
    for candidatos in (exactas, coincidencias):
        if len(candidatos) == 1:
            return candidatos[0]
    return None


def get_productos_inactivos():
    """Devuelve tuplas (id, codigo_barras, nombre, stock_actual)."""
    conn = get_connection()
    try:
        return conn.execute("""
            SELECT id, codigo_barras, nombre, stock_actual FROM productos
            WHERE activo = 0 ORDER BY nombre
        """).fetchall()
    finally:
        conn.close()


def set_producto_activo(producto_id, activo):
    conn = get_connection()
    try:
        cur = conn.execute("UPDATE productos SET activo = ? WHERE id = ?",
                           (1 if activo else 0, producto_id))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def add_producto(codigo_barras, nombre, descripcion, categoria_id, proveedor_id, tipo_unidad, stock_minimo, precio_costo, precio_venta, stock_inicial=0):
    if not nombre or not nombre.strip():
        return False
    if not _num_finito(stock_minimo) or stock_minimo < 0 \
            or not _num_finito(precio_costo) or precio_costo < 0 \
            or not _num_finito(precio_venta) or precio_venta < 0:
        return False
    try:
        stock_inicial = float(stock_inicial)
    except (ValueError, TypeError):
        stock_inicial = 0.0
    if not _num_finito(stock_inicial) or stock_inicial < 0:
        return False
    conn = get_connection()
    try:
        cursor = conn.execute("""
            INSERT INTO productos (codigo_barras, nombre, descripcion, categoria_id, proveedor_id, tipo_unidad, stock_minimo, precio_costo, precio_venta, stock_actual)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            codigo_barras.strip() if codigo_barras else None,
            nombre.strip(),
            descripcion, categoria_id, proveedor_id, tipo_unidad,
            stock_minimo, precio_costo, precio_venta, stock_inicial
        ))
        producto_id = cursor.lastrowid

        # Registrar movimiento de compra inicial si hay stock inicial > 0
        if stock_inicial > 0:
            conn.execute("""
                INSERT INTO movimientos_stock (producto_id, tipo, cantidad, fecha, motivo)
                VALUES (?, 'compra', ?, ?, ?)
            """, (producto_id, stock_inicial, datetime.now(), "Stock inicial al crear producto"))

        conn.commit()
    except sqlite3.IntegrityError:
        # For producto, we re-raise all integrity errors to let tests expecting exceptions pass
        raise
    finally:
        conn.close()
    return True

def proximo_codigo_fraccionado():
    """Devuelve el siguiente codigo F-XXXX libre para productos sin codigo de barras fisico."""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT codigo_barras FROM productos WHERE codigo_barras LIKE 'F%'"
        ).fetchall()
        max_num = 0
        for (codigo,) in rows:
            if codigo is None:
                continue
            sufijo = codigo[1:]
            if sufijo.isdigit():
                max_num = max(max_num, int(sufijo))
        return f"F{max_num + 1:04d}"
    finally:
        conn.close()

# --- Funciones de Reportes ---



def get_reporte_inventario():
    """Reporte de inventario actual: productos con stock y valorizacion."""
    conn = get_connection()
    try:
        inventario = conn.execute("""SELECT p.id, p.nombre, p.stock_actual, p.stock_minimo, p.precio_costo, p.precio_venta,
                                            c.nombre as categoria,
                                            (p.stock_actual * p.precio_costo) as valor_costo,
                                            (p.stock_actual * p.precio_venta) as valor_venta
                                     FROM productos p
                                     LEFT JOIN categorias c ON p.categoria_id = c.id
                                     WHERE p.activo = 1
                                     ORDER BY p.nombre""").fetchall()
        return inventario
    finally:
        conn.close()



def update_categoria(id, nombre):
    """Actualiza el nombre de una categoría existente."""
    if not nombre or not nombre.strip():
        return False
    conn = get_connection()
    try:
        cursor = conn.execute("""
            UPDATE categorias 
            SET nombre = ?
            WHERE id = ?
        """, (nombre.strip(), id))
        conn.commit()
        return cursor.rowcount > 0
    except sqlite3.IntegrityError:
        # Nombre ya existe
        return False
    finally:
        conn.close()


def update_proveedor(id, nombre, contacto, telefono, condiciones_pago):
    """Actualiza los datos de un proveedor existente."""
    if not nombre or not nombre.strip():
        return False
    if condiciones_pago not in (
        'Contado', 
        'Cuenta Corriente (7 días)', 
        'Cuenta Corriente (15 días)', 
        'Cuenta Corriente (30 días)', 
        'Otro'
    ):
        return False
    conn = get_connection()
    try:
        cursor = conn.execute("""
            UPDATE proveedores 
            SET nombre = ?, contacto = ?, telefono = ?, condiciones_pago = ?
            WHERE id = ?
        """, (nombre.strip(), contacto, telefono, condiciones_pago, id))
        conn.commit()
        return cursor.rowcount > 0
    except sqlite3.IntegrityError as e:
        # Handle unique constraint violation on nombre
        if 'UNIQUE constraint failed' in str(e):
            return False  # Nombre de proveedor ya existe
        raise
    finally:
        conn.close()


def aumentar_precios_proveedor(proveedor_id, porcentaje):
    """Aumenta el precio_venta de todos los productos de un proveedor en un porcentaje dado.
    
    Args:
        proveedor_id: ID del proveedor cuyos productos se actualizarán
        porcentaje: Porcentaje de aumento (ej: 10.0 = +10%)
    
    Returns:
        True si se aplicó correctamente, False si el proveedor no existe
        o el porcentaje es inválido.
    """
    try:
        porcentaje = float(porcentaje)
    except (ValueError, TypeError):
        return False
    if not _num_finito(porcentaje) or porcentaje < 0:
        return False

    conn = get_connection()
    try:
        # Verificar que el proveedor existe
        row = conn.execute("SELECT id FROM proveedores WHERE id = ?", (proveedor_id,)).fetchone()
        if not row:
            return False

        factor = 1 + (porcentaje / 100.0)
        conn.execute(
            "UPDATE productos SET precio_venta = ROUND(precio_venta * ?, 2) WHERE proveedor_id = ? AND activo = 1",
            (factor, proveedor_id)
        )
        conn.commit()
        return True
    except Exception:
        conn.rollback()
        return False
    finally:
        conn.close()


def get_categorias_por_proveedor(proveedor_id):
    """Devuelve las categorías que tienen productos activos para un proveedor dado.

    Retorna una lista de tuplas (categoria_id, categoria_nombre).
    """
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT DISTINCT c.id, c.nombre
            FROM productos p
            JOIN categorias c ON p.categoria_id = c.id
            WHERE p.proveedor_id = ? AND p.activo = 1 AND p.categoria_id IS NOT NULL
            ORDER BY c.nombre
        """, (proveedor_id,)).fetchall()
        return rows
    finally:
        conn.close()


def aumentar_precios_por_categoria(proveedor_id, porcentaje, categoria_id):
    """Aumenta el precio_venta de los productos de un proveedor filtrados por categoría.

    Args:
        proveedor_id (int): ID del proveedor.
        porcentaje (float): Porcentaje de aumento (ej: 10.0 = +10%).
        categoria_id (int): ID de la categoría a filtrar.

    Returns:
        int: Cantidad de productos actualizados, o 0 si no hay coincidencias
             o los parámetros son inválidos.
    """
    try:
        porcentaje = float(porcentaje)
    except (ValueError, TypeError):
        return 0
    if not _num_finito(porcentaje) or porcentaje < 0:
        return 0

    conn = get_connection()
    try:
        row = conn.execute("SELECT id FROM proveedores WHERE id = ?", (proveedor_id,)).fetchone()
        if not row:
            return 0

        factor = 1 + (porcentaje / 100.0)
        cursor = conn.execute(
            "UPDATE productos SET precio_venta = ROUND(precio_venta * ?, 2) "
            "WHERE proveedor_id = ? AND categoria_id = ? AND activo = 1",
            (factor, proveedor_id, categoria_id)
        )
        conn.commit()
        return cursor.rowcount
    except Exception:
        conn.rollback()
        return 0
    finally:
        conn.close()


def aumentar_precios_por_lista(producto_ids, porcentaje):
    """Aumenta precio_venta de productos especificos.

    Args:
        producto_ids: lista de IDs de productos
        porcentaje: porcentaje de aumento (ej: 10.0 = +10%)

    Returns:
        int: cantidad de productos actualizados, o 0 si error
    """
    if not producto_ids:
        return 0
    try:
        porcentaje = float(porcentaje)
    except (ValueError, TypeError):
        return 0
    if not _num_finito(porcentaje) or porcentaje < 0:
        return 0

    conn = get_connection()
    try:
        placeholders = ','.join('?' * len(producto_ids))
        factor = 1 + (porcentaje / 100.0)
        cursor = conn.execute(
            f"UPDATE productos SET precio_venta = ROUND(precio_venta * ?, 2) "
            f"WHERE id IN ({placeholders}) AND activo = 1",
            (factor, *producto_ids)
        )
        conn.commit()
        return cursor.rowcount
    except Exception:
        conn.rollback()
        return 0
    finally:
        conn.close()


def get_productos_por_proveedor(proveedor_id, busqueda=None):
    """Devuelve productos activos de un proveedor, opcionalmente filtrados.

    Args:
        proveedor_id: ID del proveedor
        busqueda: texto para filtrar por nombre (opcional)

    Returns:
        lista de tuplas (id, nombre, precio_venta, stock_actual)
    """
    conn = get_connection()
    try:
        query = """
            SELECT id, nombre, precio_venta, stock_actual
            FROM productos
            WHERE proveedor_id = ? AND activo = 1
        """
        params = [proveedor_id]
        if busqueda:
            query += " AND (nombre LIKE ? OR codigo_barras LIKE ?)"
            params.extend([f"%{busqueda}%", f"%{busqueda}%"])
        query += " ORDER BY nombre"
        rows = conn.execute(query, params).fetchall()
        return rows
    finally:
        conn.close()


def get_precios_para_lista():
    """Devuelve productos activos con stock > 0 para armar la lista de precios.

    Retorna una lista de tuplas con:
        (proveedor_nombre, producto_nombre, codigo_barras,
         precio_venta, stock_actual, categoria_nombre)
    Ordenado por proveedor y luego por nombre de producto.
    """
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT prov.nombre as proveedor_nombre,
                   p.nombre as producto_nombre,
                   p.codigo_barras,
                   p.precio_venta,
                   p.stock_actual,
                   c.nombre as categoria_nombre
            FROM productos p
            LEFT JOIN proveedores prov ON p.proveedor_id = prov.id
            LEFT JOIN categorias c ON p.categoria_id = c.id
            WHERE p.activo = 1 AND p.stock_actual > 0
            ORDER BY prov.nombre, p.nombre
        """).fetchall()
        return rows
    finally:
        conn.close()


def update_producto(id, codigo_barras, nombre, descripcion, categoria_id, proveedor_id, tipo_unidad, stock_minimo, precio_costo, precio_venta):
    """Actualiza los datos de un producto existente."""
    # Validaciones básicas
    if not nombre or not nombre.strip():
        return False
    if tipo_unidad not in ('Entero', 'Fraccionable'):
        return False
    try:
        stock_minimo = float(stock_minimo)
        precio_costo = float(precio_costo)
        precio_venta = float(precio_venta)
        if not _num_finito(stock_minimo) or stock_minimo < 0 \
                or not _num_finito(precio_costo) or precio_costo < 0 \
                or not _num_finito(precio_venta) or precio_venta < 0:
            return False
    except (ValueError, TypeError):
        return False
    
    conn = get_connection()
    try:
        cursor = conn.execute("""
            UPDATE productos 
            SET codigo_barras = ?, nombre = ?, descripcion = ?, 
                categoria_id = ?, proveedor_id = ?, tipo_unidad = ?, 
                stock_minimo = ?, precio_costo = ?, precio_venta = ?
            WHERE id = ?
        """, (
            codigo_barras.strip() if codigo_barras else None,
            nombre.strip(),
            descripcion,
            categoria_id,
            proveedor_id,
            tipo_unidad,
            max(0.0, stock_minimo),
            max(0.0, precio_costo),
            max(0.0, precio_venta),
            id
        ))
        conn.commit()
        return cursor.rowcount > 0
    except sqlite3.IntegrityError as e:
        # Handle unique constraint violations
        if 'UNIQUE constraint failed' in str(e):
            return False  # Código de barras duplicado
        raise
    finally:
        conn.close()


def update_cliente(id, nombre, telefono, email):
    """Actualiza los datos de un cliente existente."""
    if not nombre or not nombre.strip():
        return False
    conn = get_connection()
    try:
        cursor = conn.execute("""
            UPDATE clientes 
            SET nombre = ?, telefono = ?, email = ?
            WHERE id = ?
        """, (nombre.strip(), telefono, email, id))
        conn.commit()
        return cursor.rowcount > 0
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def update_vehiculo(id, cliente_id, patente, marca, modelo, anio):
    """Actualiza los datos de un vehículo existente."""
    if not patente or not patente.strip():
        return False
    try:
        anio_int = int(anio)
        if anio_int and (anio_int < 1900 or anio_int > 2100):
            return False
    except ValueError:
        return False
    
    conn = get_connection()
    try:
        cursor = conn.execute("""
            UPDATE vehiculos 
            SET cliente_id = ?, patente = ?, marca = ?, modelo = ?, anio = ?
            WHERE id = ?
        """, (cliente_id, patente.strip(), marca, modelo, anio_int, id))
        conn.commit()
        return cursor.rowcount > 0
    except sqlite3.IntegrityError:
        # Patente duplicada
        return False
    finally:
        conn.close()


def update_servicio(id, nombre, precio):
    """Actualiza los datos de un servicio existente."""
    if not nombre or not nombre.strip():
        return False
    try:
        precio_float = float(precio)
        if not _num_finito(precio_float) or precio_float < 0:
            return False
    except (ValueError, TypeError):
        return False
    
    conn = get_connection()
    try:
        cursor = conn.execute("""
            UPDATE servicios 
            SET nombre = ?, precio = ?
            WHERE id = ?
        """, (nombre.strip(), precio_float, id))
        conn.commit()
        return cursor.rowcount > 0
    except sqlite3.IntegrityError:
        # Nombre duplicado
        return False
    finally:
        conn.close()


def _filtro_fechas(expresion, fecha_desde, fecha_hasta):
    """Arma el filtro SQL por día. `expresion` debe dar el día en hora local.
    Las columnas con CURRENT_TIMESTAMP están en UTC: date(col, 'localtime')."""
    sql, params = "", []
    if fecha_desde:
        sql += f" AND {expresion} >= date(?)"
        params.append(fecha_desde)
    if fecha_hasta:
        sql += f" AND {expresion} <= date(?)"
        params.append(fecha_hasta)
    return sql, params


def get_reporte_ingresos_egresos(fecha_desde=None, fecha_hasta=None):
    """Reporte de ingresos vs egresos. No cuenta operaciones anuladas.
    Ingresos = total de ventas y de órdenes de servicio.
    Egresos = compras confirmadas con IVA (excluye stock inicial)."""
    conn = get_connection()
    try:
        # El IVA de la compra se reparte entre los renglones en proporción a su subtotal.
        filtro, params = _filtro_fechas("date(c.fecha)", fecha_desde, fecha_hasta)
        egresos = conn.execute(f"""
            SELECT p.nombre as concepto, d.cantidad,
                   ROUND(d.subtotal * c.total / NULLIF(t.suma, 0), 2) as monto, c.fecha
            FROM detalle_compras d
            JOIN productos p ON d.producto_id = p.id
            JOIN compras c ON d.compra_id = c.id
            JOIN (SELECT compra_id, SUM(subtotal) as suma FROM detalle_compras GROUP BY compra_id) t
                 ON t.compra_id = c.id
            WHERE c.estado = 'confirmada'{filtro}
        """, params).fetchall()

        filtro, params = _filtro_fechas("date(v.creado_en, 'localtime')", fecha_desde, fecha_hasta)
        ventas = conn.execute(f"""
            SELECT COALESCE(c.nombre, 'Consumidor Final') as concepto, v.total as monto, v.creado_en
            FROM ventas v
            LEFT JOIN clientes c ON v.cliente_id = c.id
            WHERE v.estado <> 'anulada'{filtro}
        """, params).fetchall()

        filtro, params = _filtro_fechas("date(o.fecha)", fecha_desde, fecha_hasta)
        ordenes = conn.execute(f"""
            SELECT 'Orden #' || o.id || ' - ' || COALESCE(c.nombre, '') as concepto,
                   o.total_final as monto, o.fecha
            FROM ordenes_servicio o
            LEFT JOIN clientes c ON o.cliente_id = c.id
            WHERE o.estado <> 'anulada'{filtro}
        """, params).fetchall()
        return ventas + ordenes, egresos
    finally:
        conn.close()


# --- Funciones de Ventas ---
def get_ultimo_numero_comprobante(tipo_comprobante, punto_venta='0001'):
    """Obtiene el último número de comprobante para un tipo y punto de venta."""
    conn = get_connection()
    try:
        row = conn.execute("""
            SELECT MAX(numero_comprobante) FROM ventas 
            WHERE tipo_comprobante = ? AND punto_venta = ?
        """, (tipo_comprobante, punto_venta)).fetchone()
        return row[0] if row and row[0] else 0
    finally:
        conn.close()


def _registrar_en_caja(conn, tipo, monto, metodo_pago, observacion, usuario_id):
    """Asienta un movimiento en la caja abierta, si hay una.

    Solo el efectivo modifica el saldo. Tarjeta y transferencia quedan anotadas
    para el resumen del día. Cuenta corriente no mueve dinero y no se asienta.
    """
    if metodo_pago not in METODOS_COBRO:
        return
    caja = get_caja_abierta(conn)
    if not caja:
        return
    saldo = caja[2]
    saldo_nuevo = round(saldo + monto, 2) if metodo_pago == 'efectivo' else saldo
    conn.execute("""
        INSERT INTO movimientos_caja
        (caja_id, tipo, monto, saldo_anterior, saldo_nuevo, observacion, usuario_id, metodo_pago)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (caja[0], tipo, monto, saldo, saldo_nuevo, observacion, usuario_id, metodo_pago))
    conn.execute("UPDATE caja SET saldo_actual = ? WHERE id = ?", (saldo_nuevo, caja[0]))


def _registrar_mov_cc(conn, cliente_id, monto, tipo, metodo_pago, usuario_id,
                      venta_id=None, orden_id=None, observacion=None, ventas_imputadas=None):
    """Asienta un movimiento de cuenta corriente. monto > 0 aumenta la deuda."""
    saldo = float(conn.execute(
        "SELECT COALESCE(SUM(monto), 0) FROM cuenta_corriente WHERE cliente_id = ?", (cliente_id,)
    ).fetchone()[0])
    conn.execute("""
        INSERT INTO cuenta_corriente (cliente_id, venta_id, orden_id, monto, saldo_anterior, saldo_nuevo,
                                      tipo_movimiento, metodo_pago, observacion, usuario_id, ventas_imputadas)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (cliente_id, venta_id, orden_id, monto, saldo, saldo + monto,
          tipo, metodo_pago, observacion, usuario_id, ventas_imputadas))


def _revertir_operacion(conn, detalle, items, cliente_id, total, metodo_pago, usuario_id,
                        venta_id=None, orden_id=None):
    """Devuelve el stock de una venta u orden y revierte su cobro."""
    for producto_id, cantidad in items:
        if not add_movimiento(producto_id, 'devolucion', cantidad, detalle, conn=conn):
            raise sqlite3.IntegrityError(f"no se pudo devolver el stock del producto {producto_id}")
    if metodo_pago == 'cuenta_corriente':
        _registrar_mov_cc(conn, cliente_id, -total, 'anulacion', metodo_pago, usuario_id,
                          venta_id=venta_id, orden_id=orden_id, observacion=detalle)
    else:
        _registrar_en_caja(conn, 'anulacion', -total, metodo_pago, detalle, usuario_id)


def anular_venta(venta_id, motivo, usuario_id):
    """Anula una venta: devuelve el stock y revierte el cobro o la deuda.
    El comprobante queda guardado con estado 'anulada'. Devuelve (ok, error)."""
    if not motivo or not motivo.strip():
        return False, "El motivo es obligatorio."
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        fila = conn.execute("SELECT cliente_id, total, metodo_pago, estado FROM ventas WHERE id = ?",
                            (venta_id,)).fetchone()
        if fila is None or fila[3] == 'anulada':
            return False, "La venta no existe o ya está anulada."
        items = conn.execute("SELECT producto_id, cantidad FROM venta_items WHERE venta_id = ?",
                             (venta_id,)).fetchall()
        _revertir_operacion(conn, f'Anulación venta #{venta_id}', items, fila[0], fila[1], fila[2],
                            usuario_id, venta_id=venta_id)
        conn.execute("UPDATE ventas SET estado = 'anulada', motivo_anulacion = ? WHERE id = ?",
                     (motivo.strip(), venta_id))
        conn.commit()
        return True, None
    except sqlite3.Error as e:
        conn.rollback()
        return False, f"Error al anular la venta: {e}"
    finally:
        conn.close()


def crear_venta(cliente_id, tipo_comprobante, items, metodo_pago, usuario_id, descuento_pct=0):
    """
    Crea una venta completa con items, actualiza stock y registra movimiento.
    items: lista de dicts {producto_id, cantidad, precio_unitario}
    descuento_pct: porcentaje de descuento sobre el total (0 a 100)
    Retorna (venta_id, numero_comprobante, error_msg) donde error_msg es None si exito.
    """
    if not items:
        return None, None, "No hay items en la venta"
    if not isinstance(items, list):
        return None, None, "Items debe ser una lista"

    # Validar tipo_comprobante y metodo_pago
    if tipo_comprobante not in TIPOS_COMPROBANTE_VALIDOS:
        return None, None, f"Tipo de comprobante inválido: {tipo_comprobante}. Válidos: {', '.join(sorted(TIPOS_COMPROBANTE_VALIDOS))}"
    if metodo_pago not in METODOS_PAGO_VALIDOS:
        return None, None, f"Método de pago inválido: {metodo_pago}. Válidos: {', '.join(sorted(METODOS_PAGO_VALIDOS))}"
    # Cuenta corriente requiere cliente
    if metodo_pago == 'cuenta_corriente' and not cliente_id:
        return None, None, "Para cuenta corriente es obligatorio seleccionar un cliente"
    if not _num_finito(descuento_pct) or not 0 <= float(descuento_pct) <= 100:
        return None, None, "El descuento debe estar entre 0 y 100"

    conn = get_connection()
    try:
        # Adquirir lock de escritura temprano para evitar TOCTOU en stock y comprobante
        conn.execute("BEGIN IMMEDIATE")

        # Validar stock y validar cantidad/precio positivos para todos los items.
        # El mismo producto puede aparecer en varias filas: acumular por producto
        # para validar el stock contra la cantidad total solicitada.
        acumulado_stock = {}
        for item in items:
            if not isinstance(item, dict):
                return None, None, "Cada item debe ser un diccionario"
            if 'producto_id' not in item or 'cantidad' not in item or 'precio_unitario' not in item:
                return None, None, "Cada item debe tener producto_id, cantidad y precio_unitario"

            try:
                cantidad = float(item['cantidad'])
                precio_unit = float(item['precio_unitario'])
            except (ValueError, TypeError):
                return None, None, f"Cantidad o precio inválido para producto id={item.get('producto_id')}"

            if not math.isfinite(cantidad) or cantidad <= 0:
                return None, None, f"Cantidad inválida ({cantidad}) para producto id={item['producto_id']}: debe ser mayor a 0"
            if not math.isfinite(precio_unit) or precio_unit < 0:
                return None, None, f"Precio inválido ({precio_unit}) para producto id={item['producto_id']}: no puede ser negativo"

            row = conn.execute("SELECT stock_actual, nombre, tipo_unidad FROM productos WHERE id = ? AND activo = 1",
                               (item['producto_id'],)).fetchone()
            if not row:
                return None, None, f"Producto inactivo o inexistente (id={item['producto_id']})"
            stock_actual = float(row[0])
            nombre = row[1]
            tipo_unidad = row[2]
            acumulado_stock[item['producto_id']] = _redondear_cantidad(
                acumulado_stock.get(item['producto_id'], 0.0) + cantidad)
            if stock_actual < acumulado_stock[item['producto_id']]:
                return None, None, f"Stock insuficiente de \"{nombre}\": solicitado {acumulado_stock[item['producto_id']]}, disponible {stock_actual}"
            
            # Validar que para productos 'Entero' la cantidad sea un número entero
            if tipo_unidad == 'Entero':
                if not float(cantidad).is_integer():
                    return None, None, f"Cantidad debe ser un número entero para producto '{nombre}' (tipo unitario: {tipo_unidad})"

        # Calcular totales
        bruto = round(sum(round(float(item['cantidad']) * float(item['precio_unitario']), 2)
                          for item in items), 2)
        descuento = round(bruto * float(descuento_pct) / 100, 2)
        total = round(bruto - descuento, 2)
        if tipo_comprobante == 'factura_a':
            subtotal = round(total / (1 + IVA_TASA), 2)
            iva = round(total - subtotal, 2)
        else:
            subtotal = round(total, 2)
            iva = 0.0

        # Obtener siguiente número de comprobante (misma transacción, evita carrera)
        punto_venta = '0001'
        row = conn.execute("""
            SELECT COALESCE(MAX(numero_comprobante), 0) + 1 FROM ventas
            WHERE tipo_comprobante = ? AND punto_venta = ?
        """, (tipo_comprobante, punto_venta)).fetchone()
        numero_comprobante = row[0]
        
        # Insertar venta
        cursor = conn.execute("""
            INSERT INTO ventas (cliente_id, tipo_comprobante, punto_venta, numero_comprobante,
                              subtotal, iva, total, metodo_pago, usuario_id, descuento)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (cliente_id, tipo_comprobante, punto_venta, numero_comprobante,
              subtotal, iva, total, metodo_pago, usuario_id, descuento))
        venta_id = cursor.lastrowid
        
        # Insertar items y actualizar stock
        for item in items:
            cantidad = float(item['cantidad'])
            precio_unitario = float(item['precio_unitario'])
            subtotal_item = round(cantidad * precio_unitario, 2)
            
            conn.execute("""
                INSERT INTO venta_items (venta_id, producto_id, cantidad, precio_unitario, subtotal)
                VALUES (?, ?, ?, ?, ?)
            """, (venta_id, item['producto_id'], cantidad, precio_unitario, subtotal_item))
            
            # Registrar movimiento de venta (descuenta stock) usando la misma conexion
            if not add_movimiento(item['producto_id'], 'venta', cantidad, f'Venta #{venta_id}', conn=conn):
                conn.rollback()
                return None, None, f"Error al registrar movimiento de venta para producto {item['producto_id']}"

        if metodo_pago == 'cuenta_corriente':
            _registrar_mov_cc(conn, cliente_id, total, 'venta', metodo_pago, usuario_id, venta_id=venta_id)
        else:
            _registrar_en_caja(conn, 'ingreso_venta', total, metodo_pago, f'Venta #{venta_id}', usuario_id)

        conn.commit()
        return venta_id, numero_comprobante, None
    except Exception as e:
        conn.rollback()
        return None, None, f"Error al procesar la venta: {str(e)}"
    finally:
        conn.close()


def get_ventas(limit=50, fecha_desde=None, fecha_hasta=None, cliente_id=None,
               tipo_comprobante=None, only_consumidor_final=False):
    """Obtiene lista de ventas con filtros opcionales.

    Args:
        only_consumidor_final: si True, filtra ventas donde cliente_id IS NULL
            (ventas a Consumidor Final). Mutuamente excluyente con cliente_id
            (si ambos se setean, only_consumidor_final tiene prioridad).
    """
    conn = get_connection()
    try:
        query = """SELECT v.id, v.cliente_id, v.tipo_comprobante, v.punto_venta, v.numero_comprobante,
                          v.subtotal, v.iva, v.total, v.metodo_pago, v.usuario_id, v.creado_en,
                          c.nombre as cliente_nombre, u.nombre as usuario_nombre,
                          v.estado, v.descuento, v.motivo_anulacion
                   FROM ventas v
                   LEFT JOIN clientes c ON v.cliente_id = c.id
                   LEFT JOIN usuarios u ON v.usuario_id = u.id
                   WHERE 1=1"""
        params = []

        if fecha_desde:
            query += " AND date(v.creado_en, 'localtime') >= date(?)"
            params.append(fecha_desde)
        if fecha_hasta:
            query += " AND date(v.creado_en, 'localtime') <= date(?)"
            params.append(fecha_hasta)
        if only_consumidor_final:
            query += " AND v.cliente_id IS NULL"
        elif cliente_id:
            query += " AND v.cliente_id = ?"
            params.append(cliente_id)
        if tipo_comprobante:
            query += " AND v.tipo_comprobante = ?"
            params.append(tipo_comprobante)

        query += " ORDER BY v.creado_en DESC LIMIT ?"
        params.append(limit)

        ventas = conn.execute(query, params).fetchall()
        return ventas
    finally:
        conn.close()


def get_venta_detalle(venta_id):
    """Obtiene el detalle de una venta."""
    conn = get_connection()
    try:
        items = conn.execute("""
            SELECT vi.id, vi.producto_id, vi.cantidad, vi.precio_unitario, vi.subtotal,
                   p.nombre as producto_nombre, p.codigo_barras
            FROM venta_items vi
            JOIN productos p ON vi.producto_id = p.id
            WHERE vi.venta_id = ?
        """, (venta_id,)).fetchall()
        return items
    finally:
        conn.close()


def get_venta_completa(venta_id):
    """Obtiene venta completa con cabecera y items."""
    conn = get_connection()
    try:
        venta = conn.execute("""
            SELECT v.id, v.cliente_id, v.tipo_comprobante, v.punto_venta, v.numero_comprobante,
                   v.subtotal, v.iva, v.total, v.metodo_pago, v.usuario_id, v.creado_en,
                   c.nombre as cliente_nombre, c.telefono as cliente_telefono,
                   c.email as cliente_email, u.nombre as usuario_nombre,
                   v.estado, v.descuento
            FROM ventas v
            LEFT JOIN clientes c ON v.cliente_id = c.id
            LEFT JOIN usuarios u ON v.usuario_id = u.id
            WHERE v.id = ?
        """, (venta_id,)).fetchone()
        
        if not venta:
            return None
        
        items = get_venta_detalle(venta_id)
        return {'venta': venta, 'items': items}
    finally:
        conn.close()


# --- Funciones de Ajustes Stock ---
def crear_ajuste_stock(producto_id, stock_nuevo, motivo, usuario_id):
    """Crea un ajuste de stock con auditoría.
    Inserta el movimiento en la misma transacción (sin llamar a add_movimiento
    para no duplicar la actualización de stock ni romper la atomicidad)."""
    if not motivo or not motivo.strip():
        return False
    if producto_id is None or usuario_id is None:
        return False
    try:
        stock_nuevo = float(stock_nuevo)
    except (ValueError, TypeError):
        return False
    if not math.isfinite(stock_nuevo) or stock_nuevo < 0:
        return False

    conn = get_connection()
    try:
        row = conn.execute("SELECT stock_actual FROM productos WHERE id = ?", (producto_id,)).fetchone()
        if not row:
            return False

        stock_anterior = float(row[0])
        diferencia = stock_nuevo - stock_anterior

        # Registrar ajuste (auditoría)
        conn.execute("""
            INSERT INTO ajustes_stock (producto_id, stock_anterior, stock_nuevo, diferencia, motivo, usuario_id)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (producto_id, stock_anterior, stock_nuevo, diferencia, motivo.strip(), usuario_id))

        # Actualizar stock del producto
        conn.execute("UPDATE productos SET stock_actual = ? WHERE id = ?", (stock_nuevo, producto_id))

        # Registrar movimiento de tipo ajuste en la misma transacción
        # (delta = diferencia: positivo si sube, negativo si baja)
        conn.execute("""
            INSERT INTO movimientos_stock (producto_id, tipo, cantidad, fecha, motivo)
            VALUES (?, 'ajuste', ?, ?, ?)
        """, (producto_id, diferencia, datetime.now(), f'Ajuste: {motivo.strip()}'))

        conn.commit()
        return True
    except Exception:
        conn.rollback()
        return False
    finally:
        conn.close()


def get_ajustes_stock(limit=50, fecha_desde=None, fecha_hasta=None, producto_id=None):
    """Obtiene historial de ajustes de stock."""
    conn = get_connection()
    try:
        query = """SELECT a.id, a.producto_id, a.stock_anterior, a.stock_nuevo, a.diferencia,
                          a.motivo, a.usuario_id, a.creado_en,
                          p.nombre as producto_nombre, u.nombre as usuario_nombre
                   FROM ajustes_stock a
                   JOIN productos p ON a.producto_id = p.id
                   JOIN usuarios u ON a.usuario_id = u.id
                   WHERE 1=1"""
        params = []
        
        if fecha_desde:
            query += " AND date(a.creado_en, 'localtime') >= date(?)"
            params.append(fecha_desde)
        if fecha_hasta:
            query += " AND date(a.creado_en, 'localtime') <= date(?)"
            params.append(fecha_hasta)
        if producto_id:
            query += " AND a.producto_id = ?"
            params.append(producto_id)
        
        query += " ORDER BY a.creado_en DESC LIMIT ?"
        params.append(limit)
        
        ajustes = conn.execute(query, params).fetchall()
        return ajustes
    finally:
        conn.close()


# --- Funciones de Compras a Proveedores ---

MODOS_IVA_COMPRA = ('sumar', 'incluido', 'sin_iva')


def crear_compra(proveedor_id, items, observaciones="", modo_iva='sumar'):
    """Crea una compra a proveedor con múltiples items.
    Actualiza stock de cada producto y registra movimientos tipo 'compra'.
    items: lista de dicts [{'producto_id': int, 'cantidad': float, 'precio_unitario': float}, ...]
    modo_iva: 'sumar' agrega 21% a los precios, 'incluido' lo toma como parte del
    precio y 'sin_iva' registra la compra sin IVA. El costo del producto queda
    siempre igual al precio cargado.
    Retorna el ID de la compra o None si falla."""
    if not items or modo_iva not in MODOS_IVA_COMPRA:
        return None
    if proveedor_id is None:
        return None

    conn = get_connection()
    try:
        # Calcular total e IVA
        total_neto = 0.0
        for item in items:
            try:
                cantidad = float(item['cantidad'])
                precio = float(item['precio_unitario'])
            except (ValueError, TypeError):
                return None
            if not _num_finito(cantidad) or cantidad <= 0 \
                    or not _num_finito(precio) or precio < 0:
                return None
            item['cantidad'] = cantidad
            item['precio_unitario'] = precio
            item['subtotal'] = round(cantidad * precio, 2)
            total_neto = round(total_neto + item['subtotal'], 2)

        if modo_iva == 'sumar':
            iva_compra = round(total_neto * IVA_TASA, 2)
            total_con_iva = round(total_neto + iva_compra, 2)
        else:
            total_con_iva = total_neto
            iva_compra = 0.0
            if modo_iva == 'incluido':
                iva_compra = round(total_neto - total_neto / (1 + IVA_TASA), 2)

        # Insertar cabecera de compra (con IVA)
        cursor = conn.execute("""
            INSERT INTO compras (proveedor_id, fecha, total, iva, observaciones, estado)
            VALUES (?, ?, ?, ?, ?, 'confirmada')
        """, (proveedor_id, datetime.now(), total_con_iva, iva_compra, observaciones.strip() if observaciones else None))
        compra_id = cursor.lastrowid

        # Insertar items, actualizar stock y precio_costo
        now = datetime.now()
        for item in items:
            conn.execute("""
                INSERT INTO detalle_compras (compra_id, producto_id, cantidad, precio_unitario, subtotal)
                VALUES (?, ?, ?, ?, ?)
            """, (compra_id, item['producto_id'], item['cantidad'], item['precio_unitario'], item['subtotal']))

            # Actualizar stock del producto
            conn.execute("""
                UPDATE productos SET stock_actual = ROUND(stock_actual + ?, ?) WHERE id = ?
            """, (item['cantidad'], DECIMALES_CANTIDAD, item['producto_id']))

            # Actualizar precio_costo con el precio de compra actual
            conn.execute("""
                UPDATE productos SET precio_costo = ? WHERE id = ?
            """, (item['precio_unitario'], item['producto_id']))

            # Registrar movimiento de compra
            conn.execute("""
                INSERT INTO movimientos_stock (producto_id, tipo, cantidad, fecha, motivo)
                VALUES (?, 'compra', ?, ?, ?)
            """, (item['producto_id'], item['cantidad'], now, f'Compra a proveedor #{compra_id}'))

        conn.commit()
        return compra_id
    except Exception:
        conn.rollback()
        return None
    finally:
        conn.close()


def get_compras(limit=50):
    """Obtiene listado de compras con información del proveedor."""
    conn = get_connection()
    try:
        compras = conn.execute("""
            SELECT c.id, c.proveedor_id, p.nombre as proveedor, c.fecha, c.total,
                   c.observaciones, c.estado
            FROM compras c
            JOIN proveedores p ON c.proveedor_id = p.id
            ORDER BY c.fecha DESC
            LIMIT ?
        """, (limit,)).fetchall()
        return compras
    finally:
        conn.close()


def get_detalle_compra(compra_id):
    """Obtiene el detalle de una compra con información del producto."""
    conn = get_connection()
    try:
        items = conn.execute("""
            SELECT d.id, d.producto_id, p.nombre as producto, p.codigo_barras,
                   d.cantidad, d.precio_unitario, d.subtotal
            FROM detalle_compras d
            JOIN productos p ON d.producto_id = p.id
            WHERE d.compra_id = ?
            ORDER BY d.id
        """, (compra_id,)).fetchall()
        return items
    finally:
        conn.close()


def anular_compra(compra_id):
    """Anula una compra revirtiendo el stock de cada producto.
    Retorna True si se anuló exitosamente, False si ya estaba anulada."""
    conn = get_connection()
    try:
        # Verificar que la compra exista y no esté anulada
        row = conn.execute("SELECT estado FROM compras WHERE id = ?", (compra_id,)).fetchone()
        if not row or row[0] == 'anulada':
            return False

        # Obtener items de la compra
        items = conn.execute("""
            SELECT producto_id, cantidad FROM detalle_compras WHERE compra_id = ?
        """, (compra_id,)).fetchall()

        if not items:
            return False

        # Revertir stock de cada producto y registrar movimiento
        # Validar que el stock resultante no sea negativo (acumulando por producto,
        # ya que una compra puede repetir el mismo producto en varias filas)
        now = datetime.now()
        acumulado = {}
        for producto_id, cantidad in items:
            acumulado[producto_id] = acumulado.get(producto_id, 0.0) + cantidad
        for producto_id, total_restar in acumulado.items():
            row = conn.execute(
                "SELECT stock_actual FROM productos WHERE id = ?", (producto_id,)
            ).fetchone()
            if not row:
                conn.rollback()
                return False
            stock_actual = float(row[0])
            stock_resultante = _redondear_cantidad(stock_actual - total_restar)
            if not _num_finito(stock_resultante) or stock_resultante < 0:
                conn.rollback()
                return False

        # Revertir stock y registrar como devolucion (no ajuste)
        for producto_id, cantidad in items:
            conn.execute("""
                UPDATE productos SET stock_actual = ROUND(stock_actual - ?, ?) WHERE id = ?
            """, (cantidad, DECIMALES_CANTIDAD, producto_id))

            conn.execute("""
                INSERT INTO movimientos_stock (producto_id, tipo, cantidad, fecha, motivo)
                VALUES (?, 'devolucion', ?, ?, ?)
            """, (producto_id, -cantidad, now, f'Anulación compra #{compra_id}'))

        # Marcar compra como anulada
        conn.execute("UPDATE compras SET estado = 'anulada' WHERE id = ?", (compra_id,))

        conn.commit()
        return True
    except Exception:
        conn.rollback()
        return False
    finally:
        conn.close()


# --- Funciones Cuenta Corriente ---
def get_cuenta_corriente_cliente(cliente_id):
    """Obtiene el saldo actual de cuenta corriente de un cliente."""
    conn = get_connection()
    try:
        row = conn.execute("""
            SELECT COALESCE(SUM(monto), 0) FROM cuenta_corriente WHERE cliente_id = ?
        """, (cliente_id,)).fetchone()
        return float(row[0]) if row else 0.0
    finally:
        conn.close()


def get_movimientos_cuenta_corriente(cliente_id, limit=50):
    """Obtiene movimientos de cuenta corriente de un cliente (ventas y pagos)."""
    conn = get_connection()
    try:
        movimientos = conn.execute("""
            SELECT cc.id, cc.venta_id, cc.monto, cc.saldo_anterior, cc.saldo_nuevo, cc.creado_en,
                   v.tipo_comprobante, v.punto_venta, v.numero_comprobante,
                   cc.tipo_movimiento, cc.metodo_pago, cc.observacion, cc.orden_id
            FROM cuenta_corriente cc
            LEFT JOIN ventas v ON cc.venta_id = v.id
            WHERE cc.cliente_id = ?
            ORDER BY cc.id DESC
            LIMIT ?
        """, (cliente_id, limit)).fetchall()
        return movimientos
    finally:
        conn.close()


def get_clientes_con_deuda():
    """Obtiene clientes que tienen deuda en cuenta corriente.
    
    Devuelve tuplas: (id, nombre, telefono, email, deuda_total, antiguedad_dias, ultimo_movimiento)
    donde antiguedad_dias es el número de días desde el último movimiento (venta o pago).
    """
    conn = get_connection()
    try:
        clientes = conn.execute("""
            SELECT c.id, c.nombre, c.telefono, c.email,
                   COALESCE(SUM(cc.monto), 0) as deuda_total,
                   CAST(julianday('now') - julianday(MAX(cc.creado_en)) AS INTEGER) as antiguedad_dias,
                   MAX(cc.creado_en) as ultimo_movimiento
            FROM clientes c
            JOIN cuenta_corriente cc ON c.id = cc.cliente_id
            GROUP BY c.id, c.nombre, c.telefono, c.email
            HAVING deuda_total > 0.005
            ORDER BY deuda_total DESC
        """).fetchall()
        return clientes
    finally:
        conn.close()


def registrar_pago_cc(cliente_id, monto, metodo_pago, observacion, usuario_id):
    """Registra un pago de cuenta corriente sin indicar comprobantes.
    Cancela primero la deuda más vieja. Permite pagos parciales."""
    return registrar_pago_cc_con_ventas(cliente_id, monto, metodo_pago, observacion, usuario_id)


def get_ventas_pendientes_cc(cliente_id):
    """Obtiene las ventas y órdenes a cuenta corriente que tienen saldo pendiente.

    Cada pago cancela primero los comprobantes que tiene imputados, en orden. Lo
    que sobra, y los pagos sin imputar, cancelan la deuda más vieja. Así la suma
    de los pendientes coincide con el saldo del cliente.

    Returns:
        Lista de tuplas: (id, tipo_comprobante, punto_venta, numero, total, ya_pagado, pendiente)
        donde id es el venta_id, o 'O<orden_id>' para una orden de servicio.
    """
    conn = get_connection()
    try:
        filas = conn.execute("""
            SELECT cc.venta_id, cc.orden_id, cc.monto, v.tipo_comprobante, v.punto_venta, v.numero_comprobante
            FROM cuenta_corriente cc
            LEFT JOIN ventas v ON cc.venta_id = v.id
            LEFT JOIN ordenes_servicio o ON cc.orden_id = o.id
            WHERE cc.cliente_id = ? AND cc.tipo_movimiento IN ('venta', 'orden')
              AND COALESCE(v.estado, o.estado, '') <> 'anulada'
            ORDER BY cc.id
        """, (cliente_id,)).fetchall()
        pagos = conn.execute("""
            SELECT -monto, ventas_imputadas FROM cuenta_corriente
            WHERE cliente_id = ? AND tipo_movimiento = 'pago' ORDER BY id
        """, (cliente_id,)).fetchall()
    finally:
        conn.close()

    deudas = {}
    for venta_id, orden_id, monto, tipo, punto_venta, numero in filas:
        if orden_id is not None:
            deudas[f"O{orden_id}"] = [f"O{orden_id}", 'orden', '0001', orden_id, float(monto), 0.0]
        else:
            deudas[str(venta_id)] = [venta_id, tipo, punto_venta, numero, float(monto), 0.0]

    def aplicar(claves, disponible):
        for clave in claves:
            if clave in deudas and disponible > 0:
                deuda = deudas[clave]
                usado = min(disponible, deuda[4] - deuda[5])
                deuda[5] += usado
                disponible -= usado
        return disponible

    sobrante = 0.0
    for monto, imputadas in pagos:
        claves = [c.strip() for c in (imputadas or "").split(",") if c.strip()]
        sobrante += aplicar(claves, monto)
    aplicar(list(deudas), sobrante)

    return [(*d, round(d[4] - d[5], 2)) for d in deudas.values() if d[4] - d[5] > 0.005]


def registrar_pago_cc_con_ventas(cliente_id, monto, metodo_pago, observacion, usuario_id, venta_ids=None):
    """Registra un pago de cuenta corriente y lo asienta en la caja abierta.
    
    Args:
        cliente_id: ID del cliente
        monto: Monto a pagar (positivo)
        metodo_pago: 'efectivo', 'tarjeta', 'transferencia'
        observacion: Notas
        usuario_id: ID del usuario
        venta_ids: comprobantes a cancelar, con los ids de get_ventas_pendientes_cc (opcional)
    
    Returns:
        True si se registró, False si hay error.
    """
    if cliente_id is None or usuario_id is None or metodo_pago not in METODOS_COBRO:
        return False
    try:
        monto = float(monto)
    except (ValueError, TypeError):
        return False
    if not _num_finito(monto) or monto <= 0:
        return False

    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT nombre FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
        if not row:
            return False
        imputadas = ','.join(str(x) for x in venta_ids) if venta_ids else None
        _registrar_mov_cc(conn, cliente_id, -monto, 'pago', metodo_pago, usuario_id,
                          observacion=observacion, ventas_imputadas=imputadas)
        _registrar_en_caja(conn, 'cobro_cc', monto, metodo_pago, f'Pago de {row[0]}', usuario_id)
        conn.commit()
        return True
    except Exception:
        conn.rollback()
        return False
    finally:
        conn.close()


# --- Funciones de Reportes extendidas ---
def get_reporte_ventas_detallado(fecha_desde=None, fecha_hasta=None):
    """Reporte de ventas con detalle de items."""
    conn = get_connection()
    try:
        query = """SELECT v.id, v.creado_en, v.tipo_comprobante, v.punto_venta, v.numero_comprobante,
                          v.subtotal, v.iva, v.total, v.metodo_pago,
                          c.nombre as cliente_nombre,
                          vi.producto_id, p.nombre as producto_nombre, vi.cantidad, vi.precio_unitario, vi.subtotal as item_subtotal
                   FROM ventas v
                   LEFT JOIN clientes c ON v.cliente_id = c.id
                   JOIN venta_items vi ON v.id = vi.venta_id
                   JOIN productos p ON vi.producto_id = p.id
                   WHERE v.estado <> 'anulada'"""
        params = []
        if fecha_desde:
            query += " AND date(v.creado_en, 'localtime') >= date(?)"
            params.append(fecha_desde)
        if fecha_hasta:
            query += " AND date(v.creado_en, 'localtime') <= date(?)"
            params.append(fecha_hasta)
        query += " ORDER BY v.creado_en DESC"
        
        return conn.execute(query, params).fetchall()
    finally:
        conn.close()


# --- Funciones de Caja ---
def abrir_caja(saldo_inicial, usuario_id):
    """
    Abre una nueva caja.
    
    Args:
        saldo_inicial (float): Saldo inicial de la caja
        usuario_id (int): ID del usuario que abre la caja
        
    Returns:
        int: ID de la caja creada, o None si hubo un error
    """
    try:
        saldo_inicial = float(saldo_inicial)
    except (ValueError, TypeError):
        return None
    if not _num_finito(saldo_inicial) or saldo_inicial < 0:
        return None

    conn = get_connection()
    try:
        # No permitir abrir si ya hay una caja abierta
        existente = conn.execute("SELECT id FROM caja WHERE abierta = 1").fetchone()
        if existente:
            return None
        cursor = conn.execute("""
            INSERT INTO caja (saldo_inicial, saldo_actual, usuario_id)
            VALUES (?, ?, ?)
        """, (saldo_inicial, saldo_inicial, usuario_id))
        caja_id = cursor.lastrowid
        # Registrar movimiento de apertura
        conn.execute("""
            INSERT INTO movimientos_caja
            (caja_id, tipo, monto, saldo_anterior, saldo_nuevo, observacion, usuario_id)
            VALUES (?, 'apertura', ?, 0, ?, 'Apertura de caja', ?)
        """, (caja_id, saldo_inicial, saldo_inicial, usuario_id))
        conn.commit()
        return caja_id
    except Exception:
        conn.rollback()
        return None
    finally:
        conn.close()


def cerrar_caja(caja_id, saldo_final, usuario_id):
    """
    Cierra una caja abierta.
    
    Args:
        caja_id (int): ID de la caja a cerrar
        saldo_final (float): Saldo final esperado en la caja
        usuario_id (int): ID del usuario que cierra la caja
        
    Returns:
        bool: True si se cerró correctamente, False en caso de error
    """
    conn = get_connection()
    try:
        # Verificar que la caja esté abierta
        caja = conn.execute("""
            SELECT id, saldo_actual, abierta 
            FROM caja 
            WHERE id = ?
        """, (caja_id,)).fetchone()
        
        if not caja or caja[2] != 1:  # No está abierta
            return False
            
        # Actualizar la caja como cerrada
        conn.execute("""
            UPDATE caja 
            SET fecha_cierre = CURRENT_TIMESTAMP, 
                abierta = 0,
                saldo_actual = ?
            WHERE id = ?
        """, (saldo_final, caja_id))
        
        # Registrar movimiento de cierre
        saldo_anterior = caja[1]  # saldo_actual actual
        conn.execute("""
            INSERT INTO movimientos_caja 
            (caja_id, tipo, monto, saldo_anterior, saldo_nuevo, observacion, usuario_id)
            VALUES (?, 'cierre', ?, ?, ?, 'Cierre de caja', ?)
        """, (caja_id, saldo_final - saldo_anterior, saldo_anterior, saldo_final, usuario_id))
        
        conn.commit()
        return True
    except Exception:
        conn.rollback()
        return False
    finally:
        conn.close()


def get_caja_abierta(conn=None):
    """
    Obtiene la caja actualmente abierta.
    
    Args:
        conn: conexión opcional (si se proporciona, no la cierra)
    
    Returns:
        tuple: (id, saldo_inicial, saldo_actual, fecha_apertura, fecha_cierre, usuario_id, abierta) 
               o None si no hay caja abierta
    """
    close_conn = False
    if conn is None:
        conn = get_connection()
        close_conn = True
    try:
        caja = conn.execute("""
            SELECT id, saldo_inicial, saldo_actual, fecha_apertura, fecha_cierre, usuario_id, abierta
            FROM caja
            WHERE abierta = 1
            ORDER BY fecha_apertura DESC
            LIMIT 1
        """).fetchone()
        return caja
    finally:
        if close_conn:
            conn.close()


def registrar_movimiento_caja(caja_id, tipo, monto, saldo_anterior, saldo_nuevo, observacion=None, usuario_id=None, conn=None):
    """
    Registra un movimiento en caja y actualiza el saldo de la caja.
    
    Args:
        caja_id (int): ID de la caja
        tipo (str): Tipo de movimiento ('apertura', 'cierre', 'ajuste', 'ingreso_venta')
        monto (float): Monto del movimiento
        saldo_anterior (float): Saldo antes del movimiento
        saldo_nuevo (float): Saldo después del movimiento
        observacion (str): Observaciones sobre el movimiento
        usuario_id (int): ID del usuario que registra el movimiento
        conn (sqlite3.Connection, optional): Conexión existente para usar en transacciones
        
    Returns:
        bool: True si se registró correctamente, False en caso de error
    """
    if caja_id is None or tipo is None or monto is None or saldo_anterior is None or saldo_nuevo is None:
        return False
        
    if tipo not in TIPOS_MOVIMIENTO_CAJA:
        return False
        
    try:
        monto = float(monto)
        saldo_anterior = float(saldo_anterior)
        saldo_nuevo = float(saldo_nuevo)
    except (ValueError, TypeError):
        return False

    own_conn = conn is None
    if own_conn:
        conn = get_connection()
    try:
        conn.execute("""
            INSERT INTO movimientos_caja 
            (caja_id, tipo, monto, saldo_anterior, saldo_nuevo, observacion, usuario_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (caja_id, tipo, monto, saldo_anterior, saldo_nuevo, observacion, usuario_id))
        
        # Actualizar el saldo actual de la caja
        conn.execute("""
            UPDATE caja SET saldo_actual = ? WHERE id = ?
        """, (saldo_nuevo, caja_id))
        
        if own_conn:
            conn.commit()
        return True
    except Exception:
        if own_conn:
            conn.rollback()
        return False
    finally:
        if own_conn:
            conn.close()


def get_movimientos_caja(limit=200, fecha_desde=None, tipo=None, caja_id=None):
    """Devuelve tuplas (id, caja_id, tipo, monto, saldo_anterior, saldo_nuevo,
    observacion, creado_en, usuario_nombre, metodo_pago)."""
    conn = get_connection()
    try:
        query = """
            SELECT mc.id, mc.caja_id, mc.tipo, mc.monto, mc.saldo_anterior, mc.saldo_nuevo,
                   mc.observacion, mc.creado_en, u.nombre, mc.metodo_pago
            FROM movimientos_caja mc
            LEFT JOIN usuarios u ON mc.usuario_id = u.id
            WHERE 1=1"""
        filtro, params = _filtro_fechas("date(mc.creado_en, 'localtime')", fecha_desde, None)
        query += filtro
        if tipo:
            query += " AND mc.tipo = ?"
            params.append(tipo)
        if caja_id:
            query += " AND mc.caja_id = ?"
            params.append(caja_id)
        return conn.execute(query + " ORDER BY mc.id DESC LIMIT ?", (*params, limit)).fetchall()
    finally:
        conn.close()


def get_resumen_caja(caja_id):
    """Cobros netos de anulaciones de una caja, por método de pago.

    La clave 'sin_metodo' suma los ingresos de versiones anteriores, que no
    distinguían el método y cuyo saldo puede incluir dinero que no es efectivo.
    """
    conn = get_connection()
    try:
        filas = conn.execute("""
            SELECT COALESCE(metodo_pago, 'sin_metodo'), SUM(monto) FROM movimientos_caja
            WHERE caja_id = ? AND tipo IN ('ingreso_venta', 'cobro_orden', 'cobro_cc', 'anulacion')
            GROUP BY 1
        """, (caja_id,)).fetchall()
        resumen = {metodo: 0.0 for metodo in METODOS_COBRO}
        resumen.update({metodo: round(monto, 2) for metodo, monto in filas})
        return resumen
    finally:
        conn.close()
