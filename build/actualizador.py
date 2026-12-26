"""
Instala una actualización que updater.py dejó preparada en .updates/nuevo.

Lo usa el launcher con la app cerrada. Cada archivo o carpeta del paquete se
mueve de lugar, sin copiar: la versión instalada pasa a .updates/anterior y la
nueva ocupa su sitio. El resto de la instalación (registros, comprobantes,
drivers) no se toca, y los datos del local viven en otra carpeta.

.updates/estado.json guarda la fase, para poder seguir después de un corte de luz:
  pendiente   lista para instalar
  aplicando   moviendo archivos; si se cortó, se vuelve atrás y se reintenta
  probando    la versión nueva está en su lugar pero todavía no arrancó
Sin ese archivo no hay ninguna actualización en curso.

Solo usa la biblioteca estándar: va compilado dentro del launcher.
"""
from __future__ import annotations

import json
import os
import shutil
import time

MAX_INTENTOS = 3
# El antivirus y OneDrive pueden retener un archivo unos segundos.
ESPERA_ARCHIVO_OCUPADO = 30.0


class Actualizador:
    def __init__(self, root, launcher="LubricentroWinter.exe", log=print,
                 espera=ESPERA_ARCHIVO_OCUPADO):
        self.root = root
        self.launcher = launcher
        self.log = log
        self.espera = espera
        self.dir = os.path.join(root, ".updates")
        self.nuevo = os.path.join(self.dir, "nuevo")
        self.anterior = os.path.join(self.dir, "anterior")
        self._estado = os.path.join(self.dir, "estado.json")
        self._error = os.path.join(self.dir, "ultimo_error.txt")

    # --- Estado -------------------------------------------------------------

    def estado(self):
        try:
            with open(self._estado, encoding="utf-8") as f:
                estado = json.load(f)
            return estado if isinstance(estado, dict) else {}
        except (OSError, ValueError):
            return {}

    def fase(self):
        return self.estado().get("fase")

    def _guardar(self, estado):
        with open(self._estado + ".tmp", "w", encoding="utf-8") as f:
            json.dump(estado, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(self._estado + ".tmp", self._estado)

    def _borrar_estado(self):
        if os.path.exists(self._estado):
            os.remove(self._estado)

    def _abandonar(self, motivo):
        """Descarta la actualización y deja escrito el motivo para que lo muestre la app."""
        self.log(f"Actualización descartada: {motivo}")
        self._borrar_estado()
        with open(self._error, "w", encoding="utf-8") as f:
            f.write(motivo)

    # --- Archivos -----------------------------------------------------------

    def _mover(self, origen, destino):
        limite = time.monotonic() + self.espera
        while True:
            try:
                os.rename(origen, destino)
                return
            except OSError:
                if time.monotonic() >= limite:
                    raise
                time.sleep(0.5)

    def _volver_atras(self, entradas):
        """Devuelve cada entrada a su lugar. Se puede repetir si se interrumpe."""
        for nombre in reversed(entradas):
            instalado = os.path.join(self.root, nombre)
            nuevo = os.path.join(self.nuevo, nombre)
            anterior = os.path.join(self.anterior, nombre)
            if os.path.exists(instalado) and not os.path.exists(nuevo):
                self._mover(instalado, nuevo)
            if os.path.exists(anterior):
                self._mover(anterior, instalado)

    # --- Operaciones --------------------------------------------------------

    def aplicar(self):
        """Instala la actualización pendiente. Devuelve True si quedó instalada y
        hay que abrir el launcher nuevo; False si hay que seguir con el actual."""
        estado = self.estado()

        if estado.get("fase") == "aplicando":
            entradas = estado["entradas"]
            if any(os.path.exists(os.path.join(self.nuevo, e)) for e in entradas):
                self.log("La instalación anterior se interrumpió. Se vuelve atrás y se reintenta.")
                self._volver_atras(entradas)
                estado["fase"] = "pendiente"
            else:
                estado["fase"] = "probando"
            self._guardar(estado)

        if estado.get("fase") != "pendiente":
            return False
        if estado.get("intentos", 0) >= MAX_INTENTOS:
            self._abandonar("No se pudo reemplazar la versión instalada después de varios intentos.")
            return False
        if not os.path.isfile(os.path.join(self.nuevo, self.launcher)):
            self._abandonar("Faltan archivos de la actualización.")
            return False

        # El launcher va último: si algo falla antes, el instalado sigue en su lugar.
        entradas = sorted(os.listdir(self.nuevo), key=lambda e: (e == self.launcher, e))
        self.log(f"Instalando la versión {estado.get('version')}...")
        estado.update(fase="aplicando", entradas=entradas, intentos=estado.get("intentos", 0) + 1)
        shutil.rmtree(self.anterior, ignore_errors=True)
        if os.path.isdir(self.anterior) and os.listdir(self.anterior):
            os.rename(self.anterior, f"{self.anterior}-{int(time.time())}")
        os.makedirs(self.anterior, exist_ok=True)
        self._guardar(estado)
        try:
            for nombre in entradas:
                instalado = os.path.join(self.root, nombre)
                if os.path.exists(instalado):
                    self._mover(instalado, os.path.join(self.anterior, nombre))
                self._mover(os.path.join(self.nuevo, nombre), instalado)
        except OSError as e:
            self.log(f"No se pudo instalar: {e}")
            self._volver_atras(entradas)
            estado["fase"] = "pendiente"
            self._guardar(estado)
            self._abandonar("Otro programa estaba usando los archivos del sistema. "
                            "Reiniciá la PC y probá de nuevo.")
            return False
        estado["fase"] = "probando"
        self._guardar(estado)
        return True

    def confirmar(self):
        """La versión nueva arrancó: se descarta la anterior."""
        if self.fase() == "probando":
            self.log(f"Versión {self.estado().get('version')} instalada correctamente.")
            if os.path.isdir(self.nuevo) and not os.listdir(self.nuevo):
                os.rmdir(self.nuevo)
            self._borrar_estado()
            # Desde acá la app ya puede estar preparando otra actualización en
            # .updates/nuevo: solo se borra lo anterior.
            self._borrar_anteriores()

    def rechazar(self):
        """La versión nueva no arrancó: vuelve la anterior."""
        self.log("La versión nueva no arrancó. Se restaura la anterior.")
        estado = self.estado()
        estado["fase"] = "aplicando"
        self._guardar(estado)
        self._volver_atras(estado.get("entradas", []))
        self._abandonar("La versión nueva no arrancó y se restauró la anterior.")

    def _borrar_anteriores(self):
        if os.path.isdir(self.dir):
            for nombre in os.listdir(self.dir):
                if nombre.startswith("anterior"):
                    shutil.rmtree(os.path.join(self.dir, nombre), ignore_errors=True)

    def limpiar(self):
        """Borra restos de actualizaciones terminadas y del mecanismo viejo.
        Solo se puede usar antes de abrir la app."""
        if self.fase():
            return
        for ruta in (os.path.join(self.dir, "pending_update"), os.path.join(self.dir, "update_retry"),
                     os.path.join(self.dir, "update.zip"), os.path.join(self.root, "update.bat"),
                     os.path.join(self.root, f"{self.launcher}.bak")):
            try:
                if os.path.exists(ruta):
                    os.remove(ruta)
            except OSError as e:
                self.log(f"No se pudo borrar {ruta}: {e}")
        # El mecanismo viejo dejaba el Python anterior en runtime.old si se interrumpía.
        runtime, runtime_old = os.path.join(self.root, "runtime"), os.path.join(self.root, "runtime.old")
        if os.path.isdir(runtime_old) and not os.path.isfile(os.path.join(runtime, "pythonw.exe")):
            shutil.rmtree(runtime, ignore_errors=True)
            self._mover(runtime_old, runtime)
        for carpeta in (runtime_old, self.nuevo):
            shutil.rmtree(carpeta, ignore_errors=True)
        self._borrar_anteriores()
