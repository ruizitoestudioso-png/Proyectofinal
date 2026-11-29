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

  const c = await obtenerJSON("/api/configuracion");
  const temps = lecturas.map((l) => l.temperatura);
  const hums = lecturas.map((l) => l.humedad);
  const fechas = lecturas.map((l) => l.fecha_hora);
  // Abajo solo la hora; si el rango abarca más de un día, también el día
  const variosDias = fechas.length > 1 && fechas[0].slice(0, 10) !== fechas[fechas.length - 1].slice(0, 10);
  const etiquetas = fechas.map((iso) => fmtEje(iso, variosDias));
  const limite = (valor) => lecturas.map(() => valor);
  const escala = escalaTemperatura(temps, c);

  if (grafica) {
    grafica.$fechas = fechas;
    grafica.data.labels = etiquetas;
    grafica.data.datasets[0].data = temps;
    grafica.data.datasets[1].data = hums;
    grafica.data.datasets[2].data = limite(c.temp_min);
    grafica.data.datasets[3].data = limite(c.temp_max);
    Object.assign(grafica.options.scales.yTemp, escala);
    grafica.update("none");
    return;
  }
  // Líneas punteadas con los límites de temperatura configurados
  const lineaLimite = (texto, datos) => ({
    label: texto, data: datos, borderColor: "rgba(217,72,15,0.45)", borderDash: [6, 4],
    borderWidth: 1, pointRadius: 0, yAxisID: "yTemp", esLimite: true,
  });
  grafica = new Chart($("grafica"), {
    type: "line",
    data: {
      labels: etiquetas,
      datasets: [
        // tension 0: líneas rectas entre lecturas (una curva suavizada inventa picos que el sensor no midió)
        { label: "Temperatura (°C)", data: temps, borderColor: "#d9480f", backgroundColor: "#d9480f", yAxisID: "yTemp", pointRadius: 0, borderWidth: 2, tension: 0 },
        { label: "Humedad (%)", data: hums, borderColor: "#1971c2", backgroundColor: "#1971c2", yAxisID: "yHum", pointRadius: 0, borderWidth: 2, tension: 0 },
        lineaLimite("Temp. mínima permitida", limite(c.temp_min)),
        lineaLimite("Temp. máxima permitida", limite(c.temp_max)),
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { labels: { filter: (item, datos) => !datos.datasets[item.datasetIndex].esLimite } },
        tooltip: {
          filter: (item) => !item.dataset.esLimite,
          callbacks: {
            title: (items) => (items.length ? fmtFecha(grafica.$fechas[items[0].dataIndex]) : ""),
            label: (item) => `${item.dataset.label}: ${Number(item.raw).toFixed(1)}`,
          },
        },
      },
      scales: {
        x: { ticks: { maxTicksLimit: 8, autoSkip: true, maxRotation: 0 } },
        yTemp: Object.assign({ position: "left", title: { display: true, text: "Temperatura (°C)" }, ticks: { stepSize: 5 } }, escala),
        yHum: { position: "right", min: 0, max: 100, title: { display: true, text: "Humedad (%)" }, ticks: { stepSize: 10 }, grid: { drawOnChartArea: false } },
      },
    },
  });
  grafica.$fechas = fechas;
}

// El eje de temperatura siempre muestra los límites configurados y un margen,
// para que una variación de 1 °C (la resolución del DHT11) no parezca un salto enorme
function escalaTemperatura(temps, c) {
  const valores = temps.concat([c.temp_min, c.temp_max]);
  return {
    min: Math.floor((Math.min.apply(null, valores) - 5) / 5) * 5,
    max: Math.ceil((Math.max.apply(null, valores) + 5) / 5) * 5,
  };
}

function fmtEje(iso, conDia) {
  const d = new Date(iso);
  const hora = d.toLocaleTimeString("es-CO", { hour: "2-digit", minute: "2-digit", hour12: false });
  return conDia ? d.toLocaleDateString("es-CO", { day: "2-digit", month: "2-digit" }) + " " + hora : hora;
}

// ------------------------------------------------------------ configuración
async function cargarConfig() {
  const c = await obtenerJSON("/api/configuracion");
  const f = $("form-config");
  for (const [k, v] of Object.entries(c)) if (f.elements[k]) f.elements[k].value = v;
}

async function guardarConfig(ev) {
  ev.preventDefault();
  // Se arma a mano (sin Object.fromEntries) para que funcione también en el
  // Chromium antiguo de la Raspberry
  const datos = {};
  for (const campo of ["temp_min", "temp_max", "hum_min", "hum_max", "intervalo_s"]) {
    datos[campo] = ev.target.elements[campo].value;
  }
  const msg = $("msg-config");
  msg.textContent = "Guardando…";
  msg.className = "mensaje";
  try {
    await obtenerJSON("/api/configuracion", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(datos),
    });
    msg.textContent = "Configuración guardada. La pantalla LCD la aplica en unos segundos.";
    msg.className = "mensaje ok";
    cargarActual();
    cargarHistorial(); // redibuja las líneas de límite con los nuevos umbrales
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
