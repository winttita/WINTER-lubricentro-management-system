# Graph Report - winter-lubricentro-management-system  (2026-12-29)

## Corpus Check
- 77 files · ~120,142 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 1228 nodes · 2342 edges · 94 communities (85 shown, 9 thin omitted)
- Extraction: 100% EXTRACTED · 0% INFERRED · 0% AMBIGUOUS · INFERRED: 6 edges (avg confidence: 0.7)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `50ed68c4`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- updater.py
- test_database.py
- get_connection
- database.py
- add_movimiento
- get_movimientos
- _crear_producto_con_stock
- tickets.py
- formatear_fecha_hora
- crear_venta
- graphify.js
- get_venta_completa
- opencode.json
- init_db
- crear_ajuste_stock
- get_ajustes_stock
- get_clientes_con_deuda
- Diseño: Correcciones UX en Compras, Ventas e IVA para v0.2.5
- get_cuenta_corriente_cliente
- get_movimientos_cuenta_corriente
- get_reporte_ingresos_egresos
- get_reporte_inventario
- get_reporte_ventas
- get_reporte_ventas_detallado
- get_ventas
- update_categoria
- update_proveedor
- update_producto
- update_cliente
- update_vehiculo
- update_servicio
- optimized-prompt.md
- prompt_optimizado.md
- get_compras
- Documentar Código
- 7_Ventas.py
- 8_Compras.py
- get_logo_path
- Sistema de Gestión para LUBRICENTRO WINTER
- Agente de Testing
- test_get_ventas_pendientes_cc_tras_pago_parcial
- crear_compra
- get_cuenta_corriente_cliente
- get_detalle_compra
- get_reporte_ventas
- get_ultimo_numero_comprobante
- get_reporte_ingresos_egresos
- update_cliente
- check_for_update
- get_reporte_ventas
- get_ventas
- find_asset
- update_producto
- update_vehiculo
- test_add_movimiento_uso_interno
- test_add_movimiento_tipo_invalido
- test_add_movimiento_tipo_nulo
- backup_db
- test_registrar_pago_cc_con_ventas_imputa_pago
- imprimir_venta
- [0.5.3] - 2026-07-30
- get_ultimo_numero_comprobante
- update_producto
- update_cliente
- registrar_movimiento_caja
- reactivar_cliente
- test_registrar_pago_cc_cliente_inexistente_devuelve_false
- test_registrar_pago_cc_registra_tipo_movimiento_pago
- test_crear_venta_cuenta_corriente_registra_tipo_venta
- test_registrar_pago_cc_cliente_inexistente_devuelve_false
- test_get_movimientos_cuenta_corriente_incluye_tipo_y_metodo
- test_get_clientes_con_deuda_incluye_antiguedad
- test_get_movimientos_cuenta_corriente_incluye_tipo_y_metodo
- test_aumentar_precios_proveedor
- test_aumentar_precios_por_lista_happy_path
- test_aumentar_precios_por_lista_porcentaje_negativo
- test_aumentar_precios_por_lista_ids_inexistentes
- test_get_productos_por_proveedor_happy_path
- test_get_productos_por_proveedor_happy_path
- temp_db
- test_get_precios_para_lista_solo_activos_con_stock
- test_add_producto_con_stock_inicial
- [0.5.1] - 2026-07-30
- test_fechas.py
- Global Constraints
- Global Constraints

## God Nodes (most connected - your core abstractions)
1. `get_connection()` - 111 edges
2. `add_producto()` - 74 edges
3. `add_proveedor()` - 49 edges
4. `add_categoria()` - 46 edges
5. `get_productos()` - 41 edges
6. `crear_venta()` - 39 edges
7. `_crear_dependencias()` - 38 edges
8. `_crear_producto_con_stock()` - 30 edges
9. `add_movimiento()` - 28 edges
10. `add_cliente()` - 24 edges

## Surprising Connections (you probably didn't know these)
- `instalar_actualizacion()` --calls--> `registrar()`  [EXTRACTED]
  app.py → errores.py
- `instalar_actualizacion()` --calls--> `find_asset()`  [EXTRACTED]
  app.py → updater.py
- `instalar_actualizacion()` --calls--> `preparar_actualizacion()`  [EXTRACTED]
  app.py → updater.py
- `test_db_migrates_from_legacy_location()` --calls--> `_resolve_data_paths()`  [EXTRACTED]
  tests/test_updater.py → database.py
- `_crear_producto_con_stock()` --calls--> `get_connection()`  [EXTRACTED]
  tests/test_database.py → database.py

## Import Cycles
- None detected.

## Communities (94 total, 9 thin omitted)

### Community 0 - "updater.py"
Cohesion: 0.13
Nodes (20): Exception, test_descarga_cortada_es_un_error_claro(), test_desde_el_codigo_fuente_no_se_instala(), clear_update_dir(), download_asset(), instalable(), _main(), preparar_actualizacion() (+12 more)

### Community 1 - "test_database.py"
Cohesion: 0.15
Nodes (12): 10. Actualización de este documento, 11. Uso de este documento, 1. Propósito y alcance, 2. Tono y estilo, 3. Prohibición de emojis, 4. Versionado (SemVer), 5. Releases y CHANGELOG, 6. Conventional Commits (+4 more)

### Community 2 - "get_connection"
Cohesion: 0.29
Nodes (8): buscar_productos_por_nombre(), normalizar_texto(), Devuelve el texto en minúsculas y sin acentos, para comparar búsquedas., Busca productos activos cuyo nombre contiene todas las palabras del termino, Resuelve un termino a un unico producto: codigo de barras exacto, nombre     exa, resolver_producto(), test_resolver_producto_solo_espacios_devuelve_none(), test_resolver_producto_termino_vacio_devuelve_none()

### Community 3 - "database.py"
Cohesion: 0.25
Nodes (7): After Code Changes, AGENTS.md - Lubricentro Project, Auto-load Graphify Context on Session Start, Project Conventions, Project Structure, Quick Queries During Session, Testing Skills

### Community 4 - "add_movimiento"
Cohesion: 0.15
Nodes (12): [0.1.0] - 2026-07-16, [0.2.6] - 2026-07-21, [0.5.4] - 2026-07-31, [0.6.1] - 2026-12-26, Agregado, Agregado, Cambiado, Changelog - Lubricentro Winter (+4 more)

### Community 5 - "get_movimientos"
Cohesion: 0.05
Nodes (55): add_movimiento(), anular_compra(), get_movimientos(), Registra un movimiento de stock y actualiza el stock_actual del producto.     Re, Quita el residuo de la suma binaria (0.3 - 0.1 - 0.1 = 0.0999...).     Sin esto,, Anula una compra revirtiendo el stock de cada producto.     Retorna True si se a, _redondear_cantidad(), _crear_producto_con_stock() (+47 more)

### Community 6 - "_crear_producto_con_stock"
Cohesion: 0.46
Nodes (7): _assert_pantalla_principal(), _run_login(), _run_principal(), test_login_con_logo(), test_login_sin_logo_no_falla(), test_principal_con_logo(), test_principal_sin_logo_no_falla()

### Community 7 - "tickets.py"
Cohesion: 0.05
Nodes (32): Determinism as a property, Generating Property-Based Tests, Pin the edge cases you already know about, Put constraints in the strategy, not in `assume()`, Settings, Testing the error path, Classification, Failure patterns that recur (+24 more)

### Community 8 - "formatear_fecha_hora"
Cohesion: 0.30
Nodes (10): FPDF, generar_pdf(), Registra la fuente DejaVu Sans Unicode y devuelve el nombre de familia., Genera un PDF de la lista de precios agrupada por proveedor.      Usa fuente Uni, _register_unicode_font(), test_generar_pdf_con_campos_none_no_falla(), test_generar_pdf_con_logo(), test_generar_pdf_con_logo_inexistente_no_falla() (+2 more)

### Community 9 - "crear_venta"
Cohesion: 0.11
Nodes (33): BaseException, activar(), _Captura, _describir(), _encolar(), _enviar(), enviar_pendientes(), _envio_activo() (+25 more)

### Community 11 - "get_venta_completa"
Cohesion: 0.50
Nodes (4): get_venta_completa(), get_venta_detalle(), Obtiene el detalle de una venta., Obtiene venta completa con cabecera y items.

### Community 12 - "opencode.json"
Cohesion: 0.50
Nodes (3): plugin, $schema, .opencode/plugins/graphify.js

### Community 13 - "init_db"
Cohesion: 0.29
Nodes (7): [0.4.1] - 2026-07-27, Agregado, Agregado, Cambiado, Corregido, Corregido, Infraestructura

### Community 14 - "crear_ajuste_stock"
Cohesion: 0.33
Nodes (6): [0.3.0] - 2026-07-23, Agregado, Cambiado, Corregido, Infraestructura, Seguridad

### Community 15 - "get_ajustes_stock"
Cohesion: 0.06
Nodes (30): Accessibility, Categories, Console / Errors, Content, Contents, Exploration Checklist, Functional, Issue Taxonomy (+22 more)

### Community 16 - "get_clientes_con_deuda"
Cohesion: 0.06
Nodes (32): 1. Manejo de caja (simple), 2. IntegrityError faltantes (rápido), 3. Carteles de éxito/error consistentes, 4. Soft delete de clientes, 5. Validación de fracciones en productos "Entero", Acciones, Archivos a modificar, Archivos a revisar (+24 more)

### Community 17 - "Diseño: Correcciones UX en Compras, Ventas e IVA para v0.2.5"
Cohesion: 0.17
Nodes (18): crear_orden(), item(), Reglas de negocio: caja, anulaciones, órdenes, cuenta corriente, compras, usuari, stock(), test_anular_venta_revierte_todo(), test_descuento(), test_iva_de_la_compra(), test_los_pendientes_suman_el_saldo() (+10 more)

### Community 18 - "get_cuenta_corriente_cliente"
Cohesion: 0.09
Nodes (21): 1. Obtener el Certificado, 2. Configurar Secrets en GitHub, 3. Build Local con Firma (Windows), 4. Build en GitHub Actions (CI/CD), 5. Configuración del Launcher (`--uac-admin`), 6. Troubleshooting Común, 6. Verificación Manual, 7. Renovación Anual (+13 more)

### Community 19 - "get_movimientos_cuenta_corriente"
Cohesion: 0.11
Nodes (17): 1. Contexto y motivacion, 2. Alcance, 3. Decisiones confirmadas con el usuario, 4.10 Nueva funcionalidad - Aumento de precios (F01), 4.1 Ventas - Correccion de precio (B04), 4.2 Ventas - Autocompletado de precio (B03), 4.3 Ventas - Carrito vacio y scanner (B02), 4.4 Ventas - Impresora (B01) (+9 more)

### Community 20 - "get_reporte_ingresos_egresos"
Cohesion: 0.50
Nodes (4): [0.2.2] - 2026-07-17, Agregado, Cambiado, Corregido

### Community 21 - "get_reporte_inventario"
Cohesion: 0.50
Nodes (4): [0.2.3] - 2026-07-18, Agregado, Cambiado, Corregido

### Community 22 - "get_reporte_ventas"
Cohesion: 0.06
Nodes (58): crear_ajuste_stock(), get_reporte_inventario(), Reporte de inventario actual: productos con stock y valorizacion., Actualiza los datos de un producto existente., Actualiza los datos de un servicio existente., Crea un ajuste de stock con auditoría.     Inserta el movimiento en la misma tra, update_producto(), update_servicio() (+50 more)

### Community 23 - "get_reporte_ventas_detallado"
Cohesion: 0.08
Nodes (26): cambiar_password(), hash_password(), Genera un hash scrypt con salt de la contraseña.          Formato: scrypt$N$r$p$, Verifica una contraseña contra un hash almacenado.          Soporta:     - scryp, Verifica credenciales de usuario.          Devuelve un dict con user_id, nombre,, Actualiza la contraseña de un usuario y cierra sus sesiones guardadas., verificar_login(), _verify_password() (+18 more)

### Community 24 - "get_ventas"
Cohesion: 0.50
Nodes (4): [0.2.4] - 2026-07-20, Agregado, Cambiado, Corregido

### Community 25 - "update_categoria"
Cohesion: 0.14
Nodes (4): RuleBasedStateMachine, Negocio, Secuencias mezcladas de operaciones, generadas con Hypothesis.  Después de cada, El modelo guarda cantidades e importes como enteros: centésimos y centavos.

### Community 26 - "update_proveedor"
Cohesion: 0.15
Nodes (12): Global Constraints, Release v0.5.0 - Correcciones y mejoras - Plan de Implementacion, Task 10: Verificacion final y release, Task 1: B04 - Corregir precio_venta en Ventas, Task 2: B06 - Migrar BD: eliminar columna codigo_interno, Task 3: B06 - Actualizar indices en UI y tests, Task 4: B05 - Cambiar selectbox a select_slider en Reportes, Task 5: B07 - Carrito vacio en Compras (+4 more)

### Community 27 - "update_producto"
Cohesion: 0.24
Nodes (17): _actualizador(), instalacion(), _leer(), _publicar(), Pruebas del sistema de actualizaciones y de la ubicación de la base de datos., Instalación con la versión vieja, y una carpeta de datos del local., Arma el ZIP de una release y hace que la descarga lo entregue., Se corta después de N movimientos: al volver a abrir, la actualización termina b (+9 more)

### Community 28 - "update_cliente"
Cohesion: 0.18
Nodes (10): Data flow after fix, File Structure, Global Constraints, Self-Review Checklist, Task 1: Refactor updater.py — verify ZIP integrity, standardize path, remove worker, Task 2: Fix update.bat — cleanup on error, .exe backup, extraction fallback, Task 3: Add retry protection to launcher.py, Task 4: Improve app.py feedback (+2 more)

### Community 29 - "update_vehiculo"
Cohesion: 0.22
Nodes (8): Change, Commit, git diff, Notas adicionales, Status: DONE, Summary, Task 1 Report — B04: Corregir precio_venta index en Ventas, Verificación de índices

### Community 30 - "update_servicio"
Cohesion: 0.11
Nodes (43): add_producto(), proximo_codigo_fraccionado(), Devuelve el siguiente codigo F-XXXX libre para productos sin codigo de barras fi, _crear_dependencias(), El mismo producto en 2 filas: la suma no debe superar el stock., Compra con el mismo producto en 2 filas: anular con stock suficiente funciona., Stock insuficiente debe retornar mensaje especifico, no (None, None)., Factura A: precio_venta ya incluye IVA. Total = subtotal_neto + iva = precio_fin (+35 more)

### Community 31 - "optimized-prompt.md"
Cohesion: 0.13
Nodes (14): Correcciones UX Compras, Ventas e IVA v0.2.5 - Implementation Plan, Global Constraints, Task 10: Actualizar APP_VERSION en updater.py y crear release v0.2.5, Task 11: Verificación final y commit final, Task 1: Tests nuevos para database.py - crear_venta, Task 2: Actualizar firma y logica de crear_venta en database.py, Task 3: Implementar UI dinamica en pages/8_Compras.py, Task 4: Implementar busqueda lazy, vista previa y carrito en pages/7_Ventas.py (+6 more)

### Community 32 - "prompt_optimizado.md"
Cohesion: 0.13
Nodes (14): 1. Contexto y motivacion, 2. Alcance, 3. Decisiones confirmadas con el usuario, 4.1 Modulo de Compras - UI dinamica, 4.2 Modulo de Ventas - Busqueda, vista previa y cantidades, 4.3 Manejo de IVA - Factura A con precio IVA incluido, 4.4 Validacion de stock y mensajes de error especificos, 4. Diseno por componente (+6 more)

### Community 33 - "get_compras"
Cohesion: 0.15
Nodes (13): backup_diario(), cleanup_old_backups(), copiar_backup_externo(), get_config(), listar_backups(), Elimina los backups más antiguos, conservando solo los últimos max_backups., Crea un respaldo si todavia no hay uno de hoy y conserva los ultimos 30.      St, Respaldos disponibles, del mas nuevo al mas viejo. (+5 more)

### Community 34 - "Documentar Código"
Cohesion: 0.17
Nodes (12): anular_orden(), anular_venta(), cobrar_orden(), Asienta el cobro de una orden en caja o en cuenta corriente., Cobra una orden pendiente. Devuelve (ok, error)., Anula una orden: devuelve el stock y revierte el cobro. Devuelve (ok, error)., Asienta un movimiento en la caja abierta, si hay una.      Solo el efectivo modi, Devuelve el stock de una venta u orden y revierte su cobro. (+4 more)

### Community 36 - "8_Compras.py"
Cohesion: 0.18
Nodes (11): buscar_actualizacion(), Consulta GitHub una vez por hora. Devuelve (info, error)., test_compare_versions_basic(), check_for_update(), compare_versions(), get_latest_release(), _normalize_version(), Consulta la API de GitHub y devuelve el JSON de la última release publicada. (+3 more)

### Community 38 - "Sistema de Gestión para LUBRICENTRO WINTER"
Cohesion: 0.13
Nodes (14): Actualizaciones Remotas, Build del .exe (Windows), Cambiar la versión actual, Configuración en la app, Descripción, Estado del Proyecto, Estructura Técnica, Impresora Térmica (+6 more)

### Community 39 - "Agente de Testing"
Cohesion: 0.22
Nodes (8): Adaptación a otros lenguajes, Buenas prácticas generales, Checklist antes de hacer commit, Con pdoc (más simple), Con Sphinx (recomendado para Python), Documentar Código, Generar documentación automática, Pasos para documentar un módulo (ejemplo en Python)

### Community 40 - "test_get_ventas_pendientes_cc_tras_pago_parcial"
Cohesion: 0.07
Nodes (28): add_vehiculo(), buscar_producto_por_codigo(), get_compras(), get_connection(), get_detalle_compra(), get_precios_para_lista(), get_vehiculos(), Busca un producto activo por codigo de barras exacto (sin distinguir mayusculas) (+20 more)

### Community 42 - "get_cuenta_corriente_cliente"
Cohesion: 0.50
Nodes (4): [0.2.5] - 2026-07-21, Agregado, Cambiado, Corregido

### Community 43 - "get_detalle_compra"
Cohesion: 0.50
Nodes (4): [0.5.0] - 2026-07-30, Agregado, Corregido, Removido

### Community 44 - "get_reporte_ventas"
Cohesion: 0.08
Nodes (50): add_categoria(), add_proveedor(), aumentar_precios_por_categoria(), crear_compra(), get_categorias(), get_categorias_por_proveedor(), get_productos(), get_proveedores() (+42 more)

### Community 45 - "get_ultimo_numero_comprobante"
Cohesion: 0.28
Nodes (7): _copiados(), _modulos_usados(), El paquete de release debe incluir todos los modulos que usa la app., Modulos de la raiz importados, directa o indirectamente, por la app., streamlit 1.60 con starlette 1.10 o posterior no entrega imágenes (logo)., test_las_versiones_instaladas_sirven_imagenes(), test_paquete_incluye_todos_los_modulos()

### Community 46 - "get_reporte_ingresos_egresos"
Cohesion: 0.33
Nodes (5): get_all_python_files(), Test that all Python files in the project compile without syntax errors., Test that a Python file compiles without syntax errors., Collect all .py files in the project (excluding __pycache__ and virtual envs)., test_python_file_compiles()

### Community 47 - "update_cliente"
Cohesion: 0.25
Nodes (8): _filtro_fechas(), get_movimientos_caja(), get_reporte_ingresos_egresos(), Arma el filtro SQL por día. `expresion` debe dar el día en hora local.     Las c, Reporte de ingresos vs egresos. No cuenta operaciones anuladas.     Ingresos = t, Devuelve tuplas (id, caja_id, tipo, monto, saldo_anterior, saldo_nuevo,     obse, El reporte de egresos no debe contar 'Stock inicial' como egreso real., test_get_reporte_ingresos_egresos_no_cuenta_stock_inicial()

### Community 48 - "check_for_update"
Cohesion: 0.33
Nodes (5): Test that the legacy DB migration (removing codigo_interno) works correctly., Test that running init_db twice on the same DB doesn't cause errors., Test that init_db() correctly migrates a DB with the old schema     (codigo_inte, test_migration_idempotent(), test_migration_legacy_db_removes_codigo_interno()

### Community 49 - "get_reporte_ventas"
Cohesion: 0.67
Nodes (3): [0.2.0] - 2026-07-17, Agregado, Corregido

### Community 50 - "get_ventas"
Cohesion: 0.25
Nodes (7): Best Practices, Common Pitfall, Decision Tree: Choosing Your Approach, Example: Using with_server.py, Reconnaissance-Then-Action Pattern, Reference Files, Web Application Testing

### Community 51 - "find_asset"
Cohesion: 0.05
Nodes (67): instalar_actualizacion(), Descarga y prepara la versión nueva, y cierra la app para que el launcher la ins, avisar_precio(), cambiar_activo(), motivo_codigo_duplicado(), Explica qué producto ya usa ese código, o None si está libre., agregar_producto(), estado_orden() (+59 more)

### Community 52 - "update_producto"
Cohesion: 0.25
Nodes (8): cerrar_sesion(), crear_sesion(), guardar_carrito(), _hash_token(), obtener_sesion(), Guarda el carrito de ventas en la sesión para recuperarlo al recargar., Abre una sesión y devuelve su token. En la base solo se guarda el hash., Devuelve usuario y carrito de una sesión vigente, o None.

### Community 53 - "update_vehiculo"
Cohesion: 0.33
Nodes (6): _migrate_legacy_db_location(), Devuelve el directorio de datos de usuario (absoluto) por SO.      Windows: %APP, Calcula DB_NAME y BACKUP_DIR absolutos. Crea el dir si no existe.     Devuelve (, Mueve lubricantro.db (y backups/) desde el directorio del script/app     (legacy, _resolve_data_paths(), _user_data_dir()

### Community 54 - "test_add_movimiento_uso_interno"
Cohesion: 0.67
Nodes (3): [0.2.7] - 2026-07-21, Agregado, Corregido

### Community 55 - "test_add_movimiento_tipo_invalido"
Cohesion: 0.67
Nodes (3): [0.4.4] - 2026-07-28, Agregado, Corregido

### Community 56 - "test_add_movimiento_tipo_nulo"
Cohesion: 0.50
Nodes (4): [0.5.5] - 2026-07-31, Agregado, Corregido, Removido

### Community 57 - "backup_db"
Cohesion: 0.33
Nodes (6): _extract_zip_safe debe rechazar zips con entradas absolutas o con .., _extract_zip_safe debe rechazar también rutas windows (backslash) que     escape, test_extract_zip_safe_rejects_backslash_traversal(), test_extract_zip_safe_rejects_path_traversal(), _extract_zip_safe(), Extrae un ZIP validando cada entrada contra path traversal.     Lanza UpdateErro

### Community 58 - "test_registrar_pago_cc_con_ventas_imputa_pago"
Cohesion: 0.33
Nodes (6): El CI sube un asset llamado LubricentroWinter.zip (corregido en v0.3.0).     fin, Compatibilidad: releases antiguas usan nombres como LubricentroWinter_v0.3.0.zip, test_find_asset_accepts_versioned_name_for_compatibility(), test_find_asset_matches_ci_name(), find_asset(), Busca dentro de los assets de una release aquel cuyo nombre coincide     exactam

### Community 59 - "imprimir_venta"
Cohesion: 0.40
Nodes (5): [0.6.0] - 2026-12-26, Agregado, Cambiado, Corregido, Removido

### Community 60 - "[0.5.3] - 2026-07-30"
Cohesion: 0.67
Nodes (3): [0.5.3] - 2026-07-30, Corregido, Modificado

### Community 61 - "get_ultimo_numero_comprobante"
Cohesion: 0.11
Nodes (18): aumentar_precios_por_lista(), aumentar_precios_proveedor(), crear_orden(), _num_finito(), Crea una orden completa en una sola transacción: detalle, stock y cobro.      se, Valida que valor sea un numero finito (rechaza NaN, Inf y no numericos)., Aumenta el precio_venta de todos los productos de un proveedor en un porcentaje, Aumenta precio_venta de productos especificos.      Args:         producto_ids: (+10 more)

### Community 62 - "update_producto"
Cohesion: 0.50
Nodes (3): Global Constraints, Refactor UX de Compras (fila inicial + preview producto) Implementation Plan, Task 1: Refactor `pages/8_Compras.py` — estructura fuera del form + preview

### Community 63 - "update_cliente"
Cohesion: 0.40
Nodes (5): add_servicio(), get_servicios(), test_add_servicio_nombre_vacio(), test_add_servicio_precio_invalido(), test_add_servicio_precio_negativo()

### Community 64 - "registrar_movimiento_caja"
Cohesion: 0.67
Nodes (3): [0.5.1] - 2026-07-30, Corregido, Removido

### Community 65 - "reactivar_cliente"
Cohesion: 0.40
Nodes (4): Agente de Testing, Flujo de trabajo típico, Idioma, Responsabilidades

### Community 66 - "test_registrar_pago_cc_cliente_inexistente_devuelve_false"
Cohesion: 0.50
Nodes (4): [0.5.6] - 2026-08-01, Agregado, Corregido, Removido

### Community 67 - "test_registrar_pago_cc_registra_tipo_movimiento_pago"
Cohesion: 0.09
Nodes (35): add_cliente(), add_orden_detalle(), add_orden_servicio(), desactivar_cliente(), get_clientes(), get_cuenta_corriente_cliente(), Marca un cliente como inactivo (soft delete)., Reactivar un cliente inactivo. (+27 more)

### Community 68 - "test_crear_venta_cuenta_corriente_registra_tipo_venta"
Cohesion: 0.08
Nodes (28): crear_venta(), get_ventas_pendientes_cc(), Asienta un movimiento de cuenta corriente. monto > 0 aumenta la deuda., Crea una venta completa con items, actualiza stock y registra movimiento.     it, Obtiene las ventas y órdenes a cuenta corriente que tienen saldo pendiente., Registra un pago de cuenta corriente y lo asienta en la caja abierta.          A, _registrar_mov_cc(), registrar_pago_cc_con_ventas() (+20 more)

### Community 69 - "test_registrar_pago_cc_cliente_inexistente_devuelve_false"
Cohesion: 0.67
Nodes (3): is_server_ready(), main(), Wait for server to be ready by polling the port.

### Community 71 - "test_get_clientes_con_deuda_incluye_antiguedad"
Cohesion: 0.50
Nodes (4): crear_usuario(), Devuelve el motivo por el que una contraseña no sirve, o None si es válida., Crea un usuario. Devuelve (ok, error)., validar_password_nueva()

### Community 72 - "test_get_movimientos_cuenta_corriente_incluye_tipo_y_metodo"
Cohesion: 0.50
Nodes (3): local(), Los tests nunca deben tocar la base ni los respaldos reales del usuario., Base nueva y vacía en una carpeta temporal. Devuelve el módulo database.

### Community 73 - "test_aumentar_precios_proveedor"
Cohesion: 0.67
Nodes (3): [0.2.1] - 2026-07-17, Agregado, Corregido

### Community 78 - "test_get_productos_por_proveedor_happy_path"
Cohesion: 0.20
Nodes (10): get_productos_por_proveedor(), Devuelve productos activos de un proveedor, opcionalmente filtrados.      Args:, get_productos_por_proveedor debe devolver solo los productos del proveedor indic, get_productos_por_proveedor con busqueda debe filtrar por nombre., get_productos_por_proveedor con proveedor inexistente debe devolver lista vacia., get_productos_por_proveedor sin busqueda debe devolver todos los productos del p, test_get_productos_por_proveedor_con_busqueda(), test_get_productos_por_proveedor_happy_path() (+2 more)

### Community 84 - "temp_db"
Cohesion: 0.09
Nodes (25): _agregar_columnas(), asegurar_esquema(), backup_db(), init_db(), _migrar_movimientos_caja(), Versión del esquema de la base actual, o None si la base está vacía., Agrega a una tabla las columnas que todavía no tiene., Agrega metodo_pago y los tipos nuevos. SQLite no permite cambiar un CHECK:     h (+17 more)

### Community 94 - "test_get_precios_para_lista_solo_activos_con_stock"
Cohesion: 0.14
Nodes (20): abrir_caja(), cerrar_caja(), get_caja_abierta(), Abre una nueva caja.          Args:         saldo_inicial (float): Saldo inicial, Cierra una caja abierta.          Args:         caja_id (int): ID de la caja a c, Obtiene la caja actualmente abierta.          Args:         conn: conexión opcio, Registra un movimiento en caja y actualiza el saldo de la caja.          Args:, registrar_movimiento_caja() (+12 more)

### Community 101 - "test_add_producto_con_stock_inicial"
Cohesion: 0.08
Nodes (21): get_clientes_con_deuda(), get_movimientos_cuenta_corriente(), get_orden_detalle(), get_ordenes(), get_productos_inactivos(), get_reporte_ventas_detallado(), get_ultimo_numero_comprobante(), get_usuarios() (+13 more)

### Community 120 - "[0.5.1] - 2026-07-30"
Cohesion: 0.67
Nodes (3): [0.6.2] - 2026-12-26, Agregado, Corregido

### Community 123 - "test_fechas.py"
Cohesion: 0.11
Nodes (45): formatear_fecha_hora(), Normaliza una fecha (datetime o string de la DB) a hora local y la formatea., importe(), Muestra un saldo o un movimiento con el signo delante del $., _set_tz(), test_datetime_local_se_formatea(), test_none_vacio_devuelve_vacio(), test_string_invalido_devuelve_crudo() (+37 more)

### Community 128 - "Global Constraints"
Cohesion: 0.14
Nodes (13): Fix post-review whole-branch (revisor final, todos Minor/baratos):, Global Constraints, Release v0.5.6 - Barras, Fechas, Impresión, Carteles y Códigos Autogenerados - Implementation Plan, Task 10: CHANGELOG v0.5.6 y APP_VERSION, Task 1: Módulo `fechas.py` con `formatear_fecha_hora` y tests, Task 2: Tickets usan `formatear_fecha_hora` (prueba y venta con mismo formato), Task 3: Helpers de búsqueda de producto por código/nombre en `database.py`, Task 4: Ventas — campo único de escaneo que agrega al carrito (+5 more)

### Community 129 - "Global Constraints"
Cohesion: 0.22
Nodes (8): Fix Logo PNG (centro_automotor.png) Implementation Plan, Global Constraints, Task 1: Helper `get_logo_path()` en `style.py`, Task 2: Módulo `lista_precios_pdf.py` con fallback de logo, Task 3: Integrar en `pages/10_ListaPrecios.py`, Task 4: `app.py` — logo robusto en login y pantalla principal, Task 5: Incluir el PNG en el ZIP de release, Task 6: CHANGELOG y verificación final

## Knowledge Gaps
- **275 isolated node(s):** `$schema`, `.opencode/plugins/graphify.js`, `run_tests.sh script`, `Setup`, `1. Initialize` (+270 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **9 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `get_connection()` connect `test_get_ventas_pendientes_cc_tras_pago_parcial` to `get_connection`, `get_movimientos`, `get_venta_completa`, `get_reporte_ventas`, `get_reporte_ventas_detallado`, `update_servicio`, `get_compras`, `Documentar Código`, `7_Ventas.py`, `get_logo_path`, `get_reporte_ventas`, `update_cliente`, `update_producto`, `get_ultimo_numero_comprobante`, `update_cliente`, `test_registrar_pago_cc_registra_tipo_movimiento_pago`, `test_crear_venta_cuenta_corriente_registra_tipo_venta`, `test_get_clientes_con_deuda_incluye_antiguedad`, `test_aumentar_precios_por_lista_happy_path`, `test_aumentar_precios_por_lista_porcentaje_negativo`, `test_aumentar_precios_por_lista_ids_inexistentes`, `test_get_productos_por_proveedor_happy_path`, `test_get_productos_por_proveedor_happy_path`, `temp_db`, `test_get_precios_para_lista_solo_activos_con_stock`, `test_add_producto_con_stock_inicial`?**
  _High betweenness centrality (0.044) - this node is a cross-community bridge._
- **Why does `crear_venta()` connect `test_crear_venta_cuenta_corriente_registra_tipo_venta` to `Documentar Código`, `test_registrar_pago_cc_registra_tipo_movimiento_pago`, `get_movimientos`, `test_add_producto_con_stock_inicial`, `test_get_ventas_pendientes_cc_tras_pago_parcial`, `get_reporte_ventas`, `get_ultimo_numero_comprobante`, `update_servicio`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **What connects `$schema`, `.opencode/plugins/graphify.js`, `run_tests.sh script` to the rest of the system?**
  _275 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `updater.py` be split into smaller, more focused modules?**
  _Cohesion score 0.12857142857142856 - nodes in this community are weakly interconnected._
- **Should `get_movimientos` be split into smaller, more focused modules?**
  _Cohesion score 0.04983164983164983 - nodes in this community are weakly interconnected._
- **Should `tickets.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05263157894736842 - nodes in this community are weakly interconnected._
- **Should `crear_venta` be split into smaller, more focused modules?**
  _Cohesion score 0.1111111111111111 - nodes in this community are weakly interconnected._