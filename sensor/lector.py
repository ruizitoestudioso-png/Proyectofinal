"""Lector del sensor de temperatura y humedad — PROYEC-7 / PROYEC-8 / PROYEC-9 / PROYEC-30 / PROYEC-17.

Lee temperatura y humedad cada `intervalo_s` segundos (configurable desde el
dashboard), valida la lectura, la guarda en la base de datos, registra alertas
y, si hay pantalla LCD (LCD=1), la muestra en ella. Con BUZZER=1, el Grove
Buzzer pita cuando empieza una alerta.

Uso:
    python3 -m sensor.lector              # Raspberry + GrovePi (módulo en D4 por defecto)
    LCD=1 python3 -m sensor.lector        # además muestra la lectura en la Grove LCD RGB
    BUZZER=1 python3 -m sensor.lector     # además pita con el Grove Buzzer (D3) al haber alerta
    SENSOR=dht22 python3 -m sensor.lector # DHT22 cableado directo a GPIO4
    SIMULADO=1 python3 -m sensor.lector   # PC sin hardware
    python3 -m sensor.lector --una-vez    # una sola lectura (prueba rápida)
"""
import argparse
import logging
import math
import random
import time

import config
from db import repositorio
from sensor import buzzer as bz
from sensor import pantalla as lcd

log = logging.getLogger("lector")


class SensorGrovePi:
    """Módulo Grove de temperatura y humedad conectado a un puerto digital del GrovePi.

    El GrovePi lee el sensor con su propio microcontrolador y la Raspberry le pide
    el dato por I2C (dirección 0x04) con la librería `grovepi` de Dexter Industries.
    """

    NOMBRES_MODULO = {0: "azul (DHT11)", 1: "blanco Pro (DHT22)"}

    def __init__(self, puerto: int = config.GROVE_PUERTO, modulo: int = config.GROVE_MODULO):
        import grovepi  # se instala con el script de Dexter Industries (ver README)

        self._grovepi = grovepi
        self._puerto = puerto
        self._modulo = modulo
        log.info("GrovePi: módulo %s en el puerto D%d",
                 self.NOMBRES_MODULO.get(modulo, "tipo {}".format(modulo)), puerto)

    def leer(self):
        temperatura, humedad = self._grovepi.dht(self._puerto, self._modulo)
        # Cuando la lectura falla, la librería devuelve nan en vez de lanzar error
        if any(v is None or math.isnan(v) for v in (temperatura, humedad)):
            raise RuntimeError("el GrovePi devolvió una lectura vacía (nan)")
        return float(temperatura), float(humedad)

    def cerrar(self) -> None:
        pass


class SensorDHT22:
    """DHT22 cableado directo a un GPIO de la Raspberry (sin GrovePi)."""

    def __init__(self, pin: str = config.GPIO_PIN):
        import adafruit_dht  # solo existe en la Raspberry
        import board

        self._dispositivo = adafruit_dht.DHT22(getattr(board, pin), use_pulseio=False)

    def leer(self):
        return self._dispositivo.temperature, self._dispositivo.humidity

    def cerrar(self) -> None:
        self._dispositivo.exit()


class SensorSimulado:
    """Genera lecturas realistas (ciclo diario + ruido) para probar sin hardware."""

    def __init__(self):
        self._t0 = time.time()

    def leer(self):
        fase = (time.time() - self._t0) / 600 * 2 * math.pi  # un "día" cada 10 min
        temperatura = 24 + 5 * math.sin(fase) + random.uniform(-0.4, 0.4)
        humedad = 55 - 12 * math.sin(fase) + random.uniform(-1.5, 1.5)
        return temperatura, humedad

    def cerrar(self) -> None:
        pass


def es_valida(temperatura, humedad) -> bool:
    return (
        temperatura is not None
        and humedad is not None
        and config.TEMP_MIN_VALIDA <= temperatura <= config.TEMP_MAX_VALIDA
        and config.HUM_MIN_VALIDA <= humedad <= config.HUM_MAX_VALIDA
    )


def leer_validado(sensor, reintentos: int = config.REINTENTOS, espera_s: float = 2.0):
    """Intenta leer hasta `reintentos` veces. Devuelve (temp, hum) o None."""
    for intento in range(1, reintentos + 1):
        try:
            temperatura, humedad = sensor.leer()
            if es_valida(temperatura, humedad):
                return temperatura, humedad
            log.warning("Lectura fuera de rango (intento %d): T=%s H=%s", intento, temperatura, humedad)
        except (RuntimeError, OSError) as error:
            # Los DHT fallan con frecuencia y el bus I2C del GrovePi a veces también;
            # es normal y basta con reintentar
            log.warning("Fallo de lectura (intento %d): %s", intento, error)
        time.sleep(espera_s)  # los DHT necesitan >= 2 s entre lecturas
    log.error("No se obtuvo una lectura válida tras %d intentos", reintentos)
    return None


def procesar_lectura(sensor):
    """Lee, guarda en la BD y registra alertas. Devuelve la lectura guardada."""
    resultado = leer_validado(sensor)
    if resultado is None:
        return None
    temperatura, humedad = resultado
    try:
        lectura_id = repositorio.guardar_lectura(temperatura, humedad)
        alertas = repositorio.verificar_umbrales(temperatura, humedad, repositorio.obtener_configuracion())
        repositorio.registrar_alertas(lectura_id, alertas)
    except Exception:  # la BD no disponible no debe detener el lector
        log.exception("No se pudo guardar la lectura en la base de datos")
        return None
    log.info("T=%.1f °C  H=%.1f %%%s", temperatura, humedad,
             "  ALERTA: " + "; ".join(a["mensaje"] for a in alertas) if alertas else "")
    return {"id": lectura_id, "temperatura": temperatura, "humedad": humedad, "alertas": alertas}


def crear_sensor():
    if config.SENSOR == "simulado":
        log.info("Modo SIMULADO: no se usa hardware")
        return SensorSimulado()
    if config.SENSOR == "grovepi":
        return SensorGrovePi()
    if config.SENSOR == "dht22":
        return SensorDHT22()
    raise SystemExit("SENSOR='{}' no es válido. Usa grovepi, dht22 o simulado.".format(config.SENSOR))


def configurar_logs() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(str(config.LOG_PATH), encoding="utf-8")],
    )


def actualizar_pantalla(pantalla, lectura) -> None:
    """Muestra la lectura en la LCD. Un fallo de la pantalla nunca detiene el lector."""
    if pantalla is None:
        return
    try:
        if lectura is None:
            lcd.mostrar_sin_lectura(pantalla)
        else:
            lcd.mostrar_lectura(pantalla, lectura["temperatura"], lectura["humedad"], lectura["alertas"])
    except Exception as error:
        log.warning("No se pudo actualizar la pantalla LCD: %s", error)


def esperar_siguiente_lectura(pantalla, lectura, aviso=None, paso_s=2):
    """Espera `intervalo_s` segundos. Mientras tanto revisa cada `paso_s` si en
    el dashboard cambiaron los umbrales o el intervalo:
      - umbrales nuevos: la LCD se vuelve a pintar enseguida con la última lectura
        (verde o rojo según los nuevos límites), sin esperar a la siguiente lectura;
      - intervalo nuevo: se aplica sin reiniciar el lector.
    Si con los nuevos umbrales aparece una alerta, también suena el buzzer.
    """
    conf = repositorio.obtener_configuracion()
    inicio = time.time()
    while time.time() - inicio < max(2, int(conf["intervalo_s"])):
        time.sleep(paso_s)
        try:
            nueva = repositorio.obtener_configuracion()
        except Exception:  # BD ocupada un instante: se revisa en el siguiente paso
            continue
        if nueva == conf:
            continue
        log.info("Configuración cambiada desde el dashboard: %s", nueva)
        if lectura is not None:
            alertas = repositorio.verificar_umbrales(lectura["temperatura"], lectura["humedad"], nueva)
            lectura = dict(lectura, alertas=alertas)
            actualizar_pantalla(pantalla, lectura)
            if aviso is not None:
                aviso.revisar(alertas)
        conf = nueva


def main() -> None:
    parser = argparse.ArgumentParser(description="Lector del sensor de temperatura y humedad")
    parser.add_argument("--una-vez", action="store_true", help="hacer una sola lectura y salir")
    args = parser.parse_args()

    configurar_logs()
    repositorio.inicializar()
    sensor = crear_sensor()
    pantalla = lcd.crear_pantalla()
    aviso = bz.AvisoSonoro(bz.crear_buzzer())
    log.info("Lector iniciado. Base de datos: %s", config.DB_PATH)
    try:
        while True:
            lectura = procesar_lectura(sensor)
            actualizar_pantalla(pantalla, lectura)
            aviso.revisar(lectura["alertas"] if lectura else None)
            if args.una_vez:
                break
            esperar_siguiente_lectura(pantalla, lectura, aviso)
    except KeyboardInterrupt:
        log.info("Lector detenido por el usuario")
    finally:
        sensor.cerrar()
        aviso.cerrar()
        # Con --una-vez la última lectura se queda en la LCD; al detener el
        # lector continuo (Ctrl+C o systemctl stop) la pantalla se apaga
        if pantalla is not None and not args.una_vez:
            try:
                pantalla.cerrar()
            except Exception:
                pass


if __name__ == "__main__":
    main()
