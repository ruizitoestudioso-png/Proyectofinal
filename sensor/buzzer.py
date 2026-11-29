"""Grove Buzzer conectado a un puerto digital del GrovePi (D3 por defecto).

Suena cuando empieza una alerta (la temperatura o la humedad salen del rango
configurado en el dashboard). No suena sin parar: vuelve a sonar solo si
aparece una alerta distinta o si la alerta se quitó y volvió.

Variables de entorno:
    BUZZER=1           activa el buzzer real (0 = sin buzzer, consola = lo imita en la terminal)
    BUZZER_PUERTO=3    puerto digital del GrovePi (D3 -> 3, D8 -> 8)

Prueba rápida (pita 3 veces):
    BUZZER_PUERTO=3 python3 -m sensor.buzzer
"""
import logging
import time

import config

log = logging.getLogger("buzzer")

PITIDOS = 3
DURACION_S = 0.2   # cuánto dura cada pitido
PAUSA_S = 0.15     # silencio entre pitidos


class BuzzerGrovePi:
    """Grove Buzzer: con 1 en el pin suena, con 0 se calla."""

    def __init__(self, puerto=config.BUZZER_PUERTO):
        import grovepi

        self._grovepi = grovepi
        self._puerto = puerto
        grovepi.pinMode(puerto, "OUTPUT")
        grovepi.digitalWrite(puerto, 0)
        log.info("Buzzer listo en el puerto D%d", puerto)

    def pitar(self, veces=PITIDOS):
        try:
            for _ in range(veces):
                self._grovepi.digitalWrite(self._puerto, 1)
                time.sleep(DURACION_S)
                self._grovepi.digitalWrite(self._puerto, 0)
                time.sleep(PAUSA_S)
        finally:
            self._apagar()

    def _apagar(self):
        # Si el bus I2C falla a mitad del pitido, se insiste en apagarlo para que
        # no se quede sonando
        for _ in range(3):
            try:
                self._grovepi.digitalWrite(self._puerto, 0)
                return
            except (IOError, OSError):
                time.sleep(0.05)

    def cerrar(self):
        self._apagar()


class BuzzerConsola:
    """Imita el buzzer en la terminal (BUZZER=consola), para probar sin hardware."""

    def pitar(self, veces=PITIDOS):
        print("[buzzer: " + " ".join(["bip"] * veces) + "]", flush=True)

    def cerrar(self):
        pass


class AvisoSonoro:
    """Decide cuándo sonar: solo cuando aparece una alerta nueva."""

    def __init__(self, buzzer):
        self._buzzer = buzzer
        self._anteriores = frozenset()

    def revisar(self, alertas):
        """`alertas` es la lista de verificar_umbrales (o None si no hubo lectura)."""
        if alertas is None:  # sensor sin respuesta: no cambia nada
            return
        actuales = frozenset(a["tipo"] for a in alertas)
        nuevas = actuales - self._anteriores
        self._anteriores = actuales
        if not nuevas or self._buzzer is None:
            return
        try:
            self._buzzer.pitar()
        except Exception as error:  # un fallo del buzzer nunca detiene el lector
            log.warning("No se pudo hacer sonar el buzzer: %s", error)

    def cerrar(self):
        if self._buzzer is not None:
            try:
                self._buzzer.cerrar()
            except Exception:
                pass


def crear_buzzer():
    """Devuelve el buzzer según BUZZER (0, 1 o consola), o None si no se usa o falla."""
    if config.BUZZER == "consola":
        return BuzzerConsola()
    if config.BUZZER != "1":
        return None
    try:
        return BuzzerGrovePi()
    except Exception as error:  # sin buzzer el lector debe seguir funcionando
        log.warning("No se pudo iniciar el buzzer en D%d (%s). Se continúa sin él.",
                    config.BUZZER_PUERTO, error)
        return None


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    BuzzerGrovePi().pitar()
