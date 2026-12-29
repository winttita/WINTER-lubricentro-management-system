# Lubricentro Winter

Sistema de stock y punto de venta para el Centro Automotor Winter, un lubricentro familiar. Funciona en una PC con Windows, sin internet, y guarda todo en esa misma PC.

Permite:

- Vender con lector de código de barras, cobrar e imprimir el ticket.
- Cargar compras a proveedores y seguir el stock de cada producto.
- Registrar órdenes de servicio por cliente y vehículo.
- Llevar la caja del día y la cuenta corriente de los clientes.
- Ver reportes y generar la lista de precios en PDF.

Los tickets no son comprobantes fiscales: el sistema no emite facturas de ARCA.

## Instalación

1. Descargar `LubricentroWinter.zip` de la [última versión](https://github.com/winttita/WINTER-lubricentro-management-system/releases/latest).
2. Descomprimirlo en una carpeta fuera de OneDrive, por ejemplo `C:\LubricentroWinter`.
3. Abrir `LubricentroWinter.exe`. El sistema se abre en el navegador.

El ZIP ya incluye Python y todo lo que el sistema necesita. En el primer ingreso hay que cambiar la contraseña inicial.

### Impresora de tickets

Sirve cualquier impresora térmica compatible con ESC/POS, como la OCPP-80T o la EPSON TM-T20.

1. Conectar la impresora e instalar en Windows el driver del fabricante, que no viene en el ZIP.
2. En el sistema, abrir **Configuración** y elegirla en "Impresora térmica".
3. Apretar "Imprimir prueba".

## Datos y respaldos

La base de datos está fuera de la carpeta del programa, en `%APPDATA%\LubricentroWinter\lubricentro.db`, así que actualizar no la toca.

El sistema crea un respaldo por día y conserva los últimos 30. En **Configuración** se pueden restaurar y también elegir una carpeta externa para guardar otra copia.

## Actualizaciones

Cuando hay una versión nueva, la pantalla de inicio muestra un aviso. Al apretar "Actualizar ahora", el sistema crea un respaldo, descarga la versión, se cierra y se vuelve a abrir. Si la versión nueva no arranca, vuelve la anterior y la pantalla de inicio muestra el motivo.

Las versiones anteriores a la 0.6.0 no se actualizan bien con el botón. En ese caso hay que descargar el ZIP e instalarlo a mano una vez.

El detalle de cada actualización queda en `_logs/launcher.log` y `_logs/streamlit.log`, dentro de la carpeta del programa.

## Aviso de errores

La aplicación instalada envía a distancia los errores no controlados y la versión en uso. No envía nombres de clientes ni importes. Sin internet, guarda los avisos y los envía más tarde. El código está en `errores.py`.

## Desarrollo

Hace falta Python 3.12. El sistema está hecho con Streamlit y SQLite.

```bash
git clone https://github.com/winttita/WINTER-lubricentro-management-system.git
cd WINTER-lubricentro-management-system
pip install -r requirements-dev.txt
```

En una PC donde el sistema está instalado, el código fuente abre la misma base que usa el negocio. Para trabajar con una base aparte, hay que cambiar la carpeta de datos antes de abrirlo.

En Windows (PowerShell):

```powershell
$env:APPDATA = "$env:TEMP\lubricentro-pruebas"
python -m streamlit run app.py
```

En Linux:

```bash
XDG_DATA_HOME=/tmp/lubricentro-pruebas python -m streamlit run app.py
```

Las pruebas usan sus propias bases temporales:

```bash
python -m pytest
```

### Archivos

| Ruta | Contenido |
|---|---|
| `app.py` | Pantalla de inicio |
| `pages/` | Las demás pantallas, una por archivo |
| `database.py` | Base de datos y reglas del negocio |
| `sesion.py` | Inicio de sesión y permisos |
| `tickets.py` | Armado e impresión de tickets |
| `lista_precios_pdf.py` | Lista de precios en PDF |
| `fechas.py` | Formato de fechas y horas |
| `style.py` | Estilos, logo y mensajes |
| `errores.py` | Registro y aviso de errores |
| `updater.py` | Búsqueda y descarga de actualizaciones, y número de versión |
| `build/` | Armado del paquete de Windows, launcher e instalación de actualizaciones |
| `tests/` | Pruebas automáticas |
| `docs/` | Casos límite, planes de trabajo y notas de versiones anteriores |

Las reglas para commits, versiones y textos están en [CONVENTIONS.md](CONVENTIONS.md). El historial de cambios está en [CHANGELOG.md](CHANGELOG.md).

### Publicar una versión

1. Cambiar `APP_VERSION` en `updater.py` y agregar la sección de la versión en `CHANGELOG.md`.
2. Unir los cambios en `main`.
3. Crear el tag `vX.Y.Z` sobre `main`, desde GitHub o con `git tag vX.Y.Z && git push origin vX.Y.Z`.

GitHub Actions corre las pruebas, arma el ZIP, abre cada pantalla con ese paquete y publica la release. Si algo falla, o si el tag no coincide con `APP_VERSION`, el ZIP no se publica.

Para armar el ZIP en una PC con Windows, sin publicarlo, se usa `build\build_windows.bat`. El resultado queda en `dist\LubricentroWinter.zip`.
