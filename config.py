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
#   grovepi  -> módulo Grove de temperatura y humedad conectado al GrovePi (por defecto)
#   dht22    -> DHT22 cableado directo a un GPIO de la Raspberry (sin GrovePi)
#   simulado -> lecturas aleatorias para probar en un PC
SIMULADO = os.environ.get("SIMULADO", "0") == "1"   # atajo: SIMULADO=1 equivale a SENSOR=simulado
SENSOR = "simulado" if SIMULADO else os.environ.get("SENSOR", "grovepi").lower()

# GrovePi: puerto digital donde está conectado el módulo (D4 -> 4)
GROVE_PUERTO = int(os.environ.get("GROVE_PUERTO", "4"))
# GrovePi: 0 = módulo AZUL (DHT11), 1 = módulo BLANCO "Pro" (DHT22/AM2302)
GROVE_MODULO = int(os.environ.get("GROVE_MODULO", "0"))

# DHT22 directo: pin de la Raspberry (D4 = GPIO4 = pin físico 7)
GPIO_PIN = os.environ.get("GPIO_PIN", "D4")

REINTENTOS = int(os.environ.get("REINTENTOS", "3"))

# Pantalla Grove LCD RGB Backlight (puerto I2C del GrovePi)
#   0 = sin pantalla, 1 = LCD real, consola = imita la LCD en la terminal (pruebas)
LCD = os.environ.get("LCD", "0").lower()
#   auto = detecta v4/v5 sola; 4 = v4.0 o anterior; 5 = v5.0
LCD_VERSION = os.environ.get("LCD_VERSION", "auto").lower()

# Grove Buzzer en un puerto digital del GrovePi: suena cuando empieza una alerta
#   0 = sin buzzer, 1 = buzzer real, consola = escribe "bip" en la terminal (pruebas)
BUZZER = os.environ.get("BUZZER", "0").lower()
#   puerto digital (D3 -> 3, D8 -> 8). No uses el mismo del sensor (D4)
BUZZER_PUERTO = int(os.environ.get("BUZZER_PUERTO", "3"))

# Rangos físicos válidos (lecturas fuera de rango se descartan).
# Son los del DHT22; el DHT11 mide 0–50 °C y 20–90 %, que caben dentro.
TEMP_MIN_VALIDA, TEMP_MAX_VALIDA = -40.0, 80.0
HUM_MIN_VALIDA, HUM_MAX_VALIDA = 0.0, 100.0

# Aplicación web
WEB_HOST = os.environ.get("WEB_HOST", "0.0.0.0")
WEB_PORT = int(os.environ.get("WEB_PORT", "5000"))

# Logs
LOG_PATH = Path(os.environ.get("LOG_PATH", BASE_DIR / "sensor.log"))
