"""Lector del sensor DHT22 — PROYEC-7 / PROYEC-8 / PROYEC-9 / PROYEC-30.

Lee temperatura y humedad cada `intervalo_s` segundos (configurable desde el
dashboard), valida la lectura, la guarda en la base de datos y registra alertas.

Uso:
    python -m sensor.lector              # Raspberry Pi con DHT22 en GPIO4
    SIMULADO=1 python -m sensor.lector   # PC sin hardware
    python -m sensor.lector --una-vez    # una sola lectura (prueba rápida)
"""
import argparse
import logging
import math
import random
import time

import config
from db import repositorio

log = logging.getLogger("lector")


class SensorDHT22:
    """Sensor real conectado a la Raspberry Pi."""

    def __init__(self, pin: str = config.GPIO_PIN):
        import adafruit_dht  # solo existe en la Raspberry
        import board

        self._dispositivo = adafruit_dht.DHT22(getattr(board, pin), use_pulseio=False)

    def leer(self) -> tuple[float | None, float | None]:
        return self._dispositivo.temperature, self._dispositivo.humidity

    def cerrar(self) -> None:
        self._dispositivo.exit()


class SensorSimulado:
    """Genera lecturas realistas (ciclo diario + ruido) para probar sin hardware."""

    def __init__(self):
        self._t0 = time.time()

    def leer(self) -> tuple[float, float]:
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
        except RuntimeError as error:
            # El DHT22 falla con frecuencia; es normal y basta con reintentar
            log.warning("Fallo de lectura (intento %d): %s", intento, error)
        time.sleep(espera_s)  # el DHT22 necesita >= 2 s entre lecturas
    log.error("No se obtuvo una lectura válida tras %d intentos", reintentos)
    return None


def procesar_lectura(sensor) -> dict | None:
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
    if config.SIMULADO:
        log.info("Modo SIMULADO: no se usa hardware")
        return SensorSimulado()
    return SensorDHT22()


def configurar_logs() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler(config.LOG_PATH, encoding="utf-8")],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Lector del sensor DHT22")
    parser.add_argument("--una-vez", action="store_true", help="hacer una sola lectura y salir")
    args = parser.parse_args()

    configurar_logs()
    repositorio.inicializar()
    sensor = crear_sensor()
    log.info("Lector iniciado. Base de datos: %s", config.DB_PATH)
    try:
        while True:
            procesar_lectura(sensor)
            if args.una_vez:
                break
            # Se relee en cada ciclo para aplicar cambios del dashboard sin reiniciar
            intervalo = max(2, int(repositorio.obtener_configuracion()["intervalo_s"]))
            time.sleep(intervalo)
    except KeyboardInterrupt:
        log.info("Lector detenido por el usuario")
    finally:
        sensor.cerrar()


if __name__ == "__main__":
    main()
