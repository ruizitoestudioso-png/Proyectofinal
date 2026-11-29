# Sensor de temperatura y humedad con base de datos

Este es el proyecto final del curso. Una **Raspberry Pi** con un **GrovePi** y el módulo **Grove de temperatura y humedad azul (DHT11)** mide la temperatura y la humedad cada cierto tiempo y guarda cada medición en una base de datos **SQLite**. Las lecturas se ven en una **pantalla Grove LCD RGB Backlight v4.0** (un **Grove Buzzer** pita cuando hay alerta) y en un **dashboard web** con gráficas, filtros por fecha, alertas por umbral y exportación a CSV. Al encender la Raspberry todo arranca solo.

- **Repositorio:** https://github.com/ruizitoestudioso-png/Proyectofinal
- **Gestión:** Jira, proyecto `PROYEC`
- **Documentación:** Confluence, espacio `PR` (Proyectofinal)

## Cómo funciona

```
Módulo DHT11 ──(D4)──▶ GrovePi ──I2C──▶ Raspberry Pi ──▶ sensor/lector.py ──▶ SQLite (datos.db)
                                                               │                     │
Grove LCD RGB ◀──────────(I2C)─────────────────────────────────┤                     ▼
Grove Buzzer  ◀──────────(D3)──────────────────────────────────┘         web/app.py (Flask :5000)
                                                                                     │
                                                                  Navegador (PC / celular) ◀┘
```

1. **El lector** (`sensor/lector.py`) le pide la lectura al GrovePi cada `intervalo_s` segundos (30 por defecto, configurable entre 2 y 3600). Si la lectura falla o sale de rango, reintenta.
2. Cada lectura válida se **guarda en SQLite** y se compara con los umbrales. Si los supera, se registra una **alerta**.
3. La **LCD** muestra la lectura con luz verde (todo bien), roja (alerta) o amarilla (el sensor no responde). Cuando **empieza** una alerta, el **buzzer** pita 3 veces.
4. **La web** (`web/app.py`) lee la misma base de datos y el dashboard se actualiza solo cada 30 s.

**El servidor es la propia Raspberry Pi.** El lector, la base de datos y la web corren en ella. Para verla desde fuera de la red local se usa un túnel (ver [Acceso desde internet](#acceso-desde-internet)).

## Estructura

```
config.py              Configuración (variables de entorno)
sensor/lector.py       Lee el sensor (GrovePi, DHT22 directo o simulado), valida, guarda y genera alertas
sensor/pantalla.py     Pantalla Grove LCD RGB Backlight v4.0 / v5.0 (I2C)
sensor/buzzer.py       Grove Buzzer: pita cuando empieza una alerta
db/schema.sql          Tablas: lecturas, configuracion, alertas
db/repositorio.py      Acceso a la base de datos
web/app.py             API REST + dashboard (Flask)
web/templates/         HTML del dashboard
web/static/            CSS y JavaScript (Chart.js)
deploy/*.service       Servicios systemd para el arranque automático
```

## Hardware

1. Con la Raspberry **apagada**, monta el GrovePi encima de los pines GPIO.
2. Conecta el módulo de temperatura y humedad al puerto digital **D4**.
3. Conecta la **Grove LCD RGB Backlight** a cualquiera de los puertos **I2C** del GrovePi.
4. Conecta el **Grove Buzzer** al puerto digital **D3**. Para usar otro puerto (por ejemplo **D8**), cambia `BUZZER_PUERTO=8`.

| Módulo | Sensor | Rango | `GROVE_MODULO` |
|---|---|---|---|
| **Azul (el nuestro)** | DHT11 | 0–50 °C, 20–90 %, ±2 °C, ±5 % | `0` (por defecto) |
| Blanco "Pro" | DHT22 / AM2302 | −40–80 °C, 0–100 % | `1` |

Si usas otro puerto digital (D2 a D8), cambia `GROVE_PUERTO`; por ejemplo, para D7 es `GROVE_PUERTO=7`.

### Buzzer

Pita **3 veces** cuando aparece una alerta nueva: al superar un umbral, al sumarse otra alerta (por ejemplo, humedad además de temperatura) o al volver a salirse del rango tras haberse normalizado. No suena sin parar mientras la alerta sigue. Si en el dashboard se bajan los umbrales y la última lectura queda fuera de rango, también pita, sin esperar a la siguiente lectura.

Prueba rápida: `python3 -m sensor.buzzer` (con `BUZZER_PUERTO=8 python3 -m sensor.buzzer` si está en D8).

### Pantalla LCD

| Pantalla | Luz de fondo | Significado |
|---|---|---|
| `T:23.0°C H:61%` / `14:30  OK` | Verde | Todo dentro de los umbrales |
| `T:31.0°C H:75%` / `! T alta H alta` | Roja | Hay alerta |
| `Sensor sin` / `respuesta 14:30` | Amarilla | El sensor no responde |

| Versión (etiqueta del módulo) | Chip de la luz de fondo | `LCD_VERSION` |
|---|---|---|
| **v4.0 (la nuestra)** o anterior | PCA9633 en `0x62` | `4` |
| v5.0 | Chip en `0x30` | `5` |
| No sé | — | `auto` (la detecta sola) |

Si la pantalla no está conectada o falla, el lector sigue funcionando sin ella y deja un aviso en el log.

## Instalación en la Raspberry Pi

Probado en la imagen de **Dexter Industries (Raspbian for Robots, Python 3.5)**, que ya trae la librería `grovepi`. El código funciona con **Python 3.5 o superior**. Todos los comandos van en la **terminal de la Raspberry**, y se usa `python3` (no hace falta un entorno virtual).

**1. Comprobar que la Raspberry ve el hardware.** Deben aparecer `04` (GrovePi), `3e` (texto de la LCD) y `62` (luz de la LCD v4.0):

```bash
sudo i2cdetect -y 1
```

Si la librería `grovepi` no está (`No module named 'grovepi'`), instálala con el script oficial y reinicia:

```bash
curl -kL dexterindustries.com/update_grovepi | bash
sudo reboot
```

**2. Descargar el proyecto e instalar Flask:**

```bash
git clone https://github.com/ruizitoestudioso-png/Proyectofinal.git ~/sensor-th
cd ~/sensor-th
pip3 install --user --timeout 120 -r requirements.txt
python3 -m db.repositorio --init
```

**3. Probar el sensor y la pantalla:**

```bash
python3 -m sensor.pantalla                  # la LCD muestra su versión y cambia de color
LCD=1 python3 -m sensor.lector --una-vez    # una lectura; se queda en la LCD
```

**4. Ejecutar a mano** (dos terminales):

```bash
LCD=1 python3 -m sensor.lector   # terminal 1: lee cada intervalo, guarda y actualiza la LCD
python3 -m web.app               # terminal 2: dashboard en http://localhost:5000
```

Desde otro equipo de la misma red: `http://<IP>:5000`. La IP se obtiene con `hostname -I`.

### Arranque automático

Con los servicios instalados, al encender la Raspberry arrancan solos el lector (con LCD) y la web. Primero detén con **Ctrl + C** lo que tengas corriendo a mano.

```bash
cd ~/sensor-th
sudo cp deploy/sensor-lector.service deploy/sensor-web.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now sensor-lector sensor-web
systemctl status sensor-lector sensor-web       # ambos deben decir active (running)
```

| Para… | Comando |
|---|---|
| Ver los mensajes del lector | `journalctl -u sensor-lector -f` |
| Aplicar cambios tras un `git pull` | `sudo systemctl restart sensor-lector sensor-web` |
| Apagarlos | `sudo systemctl stop sensor-lector sensor-web` |

Los servicios asumen el usuario `pi` y la carpeta `/home/pi/sensor-th`. Para otro módulo, puerto, LCD o buzzer, edita las líneas `Environment=` de `deploy/sensor-lector.service`.

### Cambiar el intervalo de lectura

Desde el formulario de configuración del dashboard o, sin web, con:

```bash
python3 -c "from db import repositorio; print(repositorio.actualizar_configuracion(intervalo_s=5))"
```

El lector aplica el cambio en el siguiente ciclo, sin reiniciarlo.

### Acceso desde internet

Con un túnel gratuito de Cloudflare la Raspberry obtiene un enlace público (`https://….trycloudflare.com`), sin abrir puertos del router:

```bash
wget https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-arm
chmod +x cloudflared-linux-arm
./cloudflared-linux-arm tunnel --url http://localhost:5000
```

El enlace funciona mientras la Raspberry y ese comando estén encendidos, y cambia cada vez. El formulario de configuración no tiene contraseña: compártelo solo con quien deba usarlo.

### Problemas comunes

| Síntoma | Solución |
|---|---|
| `SyntaxError` al arrancar | Código viejo. Haz `git pull` |
| `No module named 'grovepi'` | Instala la librería con el script de Dexter (paso 1) |
| `No module named 'flask'` | Repite `pip3 install --user -r requirements.txt` |
| `TypeError: ... 'Retry' and 'int'` al instalar | Se cortó internet durante la descarga. Repite el comando |
| `can't open file '-m'` | El guion se copió como `–`. Escribe los comandos a mano |
| `i2cdetect` no muestra `04` | Revisa que el GrovePi esté bien encajado y que I2C esté habilitado (`sudo raspi-config` → Interface Options → I2C) |
| `Remote I/O error` (121) ocasional | Es normal en el bus I2C. El lector y la LCD reintentan solos |
| Siempre da `nan` | Revisa el puerto (`GROVE_PUERTO`) y el tipo de módulo (`GROVE_MODULO`) |
| La LCD muestra texto pero no se enciende la luz | Versión equivocada. Prueba `LCD_VERSION=5` o `auto` |
| La LCD no muestra nada | Revisa que esté en un puerto I2C y que `i2cdetect` muestre `3e` |

### Sin GrovePi

Si el DHT22 va cableado directo a la Raspberry (DATA al GPIO4, pin 7, con una resistencia de 10 kΩ a 3.3 V), usa `SENSOR=dht22`. Requiere Python 3.7 o superior.

## Probar en un PC sin la Raspberry

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
$env:SIMULADO="1"; $env:LCD="consola"; $env:BUZZER="consola"; python -m sensor.lector   # terminal 1 (LCD y buzzer en la consola)
python -m web.app                                                # terminal 2 → http://localhost:5000
```

En Linux o macOS, el lector se lanza con `SIMULADO=1 LCD=consola python3 -m sensor.lector`.

## Variables de entorno

| Variable | Por defecto | Para qué sirve |
|---|---|---|
| `SENSOR` | `grovepi` | `grovepi`, `dht22` o `simulado` |
| `SIMULADO` | `0` | `1` equivale a `SENSOR=simulado` |
| `GROVE_PUERTO` | `4` | Puerto digital del GrovePi |
| `GROVE_MODULO` | `0` | `0` = azul (DHT11), `1` = blanco (DHT22) |
| `LCD` | `0` | `1` = pantalla real, `0` = sin pantalla, `consola` = la dibuja en la terminal |
| `LCD_VERSION` | `auto` | `4`, `5` o `auto` |
| `BUZZER` | `0` | `1` = buzzer real, `0` = sin buzzer, `consola` = escribe "bip" en la terminal |
| `BUZZER_PUERTO` | `3` | Puerto digital del buzzer (D3 → `3`, D8 → `8`) |
| `DB_PATH` | `datos.db` | Archivo de la base de datos |
| `WEB_PORT` | `5000` | Puerto del dashboard |

El servicio `sensor-lector` ya trae `LCD=1`, `LCD_VERSION=4`, `BUZZER=1` y `BUZZER_PUERTO=3`.

## Base de datos

SQLite, archivo `datos.db` (se crea con `python3 -m db.repositorio --init`).

| Tabla | Contenido |
|---|---|
| `lecturas` | `id`, `fecha_hora` (ISO 8601), `temperatura` (°C), `humedad` (%) |
| `configuracion` | Una fila: `temp_min` 15, `temp_max` 30, `hum_min` 30, `hum_max` 70, `intervalo_s` 30 |
| `alertas` | `id`, `lectura_id` → `lecturas.id`, `tipo` (`TEMP_ALTA`, `TEMP_BAJA`, `HUM_ALTA`, `HUM_BAJA`), `mensaje`, `fecha_hora` |

Ver las últimas lecturas sin la web:

```bash
python3 -c "from db import repositorio as r; [print(x) for x in r.lecturas_entre('2000-01-01','2100-01-01')[-5:]]"
```

## API

| Método | Ruta | Qué devuelve |
|---|---|---|
| GET | `/` | El dashboard |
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
