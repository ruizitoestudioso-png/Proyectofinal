"""Pantalla Grove LCD RGB Backlight (16x2) conectada a un puerto I2C del GrovePi.

El módulo tiene dos chips en el bus I2C:
  - texto (controlador compatible HD44780) en la dirección 0x3E
  - luz de fondo RGB: v4.0 y anteriores usan un PCA9633 en 0x62;
                      v5.0 usa otro chip en 0x30 con registros distintos.
La versión se detecta sola (LCD_VERSION=auto) o se fuerza con LCD_VERSION=4 / 5.

Uso desde consola (prueba rápida):
    python3 -m sensor.pantalla "Hola" "Mundo"
"""
import logging
import sys
import time

import config

log = logging.getLogger("pantalla")

DIR_TEXTO = 0x3E
DIR_RGB_V4 = 0x62
DIR_RGB_V5 = 0x30

COLUMNAS = 16
FILAS = 2
REINTENTOS_I2C = 5

# Colores de la luz de fondo
VERDE = (0, 160, 0)
ROJO = (255, 0, 0)
AMARILLO = (255, 140, 0)
BLANCO = (255, 255, 255)

# Caracteres especiales de la ROM del controlador
CARACTERES = {"°": 0xDF}


def _abrir_bus(numero: int):
    try:
        from smbus2 import SMBus
    except ImportError:  # el script del GrovePi instala python3-smbus
        from smbus import SMBus
    return SMBus(numero)


class PantallaLCD:
    """Grove LCD RGB Backlight v4.0 o v5.0."""

    def __init__(self, bus=None, version: str = config.LCD_VERSION, numero_bus: int = 1):
        self._bus = bus if bus is not None else _abrir_bus(numero_bus)
        self.version = self._detectar_version() if str(version) == "auto" else int(version)
        if self.version not in (4, 5):
            raise ValueError("LCD_VERSION={} no es válida; usa auto, 4 o 5".format(version))
        self._iniciar_texto()
        self._iniciar_rgb()
        log.info("Pantalla LCD RGB v%d lista", self.version)

    # ---------------------------------------------------------------- detección
    def _detectar_version(self) -> int:
        """Si responde algo en 0x30 es una v5; si no, se asume v4 (0x62)."""
        try:
            self._bus.read_byte(DIR_RGB_V5)
            return 5
        except OSError:
            return 4

    # ------------------------------------------------------------------- texto
    def _escribir(self, direccion: int, registro: int, valor: int) -> None:
        """Escribe un byte por I2C. Si el chip está ocupado no responde
        (error 121, Remote I/O), así que se reintenta con una pausa."""
        for intento in range(REINTENTOS_I2C):
            try:
                self._bus.write_byte_data(direccion, registro, valor)
                return
            except OSError:
                if intento == REINTENTOS_I2C - 1:
                    raise
                time.sleep(0.02 * (intento + 1))

    def _comando(self, cmd: int) -> None:
        self._escribir(DIR_TEXTO, 0x80, cmd)
        time.sleep(0.001)

    def _iniciar_texto(self) -> None:
        time.sleep(0.05)
        self._comando(0x28)  # 2 líneas, caracteres 5x8
        time.sleep(0.005)
        self._comando(0x0C)  # pantalla encendida, sin cursor
        self._comando(0x06)  # escribir de izquierda a derecha
        self.limpiar()

    def limpiar(self) -> None:
        self._comando(0x01)
        time.sleep(0.05)  # mientras borra, el chip no responde por I2C

    @staticmethod
    def _a_bytes(texto: str) -> list:
        datos = []
        for c in texto[:COLUMNAS].ljust(COLUMNAS):
            if c in CARACTERES:
                datos.append(CARACTERES[c])
            elif 32 <= ord(c) < 127:
                datos.append(ord(c))
            else:
                datos.append(ord("?"))
        return datos

    def mostrar(self, linea1: str = "", linea2: str = "") -> None:
        """Escribe dos líneas de hasta 16 caracteres (rellena con espacios)."""
        for fila, texto in enumerate((linea1, linea2)):
            self._comando(0x80 | (0x40 * fila))  # cursor al inicio de la fila
            for byte in self._a_bytes(texto):
                self._escribir(DIR_TEXTO, 0x40, byte)

    # ---------------------------------------------------------- luz de fondo
    def _reg(self, direccion: int, registro: int, valor: int) -> None:
        self._escribir(direccion, registro, valor)

    def _iniciar_rgb(self) -> None:
        if self.version == 5:
            self._reg(DIR_RGB_V5, 0x00, 0x07)  # reiniciar el chip
            time.sleep(0.0002)
            self._reg(DIR_RGB_V5, 0x04, 0x15)  # los 3 LED siempre encendidos
        else:
            self._reg(DIR_RGB_V4, 0x00, 0x00)  # MODE1: modo normal
            self._reg(DIR_RGB_V4, 0x01, 0x00)  # MODE2
            self._reg(DIR_RGB_V4, 0x08, 0xAA)  # LEDOUT: cada LED controlado por su PWM
        self.color(*BLANCO)

    def color(self, r: int, g: int, b: int) -> None:
        if self.version == 5:
            self._reg(DIR_RGB_V5, 0x06, r)
            self._reg(DIR_RGB_V5, 0x07, g)
            self._reg(DIR_RGB_V5, 0x08, b)
        else:
            self._reg(DIR_RGB_V4, 0x04, r)
            self._reg(DIR_RGB_V4, 0x03, g)
            self._reg(DIR_RGB_V4, 0x02, b)

    def cerrar(self) -> None:
        try:
            self.color(0, 0, 0)
            self.limpiar()
        finally:
            if hasattr(self._bus, "close"):
                self._bus.close()


class PantallaConsola:
    """Imita la LCD en la consola, para probar sin hardware (LCD=consola)."""

    def mostrar(self, linea1: str = "", linea2: str = "") -> None:
        borde = "+" + "-" * COLUMNAS + "+"
        print("{0}\n|{1:<16}|\n|{2:<16}|\n{0}".format(borde, linea1[:COLUMNAS], linea2[:COLUMNAS]), flush=True)

    def color(self, r: int, g: int, b: int) -> None:
        nombre = {VERDE: "verde", ROJO: "rojo", AMARILLO: "amarillo", BLANCO: "blanco"}.get((r, g, b), "{},{},{}".format(r, g, b))
        print("[luz de fondo: {}]".format(nombre), flush=True)

    def cerrar(self) -> None:
        pass


# ----------------------------------------------------------- qué se muestra
ABREVIATURAS = {"TEMP_ALTA": "T alta", "TEMP_BAJA": "T baja", "HUM_ALTA": "H alta", "HUM_BAJA": "H baja"}


def textos_lectura(temperatura: float, humedad: float, alertas: list, hora: str) -> tuple:
    """Las dos líneas para una lectura. Ej.: ('T:23.0°C H:61%', '14:30  OK')."""
    linea1 = "T:{:.1f}°C H:{:.0f}%".format(temperatura, humedad)
    if alertas:
        linea2 = "! " + " ".join(ABREVIATURAS.get(a["tipo"], a["tipo"]) for a in alertas)
    else:
        linea2 = hora + "  OK"
    return linea1, linea2


def mostrar_lectura(pantalla, temperatura: float, humedad: float, alertas: list) -> None:
    pantalla.mostrar(*textos_lectura(temperatura, humedad, alertas, time.strftime("%H:%M")))
    pantalla.color(*(ROJO if alertas else VERDE))


def mostrar_sin_lectura(pantalla) -> None:
    pantalla.mostrar("Sensor sin", "respuesta " + time.strftime("%H:%M"))
    pantalla.color(*AMARILLO)


def crear_pantalla():
    """Devuelve la pantalla según LCD (0, 1 o consola), o None si no se usa o falla."""
    if config.LCD == "consola":
        return PantallaConsola()
    if config.LCD != "1":
        return None
    try:
        pantalla = PantallaLCD()
        pantalla.mostrar("Monitor T/H", "Iniciando...")
        return pantalla
    except Exception as error:  # sin pantalla el lector debe seguir funcionando
        log.warning("No se pudo iniciar la pantalla LCD (%s). Se continúa sin ella.", error)
        return None


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    lcd = PantallaLCD()
    if len(sys.argv) > 1:
        lcd.mostrar(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "")
    else:
        lcd.mostrar("Grove LCD RGB", "version v{}".format(lcd.version))
    for c in (ROJO, VERDE, (0, 0, 255), BLANCO):  # prueba de la luz de fondo
        lcd.color(*c)
        time.sleep(0.7)
