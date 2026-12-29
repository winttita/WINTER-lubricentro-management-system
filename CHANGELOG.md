# Changelog - Lubricentro Winter

Todas las versiones notables de este proyecto se documentan en este archivo.

El formato está basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.0.0/),
y este proyecto adhiere a [Versionado Semántico](https://semver.org/lang/es/).

## [Sin publicar]

### Cambiado
- README: instalación, impresora, respaldos, aviso de errores y desarrollo, según el funcionamiento actual
- Convenciones: las notas de versiones anteriores van en `docs/historial/`, y se actualiza la lista de archivos que no se suben (`CONVENTIONS.md`)
- Convenciones: los commits van a nombre de Federico Winter, sin agentes como coautores, y las ramas llevan un nombre descriptivo (`CONVENTIONS.md`, `AGENTS.md`)

### Corregido
- Release: la descripción decía "Sin commits nuevos" aunque los hubiera (`.github/workflows/release.yml`)

### Removido
- Restos de compilación, cachés de graphify y copias viejas de `release.yml` que estaban en el repositorio

## [0.6.2] - 2026-12-26

### Agregado
- Skills de pruebas para los agentes que trabajan en el repositorio: `dogfood`, `property-based-testing` y `webapp-testing` (`.claude/skills/`)
- Pruebas de secuencias mezcladas de ventas, órdenes, compras, pagos, caja y anulaciones (`tests/test_secuencias.py`)

### Corregido
- Productos sueltos: el último resto se rechazaba por stock insuficiente después de varias ventas con decimales (`database.py:add_movimiento`, `database.py:crear_venta`)
- Ventas: al escribir el motivo de anulación justo después de vender, el detalle se cerraba (`style.py:mostrar_flash`)

## [0.6.1] - 2026-12-26

### Agregado
- Aviso de errores a distancia: la app instalada envía la versión en uso y los errores no controlados, sin datos de clientes ni importes. Sin internet los conserva y los envía después (`errores.py`)

## [0.6.0] - 2026-12-26

### Agregado
- Ventas: total en vivo, descuento, dinero recibido y vuelto (`pages/7_Ventas.py`)
- Ventas y órdenes: anulación con motivo, que devuelve el stock y revierte el cobro (`database.py:anular_venta`, `database.py:anular_orden`)
- Órdenes: método de pago, cobro posterior de las pendientes y registro en caja (`database.py:crear_orden`, `database.py:cobrar_orden`)
- Caja: resumen por método de pago y diferencia al contar el efectivo (`pages/8_Caja.py`)
- Configuración: usuarios, impresora, respaldos, restauración y copia a una carpeta externa (`pages/11_Configuracion.py`)
- Compras: elección de precios con IVA, sin IVA o sin discriminar, y aviso cuando sube el costo (`pages/8_Compras.py`)
- Productos: buscador y reactivación de productos desactivados (`pages/3_Productos.py`)
- Verificación del paquete: antes de publicar se abre cada pantalla con los archivos y el Python del ZIP (`build/verify_package.py`)
- Tests automáticos en cada pull request y antes de cada release, incluida una actualización real en Windows (`.github/workflows/tests.yml`, `build/probar_actualizacion.py`)

### Cambiado
- Actualización con un clic: se descarga, se instala y se vuelve a abrir sola. Si la versión nueva no arranca, vuelve la anterior (`updater.py:preparar_actualizacion`, `build/actualizador.py`)
- Sesión: se conserva al recargar la página, junto con el carrito, durante 12 horas (`sesion.py`)
- Acceso: hay que cambiar la contraseña inicial en el primer ingreso (`sesion.py`)
- Acceso: la aplicación instalada solo acepta conexiones desde la propia PC (`build/launcher.py`)
- Caja: solo el efectivo modifica el saldo; los pagos de cuenta corriente también se asientan (`database.py:_registrar_en_caja`)
- Búsqueda de productos: ignora acentos y mayúsculas, y admite varias palabras (`database.py:buscar_productos_por_nombre`)
- Dependencias con versión fija; las de pruebas pasan a `requirements-dev.txt`

### Corregido
- Paquete de release: faltaba `fechas.py` y 7 de las 10 pantallas no abrían en la v0.5.6 (`.github/workflows/release.yml`, `build/build_windows.bat`)
- Release: se cancela si el tag no coincide con `APP_VERSION` (`.github/workflows/release.yml`)
- Launcher: ya no ejecuta pip en cada arranque, y abrirlo dos veces no inicia otra copia (`build/launcher.py`)
- Ventas: quitar un producto borraba otro y el carrito se perdía al cambiar de pantalla (`pages/7_Ventas.py`)
- Órdenes: el precio no seguía al producto elegido y quedaban productos cargados sin querer (`pages/4_Ordenes.py`)
- Productos: el botón de código F producía un error (`pages/3_Productos.py`)
- Reportes: el total repetía cada venta por cada producto vendido (`pages/9_Reportes.py`)
- Reportes e historial: las ventas de la noche figuraban en el día siguiente (`database.py:_filtro_fechas`)
- Cuenta corriente: los pendientes no coincidían con el saldo, y un cliente desactivado no podía pagar (`database.py:get_ventas_pendientes_cc`)
- Clientes con el mismo nombre: se confundían al elegirlos (`style.py:etiquetas_clientes`)
- Stock: el formulario de ajuste conservaba el stock del producto anterior (`pages/1_Stock.py`)
- Respaldos: cada interacción con la pantalla de inicio creaba uno y se perdían los anteriores; ahora se crea uno por día y se conservan los últimos 30 (`database.py:backup_diario`)
- Respaldos: una copia interrumpida ya no deja un archivo incompleto con nombre válido (`database.py:backup_db`)
- Impresora: la elección se perdía al cerrar la app (`tickets.py:impresora_configurada`)

### Removido
- Ventas: facturas A, B y C. Eran simuladas, sin CAE. Las emitidas se pueden reimprimir con la leyenda "Documento no válido como factura" (`tickets.py:generar_comprobante_texto`)
- `update.bat` y el mecanismo de actualización anterior

## [0.5.6] - 2026-08-01

### Agregado
- Ventas: campo unificado de busqueda que resuelve codigo de barras escaneado o nombre y agrega el producto al carrito con un boton (`pages/7_Ventas.py`, `database.py:resolver_producto`)
- Compras: campo de escaneo de codigo de barras que rellena el producto de la fila y autocompleta el precio costo (`pages/8_Compras.py`)
- Productos: boton "Generar codigo F" que asigna un codigo autoincremental F0001, F0002... a productos sin codigo de barras fisico, evitando colisiones con codigos EAN/UPC reales (`database.py:proximo_codigo_fraccionado`)
- Ventas: checkbox "Imprimir ticket" por venta (marcado por defecto) para no imprimir cuando el dueño no lo desea (`pages/7_Ventas.py`)
- Busqueda de productos por codigo de barras y por nombre en database (`database.py:buscar_producto_por_codigo`, `database.py:buscar_productos_por_nombre`)

### Corregido
- Tickets: el ticket de venta imprimia la fecha cruda UTC de la DB con formato distinto al de prueba; ahora todas las fechas se normalizan a hora local con formato DD/MM/AAAA HH:MM como el ticket de prueba (`tickets.py`, `fechas.py`)
- Fechas: unificacion del formato de fecha y hora en Ventas, Compras, Cuenta Corriente, Stock, Caja y Ordenes (`fechas.py:formatear_fecha_hora`)
- Carteles: los mensajes de exito/error dentro de formularios desaparecian tras el submit de Streamlit; ahora se muestran de forma persistente (flash en session_state + toast para exitos) en todas las acciones mutadoras (`style.py`)
- Mensajes de la interfaz sin emojis

### Removido
- Ventas: campo informativo "Codigo de barras" que solo mostraba nombre y stock, y selectbox "Seleccionar producto" que no vinculaba el codigo escaneado (reemplazados por el campo unificado)

## [0.5.5] - 2026-07-31

### Corregido
- Ventas: `pages/7_Ventas.py` crasheaba con `NameError` al imprimir el ticket (`imprimir_venta` se usaba antes de definirse) y con `KeyError` al buscar productos; reescrito con lookup de todo el catalogo
- `tickets.py`: `except` mal indentado causaba `SyntaxError`; directorio `comprobantes/` ahora se resuelve desde `__file__` (no depende del CWD, se escribia en cualquier lado en la app empaquetada)
- `pages/4_Ordenes.py`: `pid = item['producto']` mal indentado causaba `SyntaxError`
- Migracion de DB: `database.py:init_db` fallaba en bases legacy porque `ALTER TABLE DROP COLUMN` no permite columnas con restriccion UNIQUE; se recrea la tabla `productos` sin `codigo_interno` preservando datos
- Lista de precios: `lista_precios_pdf.py:generar_pdf` lanzaba `FPDFUnicodeEncodingException` con simbolos como el euro; se registran fuentes DejaVu Sans Unicode desde `fonts/` con fallback a Helvetica
- Contraseñas: `database.py:hash_password` pasó de SHA-256 a scrypt con salt; `_verify_password` soporta ambos formatos y `verificar_login` migra hashes legacy al loguearse; se agrega cambio de contraseña en la barra lateral (`app.py`)
- `app.py`: `TypeError` por `precio_costo`/`stock_actual`/`stock_minimo` NULL en el inventario (ahora `(p[10] or 0) * (p[7] or 0)`)
- Updater: `updater.py:_write_update_batch_secure` ya no descarta `update_retry` al inicio (solo al exito) y no mata procesos pythonw/streamlit ajenos al launcher; `update_worker.py` (codigo muerto) y `_spawn_update_worker` eliminados; `find_asset_with_checksum` y el segundo `_sanitize_filename` eliminados
- Launcher: `build/launcher.py:_recover_interrupted_update` restaura `runtime.old`/launcher `.bak` si una actualizacion queda a medio aplicar; el `import shutil` faltante causaba `NameError` en esa ruta; arranque de Streamlit espera a que el puerto responda (polling, sin `sleep(1.5)` fijo) y el puerto es configurable (`LUBRICENTRO_PORT`); `pip install` solo corre si falta alguna dependencia, no en cada arranque
- Backup: `database.py:backup_db` usa la API de backup de SQLite (copia consistente de DB viva) con fallback a `shutil.copy2`
- `app.py`: la verificacion de actualizaciones se cachea 1 hora (`_update_check_cache`), se omiten las comprobaciones repetidas al cambiar de pagina
- CI: `.github/workflows/release.yml` incluye `fonts/` en el ZIP (sin ellos el PDF de lista de precios pierde los acentos) y lo verifica

### Removido
- `debug.py` (script de depuracion sin uso)
- `update_worker.py` (codigo muerto del flujo de actualizacion)

### Agregado
- Tests de compilacion (`tests/test_compile.py`): los 26 modulos Python del repo compilan sin errores
- Tests de migracion de DB legacy (`tests/test_migration_legacy.py`)
- `requirements.txt`: `hypothesis` para tests basados en propiedades (`tests/test_property_based.py`)

## [0.5.4] - 2026-07-31

### Corregido
- Logo `centro_automotor.png` incluido en el ZIP de release y verificado en CI (`.github/workflows/release.yml`)
- Ruta del logo resuelta de forma robusta en dev y empaquetado mediante `style.py:get_logo_path`; la app omite la imagen si el archivo no existe (`app.py`)
- Lista de precios genera el PDF sin logo si el archivo no se encuentra (`lista_precios_pdf.py:generar_pdf`); modulo extraido de `10_ListaPrecios.py`

## [0.5.3] - 2026-07-30

### Corregido
- Errores runtime en ventas, ordenes, compras, stock, CC, reportes y dashboard: todos los crashes de patron stale label (selectbox con stock/precio en etiqueta por rendering condicional) erradicados en 7 archivos
- `2_Cuenta_Corriente.py`: KeyError por lookup de cliente inexistente en `cliente_ops`
- `9_Reportes.py`: StopIteration en `next()` cuando cliente sale de deuda entre renders
- `app.py`: import `subprocess` no usado eliminado, credenciales expuestas ocultas, formato de fecha robusto, info leak de ruta DB eliminado
- `tickets.py`: mapping de metodos de pago obsoletos corregido, exceptions ahora loguean a stderr en lugar de `pass` silencioso
- `database.py` (9 bugs): `TypeError` no capturado en `update_producto`/`update_servicio`, signo incorrecto en devolucion de `anular_compra`, imputacion proporcional en `get_ventas_pendientes_cc`, `registrar_movimiento_caja` no actualizaba `saldo_actual`, `cerrar_caja` no actualizaba `saldo_actual`, validacion de tipo `Entero` en `crear_venta`, año 0 convertido a None en `update_vehiculo`, linea en blanco PEP 8, docstring aclarada
- `8_Caja.py`: TypeError en formateo de montos/saldos NULL
- `10_ListaPrecios.py`: TypeError si `precio_venta` es NULL, `pdf.output()` + `bytes()` fragil segun version fpdf2, `BytesIO` no usado eliminado
- `database.py` (3 ubicaciones): indentaciones rotas corregidas

### Modificado
- Nombre del local actualizado de "LUBRICENTRO WINTER" a "Centro Automotor WINTER" en tickets, app, PDF lista de precios y titulo de pestana del navegador
- Logo `centro_automotor.png` agregado en pantalla de login, app principal y PDF de lista de precios

## [0.5.1] - 2026-07-30

### Corregido
- Updater: `updater.py:apply_update` verifica integridad del ZIP descargado antes de comprometer la actualizacion; si el ZIP esta corrupto, la UI muestra error y no se aplica
- Updater: `updater.py:download_asset` estandariza la ruta de descarga a `.updates/update.zip` (nombre fijo), evitando rutas temporales inconsistentes
- Updater: `updater.py:_write_update_batch_secure` respalda `LubricentroWinter.exe` antes de la extraccion y restaura desde `.bak` en caso de fallo
- Updater: `update.bat` agrega fallback a `Expand-Archive` de PowerShell cuando `tar -xf` no esta disponible o falla
- Updater: `update.bat` limpia `pending_update`, `update_retry` y el ZIP descargado en todos los caminos de error, evitando locks stale y loops infinitos
- Updater: `updater.py:_spawn_update_worker` reemplazado por no-op (codigo muerto que fallaba silenciosamente sin `runtime/pythonw.exe`)
- Updater: `updater.py:download_asset`:`URLError` referenciaba una variable eliminada (`safe_name`) causando `NameError`; corregido
- Launcher: `build/launcher.py:check_and_launch_update` agrega proteccion de reintentos (maximo 3 intentos registrados en `.updates/update_retry`); al agotarse, limpia el estado y arranca normalmente
- Launcher: `build/launcher.py:_cleanup_orphan_update_artifacts` limpia `update.bat` y `update_retry` huerfanos al inicio normal
- App: `app.py` captura errores de `apply_update` (ZIP corrupto, checksum invalido) y muestra mensaje al usuario en lugar de crashear

### Removido
- Updater: llamada a `update_worker.py` eliminada del flujo de actualizacion (el .bat es el unico mecanismo de aplicacion)

## [0.5.0] - 2026-07-30

### Agregado
- Aumento de precios por proveedor: modalidad general y parcial con busqueda y seleccion por checkboxes (F01)

### Corregido
- Ventas: precio unitario tomaba precio de costo en vez de precio de venta (B04)
- Ventas: precio ahora se muestra al seleccionar producto sin necesidad de presionar "Agregar" (B03)
- Ventas: carrito inicia vacio y se agrega campo de codigo de barras (B02)
- Ventas: se agrega diagnostico a impresora para identificar fallas (B01)
- Stock: ajustes muestran stock actual al seleccionar producto (B07)
- Compras: carrito inicia vacio (B07)
- Productos: se elimina campo codigo_interno de UI y BD (B06)
- Reportes: selector de periodo cambiado a deslizador visual (B05)
- Tickets: se corrigen saltos de linea antes del corte (B01)

### Removido
- Columna codigo_interno de la tabla productos

## [0.4.4] - 2026-07-28

### Corregido
- Validación de nombre vacío en `add_categoria()`, `add_proveedor()`, `add_producto()`, `add_orden_detalle()`: ahora retornan `False` en lugar de insertar filas vacías
- Validación de cantidad <= 0 en `add_orden_detalle()`: retorna `False` si cantidad es 0 o negativa
- Límite de descarga de actualización aumentado de 100 MB a 300 MB (el ZIP con runtime empaquetado pesa ~150 MB)
- Manejo de errores en bloque de actualización: la UI ya no se rompe si falla la verificación de versión o la descarga
- `APP_VERSION` en `updater.py` sincronizada con la versión de release (0.4.4)

### Agregado
- `seed_data.py`: script para generar datos de prueba en todos los módulos del sistema

## [0.4.1] - 2026-07-27

### Corregido
- Nombre del asset de actualización: `build/build_windows.bat` ahora genera `LubricentroWinter.zip` (sin versión) para coincidir con `updater.find_asset()` y permitir detección automática de actualizaciones
- Sistema de actualización: Reemplazado `update.bat` por watchdog en Python (`app/update_worker.py`) lanzado vía `runtime\pythonw.exe` (sin ventana) para extracción segura y relanzamiento
- Fallback de ruta de base de datos: Eliminado `os.getcwd()` en `database._resolve_data_paths()` para evitar que la DB aparente "desaparecer" si `os.makedirs` falla
- Compatibilidad hacia atrás: `updater.find_asset()` ahora tiene fallback por substring para detectar assets nombrados `LubricentroWinter_vX.Y.Z.zip` (builds antiguos)
- Versionado de esquema: Añadida tabla `_schema_version` en `database.init_db()` para migraciones futuras
- Ubicación de DB visible: `app.py` sidebar muestra `st.caption(f"DB: {db.DB_NAME}")` para transparencia
- Corrección de typos: "Lubricantro" → "Lubricentro" en comentarios, documentación y nombres de archivos internos

### Agregado
- Nuevo watchdog de actualización: `app/update_worker.py` script que espera salida de app, extrae ZIP con validación de path traversal, y relanza launcher
- Mejor manejo de errores en actualización: Logging a `_logs/update_error.log` en lugar de silenciar fallos

### Corregido
- Sistema de actualizaciones automaticas completamente reescrito. `updater._write_update_batch_secure` (`updater.py:350`) ahora usa `taskkill /F /IM` + `tar -xf` nativo de Windows 11 (sin dependencias de Python externo ni PowerShell), eliminando la ventana `findstr` bloqueante, el error `failed to load python DLL` y el bloqueo hasta `Ctrl+C`.
- Eliminada la duplicacion de escritores de `update.bat`: `build/launcher._write_update_batch` fue removido. Ahora solo `updater.apply_update` escribe el batch, y el launcher (`build/launcher.py:check_and_launch_update`) solo lo lanza si el lock esta presente.
- Eliminado `pause` en las ramas de error del `update.bat` (`updater.py:401`, `updater.py:411`) que bloqueaba el flujo desatendido. Reemplazado por log en `%ROOT%\_logs\update_error.log`.
- Barra de progreso y ETA durante la descarga de la actualizacion (`app.py:95`): `st.progress` con media movil de velocidad (5 muestras) y segundos restantes estimados.
- "Consumidor Final" restaurado como primera opcion visible del selector de cliente en el modulo Ventas (`pages/7_Ventas.py:71`). Eliminado el expander roto que oculta la opcion.
- Filtro del Historial de Ventas (`pages/7_Ventas.py:254`) ahora incluye "Consumidor Final" como filtro explicito para ventas sin cliente (`cliente_id IS NULL`).
- Icono del .exe ahora aplica en builds del CI: `.github/workflows/release.yml:53` agrega `--uac-admin --icon build/icon.ico`. Antes los builds locales incluian icono pero el CI lo omitia, resultando en exe con icono generico de PyInstaller.

### Agregado
- Preservacion de datos de usuario entre actualizaciones: `lubricentro.db` y `backups/` ahora viven en `%APPDATA%\LubricentroWinter\` (Windows) o `~/.local/share/LubricentroWinter/` (Linux) en lugar del directorio de instalacion. Migracion automatica: `database._migrate_legacy_db_location` mueve DBs existentes al primer arranque, preservando datos cargados.
- Funcion `_resolve_data_paths` y constante `DATA_DIR_NAME` en `database.py` para resolver el directorio de datos por SO.
- Backup automatico de la DB al iniciar la app y antes de aplicar una actualizacion (`app.py:18`, `app.py:139`). `cleanup_old_backups` mantiene los ultimos 10.
- `database.get_ventas` acepta `only_consumidor_final=False` para filtrar ventas a Consumidor Final.
- Infraestructura de tests del updater en Docker: `docker/Dockerfile` (python:3.12-slim + tar + sqlite3), `docker/test_updater.py` (8 casos: preservacion de DB, migracion legacy, backup+cleanup, path traversal en zip, sanitize_filename), `docker/run_tests.sh`.

### Cambiado
- `app.py` ya no lanza el `update.bat` desde un `threading.Thread` con `sleep(4)`. Ahora lanza el `.bat` directo con `subprocess.Popen` (DETACHED_PROCESS + CREATE_NO_WINDOW) y `os._exit(0)` inmediato.
- CI renombra el asset de release a `LubricetroWinter.zip` (sin version en el filename) para que `updater.find_asset` lo encuentre por nombre exacto. La version queda en el tag y el body de la release.
- `build/LubricentroWinter.spec` agrega `icon='icon.ico'` para mantener alineacion con el build script.

### Infraestructura
- Tests: 90 pasan (82 originales + 8 nuevos del updater en `docker/test_updater.py`).


## [0.3.0] - 2026-07-23

### Agregado
- Sistema de autenticación con login (usuario `admin` / contraseña `winter1234`), sesiones y logout en sidebar
- Página **Gestión** (renombrada de Configuración): unifica Clientes, Vehículos, Categorías, Proveedores y Servicios
- Página **Stock**: Stock Actual (con búsqueda y alertas), Movimientos (filtros y resumen), Ajustes (con permisos admin/supervisor)
- Página **Cuenta Corriente**: lista deudores con antigüedad, detalle de movimientos, registro de pagos parciales/totales con selección de tickets a imputar
- Página **Órdenes de Servicio**: creación con cliente + vehículo filtrado, tabla dinámica de servicios y productos (descuenta stock), totales y confirmación
- Impresión automática de ticket/factura A/B/C al confirmar venta (usa `tickets.py` + `win32print`/`lp`)
- Botón 🗑️ (emoji) en lugar de "Quitar" en la tabla de ventas
- Precio no editable en ventas (se autocompleta del producto, solo modificable desde Productos o Compras)
- Aumento porcentual de precios por proveedor en Gestión (nuevo botón "Aplicar aumento" en cada proveedor)
- Ocultación del mensaje "Press Enter to submit form" en todos los formularios mediante CSS global (`style.py`)
- Validación de cliente duplicado en creación: muestra "Cliente Existente"
- Campo email opcional en creación de clientes (no lanza error si está vacío)

### Cambiado
- Renombrada sección "Configuración" → "Gestión" en sidebar y navegación
- Movida sección "Vehículos" desde página propia a dentro de Gestión
- Eliminadas páginas independientes: `4_Movimientos_Stock.py` y `5_Ajustes_Stock.py` (unificadas en `1_Stock.py`)
- `crear_venta` en `database.py` ahora inserta `tipo_movimiento='venta'` en `cuenta_corriente`
- `get_clientes_con_deuda` y `get_movimientos_cuenta_corriente` incluyen columnas de antigüedad, tipo y método de pago
- Reportes (tab "Cta. Corriente") actualizados para reflejar nuevas columnas
- Sidebar actualizado con nuevas secciones: Cuenta Corriente, Órdenes de Servicio, Gestión

### Corregido
- Error `ValueError: 5 columns passed, passed data had 7 columns` en Reportes → Cta. Corriente (DataFrame ahora tiene 7 y 12 columnas según corresponda)
- Precios en ventas ya no son editables (evita desviación del precio de lista)
- `get_ventas_pendientes_cc` calcula correctamente el pendiente por venta usando `ventas_imputadas`

### Seguridad
- Migración BD: tabla `cuenta_corriente` agrega columnas `tipo_movimiento`, `metodo_pago`, `observacion`, `usuario_id`, `ventas_imputadas`
- Login obligatorio en todas las páginas (guards en `app.py` y cada `pages/*.py`)
- Contraseña por defecto `winter1234` hasheada con SHA-256 (no texto plano)

### Infraestructura
- Build scripts (`build/build_windows.bat`, `.github/workflows/release.yml`) preparados para firma digital condicional con `signtool` (requiere certificado)
- Nuevo `style.py` para inyección CSS global
- Tests: 82 tests pasan (9 nuevos: autenticación, cuenta corriente pagos, aumento proveedor)


## [0.2.7] - 2026-07-21

### Agregado
- Icono personalizado para el ejecutable Windows (`build/icon.ico`): bidon minimalista de lubricante con gota dorada, multiresolucion (16x16, 32x32, 48x48, 64x64, 128x128, 256x256, 512x512) para mejorar la identificacion visual de la aplicacion en el escritorio y el explorador de archivos.

### Corregido
- Ninguno en esta release.

## [0.2.6] - 2026-07-21

### Corregido
- Aparicion de ventana de terminal con el comando `find "%PID%"` bloqueante durante la aplicacion de actualizaciones en `build/launcher.py:_write_update_batch`: el comando `find` de `cmd` esperaba entrada de STDIN de forma interactiva, deteniendo el proceso hasta que el usuario presionaba `Ctrl+C`. Se reemplazo por `findstr /C:"%PID%"` con redireccion `< nul` no interactiva.
- Falta del flag `CREATE_NO_WINDOW` en `build/launcher.py:check_and_launch_update` y `build/launcher.py:main` al lanzar `cmd /c update.bat`: el subproceso abria una consola visible. Ahora se combina con `DETACHED_PROCESS` y `CREATE_NEW_PROCESS_GROUP`.
- Llamada a PowerShell visible durante la descompresion del ZIP: se agrego `-WindowStyle Hidden` al comando `Expand-Archive` en `build/launcher.py:_write_update_batch`.
- Bloqueo `pause` en la rama de error del `update.bat`: impedia continuar el flujo automatico si la descompresion fallaba. Se elimino para mantener el flujo desatendido.

### Cambiado
- Flujo de actualizacion totalmente automatico en `build/launcher.py`: descarga, descompresion, reemplazo del `.exe` y relanzamiento ahora ocurren sin intervencion del usuario, en segundo plano y sin ventanas de terminal visibles.

## [0.2.5] - 2026-07-21

### Agregado
- Validacion explicita de items y stock en `database.py:crear_venta`: retorna `(venta_id, numero, error_msg)` con mensaje especifico para cada caso (items vacios, producto inactivo, stock insuficiente, error de movimiento)
- Calculo de IVA incluido para `factura_a` en `database.py:crear_venta`: `subtotal = total / 1.21`, `iva = total - subtotal` (antes el IVA se sumaba al precio, duplicando el impuesto)
- Parametro `conn` opcional en `database.py:add_movimiento` para reutilizar la conexion del caller y evitar bloqueos SQLite cuando la operacion se realiza dentro de una transaccion abierta
- IU dinamica en la pagina de Compras (`pages/8_Compras.py`): se reemplaza el formulario estatico de 3 productos por una lista en `session_state` con agregar/quitar filas
- Busqueda lazy, vista previa y carrito mejorado en `pages/7_Ventas.py`: feedback de stock insuficiente en el carrito y totales coherentes con el tipo de comprobante (`calcular_totales`)
- Suite de tests ampliada para `crear_venta`: cubre stock insuficiente, factura A con IVA incluido, ticket/factura B/factura C sin IVA, producto inactivo e items vacios (`tests/test_database.py`)
- Dependabot para dependencias pip y GitHub Actions (`.github/dependabot.yml`)
- Plantillas de issues para reporte de bugs y solicitud de funciones (`.github/ISSUE_TEMPLATE/`)
- Workflow de CodeQL para analisis estatico de Python (`.github/workflows/codeql.yml`)

### Corregido
- Error `database is locked` en `database.py:crear_venta` y `database.py:crear_orden_servicio`: `add_movimiento` abria una segunda conexion mientras la primera mantenia una transaccion sin commitear; ahora usa la misma conexion del caller
- Calculo incorrecto de IVA en `database.py:crear_venta` para `factura_a`: el precio de venta ya incluye el IVA, por lo que la version anterior lo sumaba de mas sobre el total
- Llamada a `crear_venta` en `pages/7_Ventas.py` que desconocia la nueva firma de 3 valores y mostraba mensaje generico sin informacion del error

### Cambiado
- `database.py:crear_venta` ahora retorna tupla de 3 valores `(venta_id, numero_comprobante, error_msg)`, antes `(venta_id, numero_comprobante)`. Cambio que rompe compatibilidad: callers previos que esperan 2 valores deben actualizarse
- Eliminacion de emojis prohibidos en textos visibles de `pages/7_Ventas.py` y `pages/8_Compras.py` para cumplir CONVENTIONS.md

## [0.2.4] - 2026-07-20

### Agregado
- Stock inicial al crear producto: nuevo campo opcional en formulario de productos (`pages/3_Productos.py`)
- Módulo de compras a proveedores: tabla `compras` y `detalle_compras`, funciones `crear_compra`, `get_compras`, `get_detalle_compra`, `anular_compra` (`database.py`)
- Página de Compras (`pages/8_Compras.py`) con formulario de carga e historial con anulación
- Convenciones del proyecto (`CONVENTIONS.md`) con reglas de tono, emojis, versionado, commits y CI/CD
- Referencia a CONVENTIONS.md desde AGENTS.md para carga automática en cada sesión
- Seed de usuario admin por defecto en `init_db` para evitar violación de FK en ajustes de stock

### Corregido
- Error "cannot be modified after the widget with key codigo_barras_scanner is instantiated" en `pages/3_Productos.py`: se reemplazó asignación directa por patrón de bandera
- Error "Error al aplicar el ajuste" en `database.py:crear_ajuste_stock`: no se registraba el movimiento de stock y fallaba por FK violation (falta de usuario admin en la tabla usuarios)
- Eliminación de emojis prohibidos en las descripciones de GitHub Releases (workflow `.github/workflows/release.yml`) para cumplir con CONVENTIONS.md

### Cambiado
- `database.py:add_producto` ahora acepta `stock_inicial` opcional (default 0) y registra movimiento de compra inicial si > 0
- Actualización automática mejorada: al descargar una actualización, la app se cierra sola y se reabre automáticamente actualizada sin intervención manual
- Actualización de actualizaciones: se oculta la ventana de PowerShell durante la descompresión de archivos ZIP para mejorar la experiencia visual

## [0.2.3] - 2026-07-18

### Agregado
- **Nuevas tablas de base de datos**: usuarios, ajustes_stock, ventas, venta_items, cuenta_corriente
- **Sistema de usuarios**: Roles (admin, supervisor, operador) con autenticación básica
- **Ajustes de stock con auditoría**: Registro de cambios de stock con motivo, usuario y diferencia
- **Punto de Venta (POS)**: Carrito de compras, búsqueda por código de barras/nombre, selección de cliente
- **Gestión de ventas**: Comprobantes (Factura A/B, Nota de Crédito, Ticket), métodos de pago, IVA automático
- **Cuenta Corriente**: Registro de deudas de clientes, historial de movimientos, reporte de deudores
- **Edición de entidades**: Funciones `update_categoria`, `update_proveedor`, `update_producto`, `update_cliente`, `update_vehiculo`, `update_servicio`
- **Nuevas páginas Streamlit**: Configuración unificada (Categorías + Proveedores), Ajustes de Stock, Ventas/POS, Reportes extendidos

### Corregido
- Reporte de ingresos/egresos: ahora cierra correctamente la conexión a base de datos
- Validaciones de stock en creación de ventas (evita venta sin stock)
- Manejo de errores en constraints únicos (código de barras, nombres duplicados)
- **Updater**: Función `_write_update_batch` faltante que causaba error "name 'write_update_bat' is not defined" al descargar e instalar actualizaciones

### Cambiado
- Reorganización de páginas: Categorías y Proveedores unificadas en Configuración (0_Configuracion.py)
- Páginas removidas: 1_Categorias.py, 2_Proveedores.py, 5_Clientes.py, 7_Servicios.py, 8_OrdenesServicio.py
- Páginas renombradas: 5_Ajustes_Stock.py, 7_Ventas.py

## [0.2.2] - 2026-07-17

### Agregado
- **Visualización de versión en sidebar**: La versión actual ahora se muestra en la barra lateral de la aplicación
- **Verificación automática de actualizaciones**: La aplicación comprueba actualizaciones disponibles al iniciar
- **Interfaz mejorada de actualización**: UX optimizada para el proceso de descarga e instalación de actualizaciones
- **Workflow de CI/CD automatizado**: GitHub Actions para compilación y liberación de releases de Windows
- **AGENTS.md**: Documentación de arquitectura para asistentes de código (integración con graphify)

### Corregido
- Sintaxis de scripts PowerShell en workflow de GitHub Actions
- Manejo de errores robusto con try/catch y validación de códigos de salida
- Ruta absoluta para `get-pip.py` en instalación de Python embebido
- Logging y diagnóstico mejorado en proceso de build

### Cambiado
- Refactorización de scripts de build para mayor confiabilidad
- Validación de pasos críticos con verificación de códigos de salida

## [0.2.1] - 2026-07-17

### Agregado
- **Auto-actualización completa**: Mecanismo de swap .exe tras cerrar la aplicación (`update.bat`)
- **Reinicio automático**: La aplicación se reinicia sola tras aplicar la actualización

### Corregido
- **KeyError en productos**: Manejo correcto cuando no hay categorías o proveedores cargados
- Prevención de errores al acceder a claves inexistentes en diccionarios de productos

## [0.2.0] - 2026-07-17

### Agregado
- **Sistema de backups automático**: Backup al iniciar la aplicación
- **Botón de backup manual**: Opción para crear backups bajo demanda
- **Limpieza de backups antiguos**: Retención configurable (por defecto 10 backups)
- **Sistema de actualizaciones remotas**: Descarga e instalación desde GitHub Releases
- **Launcher .exe para Windows**: Ejecutable nativo compilado con PyInstaller

### Corregido
- Registro de adapter datetime→ISO 8601 para SQLite (compatibilidad Python 3.12+)

## [0.1.0] - 2026-07-16

### Agregado
- **Fase 5 completa**: Reportes de ventas, inventario y balance
- **Fase 4 completa**: Clientes, vehículos, servicios y órdenes de servicio
- Pruebas unitarias con pytest
- Base del sistema de gestión de lubricentro

---

## Formato de versiones

- **MAJOR** (X.0.0): Cambios incompatibles en API/UX
- **MINOR** (0.X.0): Nuevas funcionalidades compatibles
- **PATCH** (0.0.X): Correcciones de bugs compatibles

## Convenciones de commits

Este proyecto sigue [Conventional Commits](https://www.conventionalcommits.org/):

- `feat:` - Nueva funcionalidad
- `fix:` - Corrección de bug
- `docs:` - Cambios en documentación
- `style:` - Formato, punto y coma, etc. (sin cambio de lógica)
- `refactor:` - Refactorización de código
- `perf:` - Mejora de rendimiento
- `test:` - Añadir o modificar tests
- `chore:` - Tareas de mantenimiento, dependencias, build
- `ci:` - Cambios en configuración de CI/CD
