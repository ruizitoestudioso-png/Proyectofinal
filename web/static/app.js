// Dashboard: lectura actual, historial con gráfica, configuración y alertas.
const REFRESCO_MS = 30000;
const $ = (id) => document.getElementById(id);
let grafica = null;
let filtroActivo = false; // si hay filtro manual, no se refresca el historial solo

const fmt = (v) => (v === null || v === undefined ? "--" : Number(v).toFixed(1));
const fmtFecha = (iso) => new Date(iso).toLocaleString("es-CO", { dateStyle: "short", timeStyle: "medium" });

async function obtenerJSON(url, opciones) {
  const r = await fetch(url, opciones);
  const datos = await r.json();
  if (!r.ok) throw new Error(datos.error || `Error ${r.status}`);
  return datos;
}

// ---------------------------------------------------------- lectura actual
async function cargarActual() {
  try {
    const { lectura, alertas, configuracion: c } = await obtenerJSON("/api/actual");
    $("estado").textContent = "en línea";
    $("rango-temp").textContent = `Rango permitido: ${c.temp_min} – ${c.temp_max} °C`;
    $("rango-hum").textContent = `Rango permitido: ${c.hum_min} – ${c.hum_max} %`;
    if (!lectura) {
      $("fecha").textContent = "Sin lecturas aún";
      return;
    }
    $("temp").textContent = fmt(lectura.temperatura);
    $("hum").textContent = fmt(lectura.humedad);
    $("fecha").textContent = fmtFecha(lectura.fecha_hora);

    const tipos = alertas.map((a) => a.tipo);
    $("tarjeta-temp").classList.toggle("en-alerta", tipos.some((t) => t.startsWith("TEMP")));
    $("tarjeta-hum").classList.toggle("en-alerta", tipos.some((t) => t.startsWith("HUM")));
    const banner = $("banner-alerta");
    banner.hidden = alertas.length === 0;
    banner.textContent = alertas.map((a) => "⚠ " + a.mensaje).join("   ");
  } catch (e) {
    $("estado").textContent = "sin conexión";
  }
}

// ---------------------------------------------------------------- historial
function parametrosFiltro() {
  const p = new URLSearchParams();
  if ($("desde").value) p.set("desde", $("desde").value);
  if ($("hasta").value) p.set("hasta", $("hasta").value);
  return p.toString();
}

async function cargarHistorial() {
  const qs = parametrosFiltro();
  $("btn-csv").href = "/api/exportar.csv" + (qs ? "?" + qs : "");
  const { lecturas, resumen: r } = await obtenerJSON("/api/historial" + (qs ? "?" + qs : ""));

  $("r-tmin").textContent = fmt(r.temp_min);
  $("r-tmax").textContent = fmt(r.temp_max);
  $("r-tprom").textContent = fmt(r.temp_prom);
  $("r-hmin").textContent = fmt(r.hum_min);
  $("r-hmax").textContent = fmt(r.hum_max);
  $("r-hprom").textContent = fmt(r.hum_prom);
  $("r-n").textContent = r.cantidad;

  const etiquetas = lecturas.map((l) => fmtFecha(l.fecha_hora));
  const temps = lecturas.map((l) => l.temperatura);
  const hums = lecturas.map((l) => l.humedad);

  if (grafica) {
    grafica.data.labels = etiquetas;
    grafica.data.datasets[0].data = temps;
    grafica.data.datasets[1].data = hums;
    grafica.update("none");
    return;
  }
  grafica = new Chart($("grafica"), {
    type: "line",
    data: {
      labels: etiquetas,
      datasets: [
        { label: "Temperatura (°C)", data: temps, borderColor: "#d9480f", backgroundColor: "#d9480f", yAxisID: "yTemp", pointRadius: 0, borderWidth: 2, tension: 0.25 },
        { label: "Humedad (%)", data: hums, borderColor: "#1971c2", backgroundColor: "#1971c2", yAxisID: "yHum", pointRadius: 0, borderWidth: 2, tension: 0.25 },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      scales: {
        x: { ticks: { maxTicksLimit: 8, autoSkip: true } },
        yTemp: { position: "left", title: { display: true, text: "°C" } },
        yHum: { position: "right", min: 0, max: 100, title: { display: true, text: "%" }, grid: { drawOnChartArea: false } },
      },
    },
  });
}

// ------------------------------------------------------------ configuración
async function cargarConfig() {
  const c = await obtenerJSON("/api/configuracion");
  const f = $("form-config");
  for (const [k, v] of Object.entries(c)) if (f.elements[k]) f.elements[k].value = v;
}

async function guardarConfig(ev) {
  ev.preventDefault();
  const datos = Object.fromEntries(new FormData(ev.target));
  const msg = $("msg-config");
  try {
    await obtenerJSON("/api/configuracion", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(datos),
    });
    msg.textContent = "Configuración guardada";
    msg.className = "mensaje ok";
    cargarActual();
  } catch (e) {
    msg.textContent = e.message;
    msg.className = "mensaje error";
  }
}

// ------------------------------------------------------------------ alertas
async function cargarAlertas() {
  const alertas = await obtenerJSON("/api/alertas?limite=20");
  const ul = $("lista-alertas");
  ul.innerHTML = "";
  if (alertas.length === 0) {
    ul.innerHTML = '<li class="vacio">Sin alertas</li>';
    return;
  }
  for (const a of alertas) {
    const li = document.createElement("li");
    const t = document.createElement("time");
    t.textContent = fmtFecha(a.fecha_hora);
    li.append(t, a.mensaje);
    ul.append(li);
  }
}

// ------------------------------------------------------------------- inicio
function refrescar() {
  cargarActual();
  cargarAlertas();
  if (!filtroActivo) cargarHistorial();
}

document.addEventListener("DOMContentLoaded", () => {
  $("form-filtro").addEventListener("submit", (ev) => {
    ev.preventDefault();
    filtroActivo = Boolean($("desde").value || $("hasta").value);
    cargarHistorial();
  });
  $("btn-24h").addEventListener("click", () => {
    $("desde").value = "";
    $("hasta").value = "";
    filtroActivo = false;
    cargarHistorial();
  });
  $("form-config").addEventListener("submit", guardarConfig);

  cargarConfig();
  refrescar();
  setInterval(refrescar, REFRESCO_MS);
});
