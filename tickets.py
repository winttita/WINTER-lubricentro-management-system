import os
import platform
import subprocess
from datetime import datetime

import database
import fechas

ESC = b'\x1b'
GS = b'\x1d'


def impresora_configurada():
    """Impresora elegida en Gestión, o None para usar la predeterminada del sistema."""
    return database.get_config("impresora")


def formatear_monto(monto):
    """Formatea un monto con 2 decimales."""
    return f"{float(monto):.2f}"

ANCHO = 40  # columnas que entran en papel de 80 mm con la fuente normal


def generar_comprobante_texto(venta, items, cliente=None):
    """
    Genera el texto de un comprobante para impresora térmica de 80 mm.

    Las facturas emitidas con versiones anteriores se reimprimen con el mismo
    formato. Ninguna tiene CAE: el comprobante aclara que no es una factura.
    """
    tipo = venta['tipo_comprobante'].replace('_', ' ').upper()
    lineas = [
        "=" * ANCHO,
        "Centro Automotor WINTER".center(ANCHO),
        "DOCUMENTO NO VALIDO COMO FACTURA".center(ANCHO),
        "=" * ANCHO,
        f"{tipo} {venta['punto_venta']}-{venta['numero_comprobante']:08d}",
        f"Fecha: {fechas.formatear_fecha_hora(venta['creado_en'])}",
    ]
    if venta.get('estado') == 'anulada':
        lineas.append("*** ANULADO ***".center(ANCHO))
    lineas.append("-" * ANCHO)

    if cliente and cliente.get('nombre'):
        lineas.append(f"Cliente: {cliente['nombre']}"[:ANCHO])
        if cliente.get('telefono'):
            lineas.append(f"Tel: {cliente['telefono']}"[:ANCHO])
    else:
        lineas.append("Cliente: Consumidor Final")
    lineas.append("-" * ANCHO)

    for item in items:
        lineas.append(item['producto_nombre'][:ANCHO])
        detalle = f"  {item['cantidad']:g} x {formatear_monto(item['precio_unitario'])}"
        lineas.append(f"{detalle:<27} {formatear_monto(item['subtotal']):>12}")
    lineas.append("-" * ANCHO)

    def importe(etiqueta, monto):
        lineas.append(f"{etiqueta:<27} {formatear_monto(monto):>12}")

    if venta.get('descuento'):
        importe("Subtotal:", venta['total'] + venta['descuento'])
        importe("Descuento:", -venta['descuento'])
    if venta['iva']:
        importe("IVA 21% incluido:", venta['iva'])
    importe("TOTAL:", venta['total'])
    lineas.append("=" * ANCHO)

    lineas.append(f"Pago: {metodo_pago_nombre(venta['metodo_pago'])}")
    if venta.get('recibido'):
        importe("Recibido:", venta['recibido'])
        importe("Vuelto:", max(0.0, venta['recibido'] - venta['total']))
    lineas += ["=" * ANCHO, "Gracias por su compra!".center(ANCHO), "=" * ANCHO, "", ""]
    return "\n".join(lineas)


def metodo_pago_nombre(metodo):
    return {
        'efectivo': 'Efectivo',
        'tarjeta': 'Tarjeta',
        'transferencia': 'Transferencia',
        'cuenta_corriente': 'Cuenta corriente',
        'pendiente': 'Pendiente de cobro',
    }.get(metodo, metodo)


# Directorio de comprobantes: siempre junto al script (no depende del CWD,
# que en la app congelada no es el directorio de la app).
COMPROBANTES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "comprobantes")


def guardar_comprobante_archivo(texto, venta, tipo):
    """Guarda el comprobante en archivo para imprimir después."""
    comprobantes_dir = COMPROBANTES_DIR
    try:
        os.makedirs(comprobantes_dir, exist_ok=True)
    except OSError:
        # Fallback: si el dir del script no es escribible, usar CWD.
        comprobantes_dir = "comprobantes"
        os.makedirs(comprobantes_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = os.path.join(comprobantes_dir, f"{tipo}_{venta['punto_venta']}_{venta['numero_comprobante']:08d}_{timestamp}.txt")
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(texto)
    return filename


def obtener_impresoras_disponibles():
    """Devuelve lista de nombres de impresoras instaladas en Windows."""
    try:
        import win32print
        return [p[2] for p in win32print.EnumPrinters(2)]
    except ImportError:
        return []


def imprimir_comprobante(texto):
    """
    Imprime en impresora térmica usando comandos ESC/POS.
    En Windows usa win32print, en Linux usa lp.
    """
    try:
        sistema = platform.system()

        # Build ESC/POS payload
        payload = ESC + b'@'  # Initialize printer
        payload += texto.encode('cp1252' if sistema == 'Windows' else 'utf-8', errors='ignore')
        payload += b'\n' * 8
        payload += GS + b'V\x00'  # Full cut

        if sistema == "Windows":
            try:
                import win32print
                printer_name = impresora_configurada() or win32print.GetDefaultPrinter()
                if not printer_name:
                    return False
                hPrinter = win32print.OpenPrinter(printer_name)
                try:
                    win32print.StartDocPrinter(hPrinter, 1, ("Comprobante", None, "RAW"))
                    win32print.StartPagePrinter(hPrinter)
                    win32print.WritePrinter(hPrinter, payload)
                    win32print.EndPagePrinter(hPrinter)
                    win32print.EndDocPrinter(hPrinter)
                finally:
                    win32print.ClosePrinter(hPrinter)
                return True
            except ImportError:
                pass

        elif sistema == "Linux":
            try:
                proc = subprocess.Popen(['lp', '-d', impresora_configurada() or 'default'], stdin=subprocess.PIPE)
                proc.communicate(input=payload)
                return proc.returncode == 0
            except Exception:
                pass

        return False
    except Exception as e:
        print(f"Error al imprimir: {e}")
        return False


def imprimir_prueba():
    """Imprime un ticket de prueba."""
    from datetime import datetime
    lineas = []
    lineas.append("=" * 40)
    lineas.append("  Centro Automotor WINTER".center(40))
    lineas.append("=" * 40)
    lineas.append("  PRUEBA DE IMPRESION".center(40))
    lineas.append("-" * 40)
    lineas.append(f"  Fecha: {fechas.formatear_fecha_hora(datetime.now())}")
    lineas.append(f"  Impresora: {impresora_configurada() or 'Predeterminada'}")
    lineas.append("-" * 40)
    lineas.append("  Si ves este texto, la impresora")
    lineas.append("  funciona correctamente.")
    lineas.append("=" * 40)
    lineas.append("")
    return imprimir_comprobante("\n".join(lineas))


def abrir_cajon():
    """Abre el cajón de dinero usando ESC/POS."""
    sistema = platform.system()
    payload = ESC + b'@'  # Initialize
    payload += ESC + b'p\x00\x30\xff'  # Cash drawer pin 2
    payload += ESC + b'p\x01\x30\xff'  # Cash drawer pin 5

    if sistema == "Windows":
        try:
            import win32print
            printer_name = impresora_configurada() or win32print.GetDefaultPrinter()
            if not printer_name:
                return False
            hPrinter = win32print.OpenPrinter(printer_name)
            try:
                win32print.StartDocPrinter(hPrinter, 1, ("Cajon", None, "RAW"))
                win32print.StartPagePrinter(hPrinter)
                win32print.WritePrinter(hPrinter, payload)
                win32print.EndPagePrinter(hPrinter)
                win32print.EndDocPrinter(hPrinter)
            finally:
                win32print.ClosePrinter(hPrinter)
            return True
        except ImportError:
            return False
    elif sistema == "Linux":
        try:
            proc = subprocess.Popen(['lp', '-d', impresora_configurada() or 'default'], stdin=subprocess.PIPE)
            proc.communicate(input=payload)
            return proc.returncode == 0
        except Exception as e:
            print(f"Error al imprimir en Linux: {e}")
            return False
    return False