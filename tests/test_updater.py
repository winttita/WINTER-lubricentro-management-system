"""Pruebas del sistema de actualizaciones y de la ubicación de la base de datos."""
from __future__ import annotations

import hashlib
import io
import os
import sys
import shutil
import zipfile
import sqlite3

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + "/..")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "build"))
import database
import updater
from actualizador import Actualizador


# ---------- helpers ----------

def _make_db_with_products(db_path: str, n: int = 10) -> None:
    """Crea una DB con n productos usando el esquema real de database.init_db."""
    old_db = database.DB_NAME
    old_backup = database.BACKUP_DIR
    database.DB_NAME = db_path
    database.BACKUP_DIR = os.path.join(os.path.dirname(db_path), "backups")
    try:
        database.init_db()
        # agregar n productos
        for i in range(n):
            database.add_categoria(f"Cat_{i}")
            database.add_proveedor(f"Prov_{i}", " Juan", "123", "Contado")
            cat_id = database.get_categorias()[-1][0]
            prov_id = database.get_proveedores()[-1][0]
            database.add_producto(
                f"CB00{i}", f"Producto {i}", "", cat_id, prov_id,
                "Entero", 0, 10.0, 121.0, stock_inicial=10
            )
    finally:
        database.DB_NAME = old_db
        database.BACKUP_DIR = old_backup


def _count_products(db_path: str) -> int:
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute("SELECT COUNT(*) FROM productos").fetchone()[0]
    finally:
        conn.close()


# ---------- tests ----------

def test_compare_versions_basic():
    assert updater.compare_versions("0.3.0", "0.3.0") == "equal"
    assert updater.compare_versions("0.3.0", "0.3.1") == "newer"
    assert updater.compare_versions("0.3.1", "0.3.0") == "older"
    assert updater.compare_versions("v0.3.0", "0.3.1") == "newer"


def test_find_asset_matches_ci_name():
    """El CI sube un asset llamado LubricentroWinter.zip (corregido en v0.3.0).
    find_asset debe encontrarlo por el hint exacto."""
    release = {
        "assets": [
            {"name": "LubricentroWinter.zip", "size": 50_000_000,
             "browser_download_url": "https://example.com/x.zip"},
        ]
    }
    asset = updater.find_asset(release)
    assert asset is not None
    assert asset["name"] == "LubricentroWinter.zip"


def test_find_asset_accepts_versioned_name_for_compatibility():
    """Compatibilidad: releases antiguas usan nombres como LubricentroWinter_v0.3.0.zip.
    El fallback de compatibilidad (paso 3) SÍ debe encontrarlos para no romper
    actualizaciones de usuarios con releases viejas."""
    release = {
        "assets": [{"name": "LubricentroWinter_v0.3.0.zip",
                    "browser_download_url": "x"}]
    }
    asset = updater.find_asset(release)
    assert asset is not None
    assert asset["name"] == "LubricentroWinter_v0.3.0.zip"


def test_db_migrates_from_legacy_location(tmp_path, monkeypatch):
    """Si hay una DB legacy en el dir de database.py y la nueva DB no existe,
    init_db() debe moverla a la nueva ubicación."""
    # Crear DB legacy junto a un "module dir" falso
    legacy_dir = tmp_path / "legacy"
    legacy_dir.mkdir()
    legacy_db = legacy_dir / "lubricentro.db"
    _make_db_with_products(str(legacy_db), n=5)
    assert _count_products(str(legacy_db)) == 5

    # Mockear _user_data_dir para que apunte a un nuevo dir limpio
    new_dir = tmp_path / "newdata"
    monkeypatch.setattr(database, "_user_data_dir",
                         lambda: str(new_dir / "LubricentroWinter"))

    # Mockear __file__ NO se puede fácilmente. Pero _migrate_legacy_db_location
    # usa os.path.dirname(os.path.abspath(__file__)). Lo que hacemos es: poner
    # la DB legacy en el mismo dir que __file__ real, pero eso contaminaría.
    # En su lugar, patcheamos _migrate_legacy_db_location para que use legacy_dir.
    real_migrate = database._migrate_legacy_db_location

    def patched_migrate():
        # Misma lógica que la real pero con legacy_dir custom
        resolved_db, resolved_backup = database._resolve_data_paths()
        if database.DB_NAME != resolved_db:
            return
        legacy_db_path = str(legacy_db)
        legacy_backups = str(legacy_dir / "backups")
        try:
            if os.path.exists(legacy_db_path) and not os.path.exists(resolved_db):
                shutil.move(legacy_db_path, resolved_db)
            if os.path.isdir(legacy_backups) and not os.path.isdir(resolved_backup):
                shutil.move(legacy_backups, resolved_backup)
        except OSError:
            pass

    monkeypatch.setattr(database, "_migrate_legacy_db_location", patched_migrate)

    # Re-resolver paths con el nuevo _user_data_dir
    db_new, backup_new = database._resolve_data_paths()
    os.makedirs(os.path.dirname(db_new), exist_ok=True)
    monkeypatch.setattr(database, "DB_NAME", db_new)
    monkeypatch.setattr(database, "BACKUP_DIR", backup_new)

    # Llamar init_db() — debe migrar la DB
    database.init_db()

    assert os.path.exists(db_new), "DB no migrada al nuevo dir"
    assert not os.path.exists(legacy_db), "DB legacy no se movió"
    assert _count_products(db_new) == 5, "DB migrada perdió productos"


def test_backup_db_creates_backup_and_cleanup(tmp_path, monkeypatch):
    """backup_db debe crear un archivo .db en BACKUP_DIR y cleanup_old_backups
    debe mantener solo los últimos max_backups."""
    db_path = str(tmp_path / "lubricentro.db")
    backup_dir = tmp_path / "backups"
    monkeypatch.setattr(database, "DB_NAME", db_path)
    monkeypatch.setattr(database, "BACKUP_DIR", str(backup_dir))

    _make_db_with_products(db_path, n=3)

    # Crear 15 backups con timestamps escalonados (todos distintos).
    # backup_db usa datetime.now().strftime("%Y%m%d_%H%M%S") — todos en el
    # mismo segundo colisionan. Para forzar nombres únicos,esperamos 1s cada
    # 2 backups. Hacemos solo 3 backups rápidos y forzamos el patrón.
    import time as _t
    created = []
    for i in range(3):
        p = database.backup_db()
        if p:
            created.append(p)
        _t.sleep(0.5)

    # Verificar que hay al menos 1 backup creado
    backups_before = [f for f in os.listdir(str(backup_dir))
                       if f.startswith("lubricentro_backup_")]
    assert len(backups_before) >= 1, "No se creó ningún backup"
    # Forzar 12 backups más con timestamps UNIQUE via monkeypatch
    base_ts = "20260724_2005"
    for i in range(12):
        # Simular timestamp distinto renombrando el más reciente
        existing = [f for f in os.listdir(str(backup_dir))
                     if f.startswith("lubricentro_backup_")]
        if not existing:
            continue
        # copiar el backup a un nombre con i distinto
        src = os.path.join(str(backup_dir), existing[0])
        dst = os.path.join(str(backup_dir),
                           f"lubricentro_backup_{base_ts}{i:02d}.db")
        shutil.copy2(src, dst)

    backups_expanded = [f for f in os.listdir(str(backup_dir))
                        if f.startswith("lubricentro_backup_")]
    assert len(backups_expanded) >= 12

    database.cleanup_old_backups(max_backups=10)
    backups_after = [f for f in os.listdir(str(backup_dir))
                      if f.startswith("lubricentro_backup_")]
    assert len(backups_after) == 10, f"Esperaba 10, hay {len(backups_after)}"


def test_extract_zip_safe_rejects_path_traversal(tmp_path):
    """_extract_zip_safe debe rechazar zips con entradas absolutas o con .."""
    evil_zip = str(tmp_path / "evil.zip")
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("../escape.txt", "malicious")
    dest = str(tmp_path / "dest")
    os.makedirs(dest)
    with pytest.raises(updater.UpdateError, match="path traversal|insegura"):
        updater._extract_zip_safe(evil_zip, dest)


def test_extract_zip_safe_rejects_backslash_traversal(tmp_path):
    """_extract_zip_safe debe rechazar también rutas windows (backslash) que
    escapen del directorio destino."""
    evil_zip = str(tmp_path / "evil2.zip")
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("..\\escape.txt", "malicious")
    dest = str(tmp_path / "dest2")
    os.makedirs(dest)
    with pytest.raises(updater.UpdateError, match="path traversal|insegura"):
        updater._extract_zip_safe(evil_zip, dest)


# ---------- preparar_actualizacion ----------

PAQUETE = {
    "LubricentroWinter.exe": "exe nuevo",
    "app/app.py": "app nueva",
    "runtime/pythonw.exe": "python nuevo",
    "sesion.py": "archivo que antes no existía",
}


@pytest.fixture
def instalacion(tmp_path, monkeypatch):
    """Instalación con la versión vieja, y una carpeta de datos del local."""
    root = tmp_path / "Lubricentro Winter ñ"  # espacios y acentos, como en un escritorio real
    for ruta, texto in {
        "LubricentroWinter.exe": "exe viejo",
        "app/app.py": "app vieja",
        "app/pagina_eliminada.py": "ya no existe en la versión nueva",
        "runtime/pythonw.exe": "python viejo",
        "comprobantes/ticket_1.txt": "ticket del local",
    }.items():
        (root / ruta).parent.mkdir(parents=True, exist_ok=True)
        (root / ruta).write_text(texto, encoding="utf-8")
    monkeypatch.setattr(updater, "ROOT_DIR", str(root))
    monkeypatch.setattr(updater, "UPDATE_DIR", str(root / ".updates"))
    return root


def _publicar(monkeypatch, tmp_path, archivos=PAQUETE):
    """Arma el ZIP de una release y hace que la descarga lo entregue."""
    origen = tmp_path / "publicado.zip"
    with zipfile.ZipFile(origen, "w") as zf:
        for nombre, texto in archivos.items():
            zf.writestr(nombre, texto)

    def descargar(asset, dest_dir, progress_callback=None):
        return shutil.copy(origen, os.path.join(dest_dir, "update.zip"))

    monkeypatch.setattr(updater, "download_asset", descargar)
    return {"digest": "sha256:" + hashlib.sha256(origen.read_bytes()).hexdigest()}


def _leer(root):
    return {str(p.relative_to(root)).replace(os.sep, "/"): p.read_text(encoding="utf-8")
            for p in root.rglob("*") if p.is_file() and ".updates" not in p.parts}


def _actualizador(root, **kwargs):
    return Actualizador(str(root), log=lambda m: None, espera=0, **kwargs)


def test_actualizacion_completa(instalacion, tmp_path, monkeypatch):
    asset = _publicar(monkeypatch, tmp_path)
    antes = _leer(instalacion)
    updater.preparar_actualizacion(asset, "9.9.9")
    assert _leer(instalacion) == antes, "preparar no toca la versión instalada"

    act = _actualizador(instalacion)
    assert act.aplicar() is True
    assert _leer(instalacion) == {**PAQUETE, "comprobantes/ticket_1.txt": "ticket del local"}
    assert act.fase() == "probando"
    act.confirmar()
    assert act.fase() is None
    assert os.listdir(instalacion / ".updates") == []
    assert act.aplicar() is False


@pytest.mark.parametrize("digest, archivos, mensaje", [
    ("sha256:" + "0" * 64, PAQUETE, "no coincide"),
    (None, {"LubricentroWinter.exe": "x"}, "incompleto"),
])
def test_paquete_invalido_no_deja_nada_pendiente(instalacion, tmp_path, monkeypatch, digest, archivos, mensaje):
    asset = _publicar(monkeypatch, tmp_path, archivos)
    antes = _leer(instalacion)
    with pytest.raises(updater.UpdateError, match=mensaje):
        updater.preparar_actualizacion({"digest": digest} if digest else asset, "9.9.9")
    act = _actualizador(instalacion)
    assert act.aplicar() is False
    assert _leer(instalacion) == antes


def test_desde_el_codigo_fuente_no_se_instala(tmp_path, monkeypatch):
    monkeypatch.setattr(updater, "ROOT_DIR", str(tmp_path))
    with pytest.raises(updater.UpdateError):
        updater.preparar_actualizacion({}, "9.9.9")


@pytest.mark.parametrize("movimientos", range(9))
def test_corte_de_luz_en_cualquier_momento(instalacion, tmp_path, monkeypatch, movimientos):
    """Se corta después de N movimientos: al volver a abrir, la actualización termina bien."""
    updater.preparar_actualizacion(_publicar(monkeypatch, tmp_path), "9.9.9")
    real, hechos = os.rename, []

    def con_corte(origen, destino):
        if len(hechos) == movimientos:
            raise KeyboardInterrupt  # no es OSError: nadie lo atrapa, como un corte de luz
        hechos.append(destino)
        real(origen, destino)

    monkeypatch.setattr(os, "rename", con_corte)
    try:
        _actualizador(instalacion).aplicar()
    except KeyboardInterrupt:
        pass
    monkeypatch.setattr(os, "rename", real)

    act = _actualizador(instalacion)
    act.aplicar()
    assert act.fase() == "probando"
    act.confirmar()
    assert _leer(instalacion) == {**PAQUETE, "comprobantes/ticket_1.txt": "ticket del local"}


def test_archivo_ocupado_vuelve_atras_y_avisa(instalacion, tmp_path, monkeypatch):
    updater.preparar_actualizacion(_publicar(monkeypatch, tmp_path), "9.9.9")
    antes = _leer(instalacion)
    real = os.rename

    def ocupado(origen, destino):
        if origen == str(instalacion / "runtime"):
            raise PermissionError("en uso")
        real(origen, destino)

    monkeypatch.setattr(os, "rename", ocupado)
    act = _actualizador(instalacion)
    assert act.aplicar() is False
    assert _leer(instalacion) == antes
    assert act.fase() is None
    assert "usando los archivos" in updater.ultimo_error()


def test_version_que_no_arranca_se_descarta(instalacion, tmp_path, monkeypatch):
    updater.preparar_actualizacion(_publicar(monkeypatch, tmp_path), "9.9.9")
    antes = _leer(instalacion)
    act = _actualizador(instalacion)
    assert act.aplicar() is True
    act.rechazar()
    assert _leer(instalacion) == antes
    assert act.fase() is None
    assert "no arrancó" in updater.ultimo_error()


def test_confirmar_no_borra_la_actualizacion_siguiente(instalacion, tmp_path, monkeypatch):
    asset = _publicar(monkeypatch, tmp_path)
    updater.preparar_actualizacion(asset, "2.0.0")
    act = _actualizador(instalacion)
    act.aplicar()
    real = shutil.rmtree

    def lento(ruta, **kwargs):
        if str(ruta).endswith("anterior"):  # mientras borra lo viejo, la app prepara otra
            monkeypatch.setattr(shutil, "rmtree", real)
            updater.preparar_actualizacion(asset, "3.0.0")
        real(ruta, **kwargs)

    monkeypatch.setattr(shutil, "rmtree", lento)
    act.confirmar()
    assert act.estado()["version"] == "3.0.0"
    assert act.aplicar() is True


def test_limpia_restos_del_mecanismo_viejo(instalacion):
    (instalacion / "update.bat").write_text("viejo")
    (instalacion / "runtime").rename(instalacion / "runtime.old")
    (instalacion / ".updates").mkdir()
    (instalacion / ".updates" / "pending_update").write_text("x")
    _actualizador(instalacion).limpiar()
    assert (instalacion / "runtime" / "pythonw.exe").read_text() == "python viejo"
    assert not (instalacion / "runtime.old").exists()
    assert not (instalacion / "update.bat").exists()
    assert os.listdir(instalacion / ".updates") == []


def test_descarga_cortada_es_un_error_claro(tmp_path, monkeypatch):
    class Respuesta(io.BytesIO):
        headers = {"Content-Length": "100"}

        def geturl(self):
            return "https://example.com/x.zip"

    monkeypatch.setattr(updater.urllib.request, "urlopen", lambda *a, **k: Respuesta(b"corto"))
    with pytest.raises(updater.UpdateError, match="se cortó"):
        updater.download_asset({"browser_download_url": "https://example.com/x.zip"}, str(tmp_path))
    assert os.listdir(tmp_path) == []
