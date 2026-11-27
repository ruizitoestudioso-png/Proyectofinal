"""Configuración general del proyecto.

Todos los valores se pueden cambiar con variables de entorno, sin tocar el código.
Los umbrales de alerta y el intervalo de muestreo NO están aquí: se guardan en la
tabla `configuracion` de la base de datos y se editan desde el dashboard.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# Base de datos SQLite (archivo local)
DB_PATH = Path(os.environ.get("DB_PATH", BASE_DIR / "datos.db"))

# Sensor
SIMULADO = os.environ.get("SIMULADO", "0") == "1"   # SIMULADO=1 para probar sin Raspberry
GPIO_PIN = os.environ.get("GPIO_PIN", "D4")          # D4 = GPIO4 = pin físico 7
REINTENTOS = int(os.environ.get("REINTENTOS", "3"))

# Rangos físicos válidos del DHT22 (lecturas fuera de rango se descartan)
TEMP_MIN_VALIDA, TEMP_MAX_VALIDA = -40.0, 80.0
HUM_MIN_VALIDA, HUM_MAX_VALIDA = 0.0, 100.0

# Aplicación web
WEB_HOST = os.environ.get("WEB_HOST", "0.0.0.0")
WEB_PORT = int(os.environ.get("WEB_PORT", "5000"))

# Logs
LOG_PATH = Path(os.environ.get("LOG_PATH", BASE_DIR / "sensor.log"))
