-- Esquema de la base de datos (SQLite) — PROYEC-10 / PROYEC-28

-- Cada medición del sensor
CREATE TABLE IF NOT EXISTS lecturas (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha_hora  TEXT    NOT NULL,          -- ISO 8601: 2026-11-27T17:20:00
    temperatura REAL    NOT NULL,          -- °C
    humedad     REAL    NOT NULL           -- %
);
CREATE INDEX IF NOT EXISTS idx_lecturas_fecha ON lecturas (fecha_hora);

-- Parámetros editables desde el dashboard (una sola fila, id = 1)
CREATE TABLE IF NOT EXISTS configuracion (
    id          INTEGER PRIMARY KEY CHECK (id = 1),
    temp_min    REAL    NOT NULL DEFAULT 15,
    temp_max    REAL    NOT NULL DEFAULT 30,
    hum_min     REAL    NOT NULL DEFAULT 30,
    hum_max     REAL    NOT NULL DEFAULT 70,
    intervalo_s INTEGER NOT NULL DEFAULT 30
);

-- Alertas generadas cuando una lectura sale del rango configurado
CREATE TABLE IF NOT EXISTS alertas (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    lectura_id  INTEGER NOT NULL REFERENCES lecturas (id) ON DELETE CASCADE,
    tipo        TEXT    NOT NULL,          -- TEMP_ALTA, TEMP_BAJA, HUM_ALTA, HUM_BAJA
    mensaje     TEXT    NOT NULL,
    fecha_hora  TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_alertas_fecha ON alertas (fecha_hora);
