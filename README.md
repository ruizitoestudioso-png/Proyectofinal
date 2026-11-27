# Sensor de temperatura y humedad con base de datos

Este proyecto es el proyecto final del curso. Una **Raspberry Pi** con un sensor **DHT22** mide la temperatura y la humedad cada cierto tiempo y guarda cada medición en una base de datos **SQLite**. Las lecturas se ven en un **dashboard web** con gráficas, filtros por fecha, alertas por umbral y exportación a CSV.

- **Repositorio:** https://github.com/ruizitoestudioso-png/Proyectofinal
- **Gestión:** Jira, proyecto `PROYEC`
- **Documentación:** Confluence, espacio `PR` (Proyectofinal)

## Estructura

```
config.py              Configuración (variables de entorno)
sensor/lector.py       Lee el DHT22, valida, guarda y genera alertas (modo simulado incluido)
db/schema.sql          Tablas: lecturas, configuracion, alertas
db/repositorio.py      Acceso a la base de datos
web/app.py             API REST + dashboard (Flask)
web/templates/         HTML del dashboard
web/static/            CSS y JavaScript (Chart.js)
deploy/*.service       Servicios systemd para el arranque automático
```

## Conexión del sensor

| DHT22 | Raspberry Pi |
|---|---|
| VCC | Pin 1 (3.3 V) |
| DATA | Pin 7 (GPIO4), con una resistencia de 10 kΩ hacia 3.3 V |
| GND | Pin 6 (GND) |

## Instalación en la Raspberry Pi

```bash
sudo apt update && sudo apt install -y python3-venv python3-pip libgpiod2 git
git clone https://github.com/ruizitoestudioso-png/Proyectofinal.git ~/sensor-th
cd ~/sensor-th
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m db.repositorio --init
```

Para ejecutarlo, abre dos terminales:

```bash
python -m sensor.lector     # terminal 1: lee el sensor y guarda en la BD
python -m web.app           # terminal 2: dashboard en http://<IP>:5000
```

La IP de la Raspberry se obtiene con `hostname -I`.

### Arranque automático

```bash
sudo cp deploy/*.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now sensor-lector sensor-web
```

## Probar en un PC sin la Raspberry

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
$env:SIMULADO="1"; python -m sensor.lector     # terminal 1
python -m web.app                              # terminal 2 → http://localhost:5000
```

En Linux o macOS, el lector se lanza con `SIMULADO=1 python -m sensor.lector`.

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
