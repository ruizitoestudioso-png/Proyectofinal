# Sensor de temperatura y humedad con base de datos

Este es el proyecto final del curso. Una **Raspberry Pi** con un **GrovePi** y el módulo **Grove de temperatura y humedad** mide la temperatura y la humedad cada cierto tiempo y guarda cada medición en una base de datos **SQLite**. Las lecturas se ven en una **pantalla Grove LCD RGB** y en un **dashboard web** con gráficas, filtros por fecha, alertas por umbral y exportación a CSV.

- **Repositorio:** https://github.com/ruizitoestudioso-png/Proyectofinal
- **Gestión:** Jira, proyecto `PROYEC`
- **Documentación:** Confluence, espacio `PR` (Proyectofinal)

## Estructura

```
config.py              Configuración (variables de entorno)
sensor/lector.py       Lee el sensor (GrovePi, DHT22 directo o simulado), valida, guarda y genera alertas
sensor/pantalla.py     Pantalla Grove LCD RGB Backlight v4.0 / v5.0 (I2C)
db/schema.sql          Tablas: lecturas, configuracion, alertas
db/repositorio.py      Acceso a la base de datos
web/app.py             API REST + dashboard (Flask)
web/templates/         HTML del dashboard
web/static/            CSS y JavaScript (Chart.js)
deploy/*.service       Servicios systemd para el arranque automático
```

## Hardware

1. Con la Raspberry **apagada**, monta el GrovePi encima de los pines GPIO.
2. Conecta el módulo Grove de temperatura y humedad al puerto digital **D4** con el cable Grove de 4 hilos.

El código sirve para los dos módulos Grove. Solo hay que indicarle cuál es con `GROVE_MODULO`:

| Módulo | Sensor | Rango | `GROVE_MODULO` |
|---|---|---|---|
| Azul | DHT11 | 0–50 °C, 20–90 % | `0` (por defecto) |
| Blanco "Pro" | DHT22 / AM2302 | −40–80 °C, 0–100 % | `1` |

Si usas otro puerto, cambia `GROVE_PUERTO`; por ejemplo, para D7 es `GROVE_PUERTO=7`. Usa los puertos digitales D2 a D8, no los analógicos (A0 a A2) ni los I2C.

### Pantalla LCD

3. Conecta la **Grove LCD RGB Backlight** a cualquiera de los puertos **I2C** del GrovePi.

La pantalla muestra la última lectura y cambia el color de fondo según el estado:

```
T:23.0°C H:61%        verde    -> todo dentro de los umbrales
14:30  OK             rojo     -> alerta (ej. "! T alta H alta")
                      amarillo -> el sensor no responde
```

| Versión (etiqueta del módulo) | Chip de la luz de fondo | `LCD_VERSION` |
|---|---|---|
| v4.0 o anterior | PCA9633 en `0x62` | `4` |
| v5.0 | Chip en `0x30` | `5` |
| No sé | — | `auto` (la detecta sola) |

Si la pantalla no está conectada o falla, el lector sigue funcionando sin ella y deja un aviso en el log.

## Instalación en la Raspberry Pi

**1. Instalar la librería del GrovePi** (script oficial de Dexter Industries). El script también habilita I2C. Al terminar hay que reiniciar:

```bash
curl -kL dexterindustries.com/update_grovepi | bash
sudo reboot
```

**2. Comprobar que la Raspberry ve el GrovePi.** Debe aparecer `04` en la tabla. Con la LCD v4.0 también aparecen `3e` y `62`; con la v5.0, `3e` y `30`:

```bash
sudo i2cdetect -y 1
```

**3. Instalar el proyecto.** El entorno virtual se crea con `--system-site-packages` para que vea la librería `grovepi` instalada en el paso 1:

```bash
sudo apt install -y python3-venv git
git clone https://github.com/ruizitoestudioso-png/Proyectofinal.git ~/sensor-th
cd ~/sensor-th
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m db.repositorio --init
```

**4. Probar el sensor y la pantalla.** Si el módulo es el blanco, antepón también `GROVE_MODULO=1`:

```bash
python -m sensor.pantalla                         # la LCD muestra su versión y cambia de color
LCD=1 python -m sensor.lector --una-vez           # una lectura, mostrada en la LCD
```

**5. Ejecutar.** Abre dos terminales:

```bash
LCD=1 python -m sensor.lector   # terminal 1: lee el sensor, guarda en la BD y muestra en la LCD
python -m web.app               # terminal 2: dashboard en http://<IP>:5000
```

La IP de la Raspberry se obtiene con `hostname -I`.

### Arranque automático

El servicio ya trae la LCD activada (`LCD=1`, `LCD_VERSION=4`). Si tu módulo es el blanco, usas otro puerto o tienes la LCD v5.0, primero edita las líneas `Environment=` de `deploy/sensor-lector.service`.

```bash
sudo cp deploy/*.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now sensor-lector sensor-web
```

### Sin GrovePi

Si el DHT22 va cableado directo a la Raspberry (DATA al GPIO4, pin 7, con una resistencia de 10 kΩ a 3.3 V), usa `SENSOR=dht22`.

### Problemas comunes

| Síntoma | Solución |
|---|---|
| `ModuleNotFoundError: No module named 'grovepi'` | El venv no se creó con `--system-site-packages`, o falta el paso 1 |
| `i2cdetect` no muestra `04` | Revisa que el GrovePi esté bien encajado y que I2C esté habilitado (`sudo raspi-config` → Interface Options → I2C) |
| `Remote I/O error` ocasional | Es normal en el bus I2C. El lector reintenta solo |
| Siempre da `nan` | Revisa el puerto (`GROVE_PUERTO`) y el tipo de módulo (`GROVE_MODULO`) |
| La LCD muestra texto pero no se enciende la luz | Versión equivocada. Prueba `LCD_VERSION=5` o `auto` |
| La LCD no muestra nada | Revisa que esté en un puerto I2C y que `i2cdetect` muestre `3e` |

## Probar en un PC sin la Raspberry

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
$env:SIMULADO="1"; $env:LCD="consola"; python -m sensor.lector   # terminal 1 (la LCD se dibuja en la consola)
python -m web.app                              # terminal 2 → http://localhost:5000
```

En Linux o macOS, el lector se lanza con `SIMULADO=1 python -m sensor.lector`.

## Variables de entorno

| Variable | Por defecto | Para qué sirve |
|---|---|---|
| `SENSOR` | `grovepi` | `grovepi`, `dht22` o `simulado` |
| `GROVE_PUERTO` | `4` | Puerto digital del GrovePi |
| `GROVE_MODULO` | `0` | `0` = azul (DHT11), `1` = blanco (DHT22) |
| `LCD` | `0` | `1` = pantalla real, `0` = sin pantalla, `consola` = la dibuja en la terminal |
| `LCD_VERSION` | `auto` | `4`, `5` o `auto` |
| `DB_PATH` | `datos.db` | Archivo de la base de datos |
| `WEB_PORT` | `5000` | Puerto del dashboard |

## API

| Método | Ruta | Qué devuelve |
|---|---|---|
| GET | `/api/actual` | La última lectura y sus alertas |
| GET | `/api/historial?desde=&hasta=` | Las lecturas del rango, con mínimo, máximo y promedio (por defecto, las últimas 24 h) |
| GET | `/api/alertas?limite=10` | Las alertas más recientes |
| GET / POST | `/api/configuracion` | Los umbrales y el intervalo de muestreo |
| GET | `/api/exportar.csv?desde=&hasta=` | Las lecturas del rango en CSV |

## Convención con Jira

Toda rama, commit y PR lleva la clave de la incidencia para que aparezca en Jira:

```
feature/PROYEC-7-lectura-periodica
PROYEC-11: guardar lectura en SQLite
```
