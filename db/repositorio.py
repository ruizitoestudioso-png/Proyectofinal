"""Acceso a la base de datos SQLite — PROYEC-11 / PROYEC-12 / PROYEC-29.

Uso desde consola:
    python3 -m db.repositorio --init      # crea las tablas
"""
import argparse
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from config import DB_PATH

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
CAMPOS_CONFIG = ("temp_min", "temp_max", "hum_min", "hum_max", "intervalo_s")


def ahora() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


@contextmanager
def conectar():
    """Abre una conexión, hace commit al terminar y siempre la cierra."""
    con = sqlite3.connect(str(DB_PATH), timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def inicializar() -> None:
    """Crea las tablas (si no existen) y la fila de configuración por defecto."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with conectar() as con:
        # WAL permite que la web lea mientras el lector escribe
        con.execute("PRAGMA journal_mode = WAL")
        con.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        con.execute("INSERT OR IGNORE INTO configuracion (id) VALUES (1)")


# ---------------------------------------------------------------- lecturas
def guardar_lectura(temperatura: float, humedad: float, fecha_hora=None) -> int:
    """Inserta una lectura y devuelve su id."""
    with conectar() as con:
        cur = con.execute(
            "INSERT INTO lecturas (fecha_hora, temperatura, humedad) VALUES (?, ?, ?)",
            (fecha_hora or ahora(), round(temperatura, 1), round(humedad, 1)),
        )
        return cur.lastrowid


def ultima_lectura():
    with conectar() as con:
        fila = con.execute("SELECT * FROM lecturas ORDER BY fecha_hora DESC, id DESC LIMIT 1").fetchone()
    return dict(fila) if fila else None


def lecturas_entre(desde: str, hasta: str) -> list:
    """Lecturas con desde <= fecha_hora <= hasta, ordenadas por fecha."""
    with conectar() as con:
        filas = con.execute(
            "SELECT fecha_hora, temperatura, humedad FROM lecturas "
            "WHERE fecha_hora BETWEEN ? AND ? ORDER BY fecha_hora",
            (desde, hasta),
        ).fetchall()
    return [dict(f) for f in filas]


def resumen_entre(desde: str, hasta: str) -> dict:
    """Cantidad, mínimo, máximo y promedio de temperatura y humedad en el rango."""
    with conectar() as con:
        fila = con.execute(
            """SELECT COUNT(*) AS cantidad,
                      MIN(temperatura) AS temp_min, MAX(temperatura) AS temp_max,
                      ROUND(AVG(temperatura), 1) AS temp_prom,
                      MIN(humedad) AS hum_min, MAX(humedad) AS hum_max,
                      ROUND(AVG(humedad), 1) AS hum_prom
               FROM lecturas WHERE fecha_hora BETWEEN ? AND ?""",
            (desde, hasta),
        ).fetchone()
    return dict(fila)


# ----------------------------------------------------------- configuración
def obtener_configuracion() -> dict:
    with conectar() as con:
        fila = con.execute("SELECT * FROM configuracion WHERE id = 1").fetchone()
    if fila is None:  # base de datos sin inicializar
        inicializar()
        return obtener_configuracion()
    conf = dict(fila)
    conf.pop("id", None)
    return conf


def actualizar_configuracion(**valores) -> dict:
    cambios = {k: v for k, v in valores.items() if k in CAMPOS_CONFIG}
    if cambios:
        columnas = ", ".join("{} = ?".format(k) for k in cambios)
        with conectar() as con:
            con.execute("UPDATE configuracion SET {} WHERE id = 1".format(columnas), tuple(cambios.values()))
    return obtener_configuracion()


# ----------------------------------------------------------------- alertas
def verificar_umbrales(temperatura: float, humedad: float, conf: dict) -> list:
    """Devuelve las alertas que produce una lectura (sin guardarlas)."""
    alertas = []
    if temperatura > conf["temp_max"]:
        alertas.append({"tipo": "TEMP_ALTA", "mensaje": "Temperatura alta: {:.1f} °C (máx {} °C)".format(temperatura, conf["temp_max"])})
    elif temperatura < conf["temp_min"]:
        alertas.append({"tipo": "TEMP_BAJA", "mensaje": "Temperatura baja: {:.1f} °C (mín {} °C)".format(temperatura, conf["temp_min"])})
    if humedad > conf["hum_max"]:
        alertas.append({"tipo": "HUM_ALTA", "mensaje": "Humedad alta: {:.1f} % (máx {} %)".format(humedad, conf["hum_max"])})
    elif humedad < conf["hum_min"]:
        alertas.append({"tipo": "HUM_BAJA", "mensaje": "Humedad baja: {:.1f} % (mín {} %)".format(humedad, conf["hum_min"])})
    return alertas


def registrar_alertas(lectura_id: int, alertas: list) -> None:
    if not alertas:
        return
    fecha = ahora()
    with conectar() as con:
        con.executemany(
            "INSERT INTO alertas (lectura_id, tipo, mensaje, fecha_hora) VALUES (?, ?, ?, ?)",
            [(lectura_id, a["tipo"], a["mensaje"], fecha) for a in alertas],
        )


def alertas_recientes(limite: int = 10) -> list:
    with conectar() as con:
        filas = con.execute(
            "SELECT tipo, mensaje, fecha_hora FROM alertas ORDER BY fecha_hora DESC, id DESC LIMIT ?",
            (limite,),
        ).fetchall()
    return [dict(f) for f in filas]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Utilidades de la base de datos")
    parser.add_argument("--init", action="store_true", help="crear las tablas")
    args = parser.parse_args()
    if args.init:
        inicializar()
        print("Base de datos lista en {}".format(DB_PATH))
    else:
        parser.print_help()
