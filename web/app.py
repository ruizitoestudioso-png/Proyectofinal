"""Aplicación web (dashboard + API REST) — PROYEC-13 a PROYEC-18 / PROYEC-31 a PROYEC-33.

Uso:
    python3 -m web.app       # http://<IP-de-la-raspberry>:5000
"""
import csv
import io
import os
from datetime import datetime, timedelta

from flask import Flask, Response, jsonify, render_template, request, url_for

import config
from db import repositorio

app = Flask(__name__)
# Flask 1.1 le dice al navegador que guarde los archivos estáticos 12 horas; así,
# tras un `git pull`, el navegador seguía usando el app.js viejo. Con 0 siempre
# pide la versión actual.
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0


@app.context_processor
def _version_estaticos():
    """`estatico('app.js')` devuelve la URL con ?v=<fecha de modificación>, así un
    navegador que guardó una versión vieja descarga la nueva en cuanto cambia."""
    def estatico(nombre):
        ruta = os.path.join(app.static_folder, nombre)
        version = int(os.path.getmtime(ruta)) if os.path.exists(ruta) else 0
        return url_for("static", filename=nombre, v=version)
    return {"estatico": estatico}


def _iso(momento):
    return momento.replace(microsecond=0).isoformat()


def _rango_fechas():
    """Lee ?desde=&hasta= (fecha o fecha-hora). Por defecto: últimas 24 horas."""
    ahora = datetime.now()
    desde = request.args.get("desde") or _iso(ahora - timedelta(hours=24))
    hasta = request.args.get("hasta") or _iso(ahora)
    if len(desde) == 10:          # solo fecha: desde el inicio del día
        desde += "T00:00:00"
    if len(hasta) == 10:          # solo fecha: hasta el final del día
        hasta += "T23:59:59"
    elif len(hasta) == 16:        # fecha-hora sin segundos (input datetime-local)
        hasta += ":59"
    return desde, hasta


@app.route("/")
def inicio():
    return render_template("index.html")


@app.route("/api/actual")
def api_actual():
    lectura = repositorio.ultima_lectura()
    conf = repositorio.obtener_configuracion()
    alertas = repositorio.verificar_umbrales(lectura["temperatura"], lectura["humedad"], conf) if lectura else []
    return jsonify(lectura=lectura, alertas=alertas, configuracion=conf)


@app.route("/api/historial")
def api_historial():
    desde, hasta = _rango_fechas()
    return jsonify(
        desde=desde,
        hasta=hasta,
        lecturas=repositorio.lecturas_entre(desde, hasta),
        resumen=repositorio.resumen_entre(desde, hasta),
    )


@app.route("/api/alertas")
def api_alertas():
    limite = min(int(request.args.get("limite", 10)), 100)
    return jsonify(repositorio.alertas_recientes(limite))


@app.route("/api/configuracion", methods=["GET", "POST"])
def api_configuracion():
    if request.method == "GET":
        return jsonify(repositorio.obtener_configuracion())

    datos = request.get_json(silent=True) or {}
    try:
        valores = {
            "temp_min": float(datos["temp_min"]),
            "temp_max": float(datos["temp_max"]),
            "hum_min": float(datos["hum_min"]),
            "hum_max": float(datos["hum_max"]),
            "intervalo_s": int(datos["intervalo_s"]),
        }
    except (KeyError, TypeError, ValueError):
        return jsonify(error="Faltan campos o tienen un formato inválido"), 400

    if valores["temp_min"] >= valores["temp_max"]:
        return jsonify(error="La temperatura mínima debe ser menor que la máxima"), 400
    if valores["hum_min"] >= valores["hum_max"]:
        return jsonify(error="La humedad mínima debe ser menor que la máxima"), 400
    if not (0 <= valores["hum_min"] and valores["hum_max"] <= 100):
        return jsonify(error="La humedad debe estar entre 0 y 100 %"), 400
    if not 2 <= valores["intervalo_s"] <= 3600:
        return jsonify(error="El intervalo debe estar entre 2 y 3600 segundos"), 400

    return jsonify(repositorio.actualizar_configuracion(**valores))


@app.route("/api/exportar.csv")
def api_exportar_csv():
    desde, hasta = _rango_fechas()
    buffer = io.StringIO()
    escritor = csv.writer(buffer)
    escritor.writerow(["fecha_hora", "temperatura_c", "humedad_pct"])
    for fila in repositorio.lecturas_entre(desde, hasta):
        escritor.writerow([fila["fecha_hora"], fila["temperatura"], fila["humedad"]])
    nombre = "lecturas_{}_{}.csv".format(desde[:10], hasta[:10])
    return Response(
        "﻿" + buffer.getvalue(),  # BOM para que Excel muestre bien las tildes
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=" + nombre},
    )


if __name__ == "__main__":
    repositorio.inicializar()
    app.run(host=config.WEB_HOST, port=config.WEB_PORT)
