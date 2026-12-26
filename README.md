# Sistema de Gestión para LUBRICENTRO WINTER (Centro Automotor WINTER)

## Descripción
Proyecto de sistema de gestión de stock y punto de venta (POS) para el lubricentro familiar, desarrollado bajo requerimientos específicos para optimizar el control de inventario y servicios.

## Estado del Proyecto
Finalizada la Fase 1 (Infraestructura), Fase 2 (Gestión de Inventario: Productos, Categorías, Proveedores), Fase 3 (Movimientos de Stock), Fase 4 (Gestión de Clientes, Vehículos y Servicios) y Fase 5 (Reportes). La versión actual es **v0.6.1**.

## Estructura Técnica
- **Framework:** Streamlit
- **Base de Datos:** SQLite
- **Módulos:**
  - `database.py`: Lógica de datos y persistencia.
  - `app.py`: Dashboard principal con métricas y navegación.
  - `pages/0_Gestion.py`: Clientes, vehículos, proveedores y servicios.
  - `pages/1_Stock.py`: Control de stock y ajustes.
  - `pages/2_Cuenta_Corriente.py`: Cuenta corriente de clientes.
  - `pages/3_Productos.py`: Gestión de productos (incluye generación de códigos F).
  - `pages/4_Ordenes.py`: Órdenes de servicio.
  - `pages/7_Ventas.py`: Punto de venta con carrito, escáner de código de barras e impresión de tickets.
  - `pages/8_Caja.py`: Apertura y cierre de caja, movimientos de caja.
  - `pages/8_Compras.py`: Gestión de compras a proveedores con carrito y escaneo.
  - `pages/9_Reportes.py`: Reportes de ventas, inventario y balance ingresos vs egresos.
  - `pages/10_ListaPrecios.py`: Generación de lista de precios en PDF.
  - `pages/11_Configuracion.py`: Impresora, usuarios y respaldos.
  - `sesion.py`: Inicio de sesión compartido por todas las pantallas.
  - `tickets.py`: Generación e impresión de tickets en impresoras térmicas ESC/POS.
  - `fechas.py`: Normalización y formato de fechas y horas.
  - `style.py`: Estilos, logo y mensajes persistentes (flash/toast).
  - `lista_precios_pdf.py`: Generación de PDF de lista de precios.
  - `updater.py`: Checkeo y descarga de actualizaciones desde GitHub Releases.
  - `build/launcher.py`: Launcher de Windows que arranca la app.
  - `build/actualizador.py`: Reemplazo de la versión instalada, con vuelta atrás si algo falla.
  - `tests/`: Suite de tests (unitarios, compilación, migración legacy, basados en propiedades).

## Próximos Pasos
- Mejoras futuras y feedback de usuarios.

## Actualizaciones Remotas

### Publicar una versión (desde cualquier PC)
1. Cambiar `APP_VERSION` en `updater.py` y agregar la sección en `CHANGELOG.md`.
2. Unir los cambios en `main` y crear el tag: `git tag vX.Y.Z && git push origin vX.Y.Z`.
3. GitHub Actions corre las pruebas, arma el paquete, abre cada pantalla y publica la release. Si algo falla, no se publica.

### Instalarla en el local
En la pantalla de inicio aparece el aviso (se consulta una vez por hora, o con "Buscar actualizaciones"). Al apretar "Actualizar ahora":
1. `updater.py` crea un respaldo, descarga el ZIP, comprueba su SHA-256 y lo descomprime en `.updates/nuevo`. La versión en uso no se toca.
2. La app se cierra y el launcher mueve la versión instalada a `.updates/anterior` y pone la nueva en su lugar.
3. Se abre la versión nueva. Si no arranca, vuelve la anterior y la pantalla de inicio muestra el motivo.
4. Si se corta la luz en el medio, se completa al volver a abrir.

El detalle queda en `_logs/launcher.log` y `_logs/streamlit.log`. Hasta la v0.5.6 el mecanismo era otro y podía fallar: el paso a la v0.6.0 se hace una sola vez a mano, descargando el ZIP.

- **Base de datos:** Reside siempre en el directorio de datos de usuario (`%APPDATA%\LubricentroWinter\` en Windows o `~/.local/share/LubricentroWinter/` en Linux), garantizando que las actualizaciones no sobrescriban ni pierdan los datos.

- **Versionado de esquema:** Tabla `_schema_version` para futuras migraciones de base de datos.

- Repo de releases: https://github.com/winttita/WINTER-lubricentro-management-system/releases
- Convención de versiones: semver `MAJOR.MINOR.PATCH` (tag `v0.1.0`, etc.).

## Build del .exe (Windows)
Para generar el .zip distribuible:

```bat
build\build_windows.bat
```

El script:
1. Compila `build/launcher.py` con PyInstaller -> `LubricentroWinter.exe`.
2. Descarga Python embebido 3.12 (amd64), instala pip y dependencias.
3. Copia `app.py`, `database.py`, `pages/`, `updater.py`, `fonts/` y el logo al paquete.
4. Genera `dist/LubricentroWinter_vX.Y.Z.zip`.

Subir ese .zip a una nueva GitHub Release (tag `vX.Y.Z`) para que la app lo detecte como actualización.

### Cambiar la versión actual
Editá `APP_VERSION` en `updater.py` antes de compilar/release. Tiene que coincidir con el tag: si no, la release se cancela.

## Impresora Térmica

Lubricentro Winter soporta impresión de tickets/facturas en impresoras térmicas
compatibles con ESC/POS (OCPP-80T, EPSON TM-T20, etc.).

### Instalación del driver (solo primera vez)

1. Conectá la impresora por USB a la PC
2. Abrí la carpeta `drivers/OCPP-80T/` de la instalación
3. Ejecutá `POS Printer Driver V8.11.230513.exe` como Administrador
4. Seguí los pasos del instalador

### Configuración en la app

1. Iniciá sesión en Lubricentro Winter
2. Andá a **Gestión** → sección **Impresora Térmica**
3. Seleccioná tu impresora del listado
4. Usá "Imprimir prueba" para verificar

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

La suite cubre la lógica de base de datos, compilación de todos los módulos,
migración de bases legacy y propiedades invariantes (stock, cuentas, códigos).
