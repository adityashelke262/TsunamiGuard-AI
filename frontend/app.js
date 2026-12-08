const API_URL = "http://127.0.0.1:8000/api/v1/sensors/dashboard/overview";
const byId = (id) => document.getElementById(id);

function formatNumber(value, digits = 2) {
  return Number.isFinite(value) ? Number(value).toFixed(digits) : "--";
}

function setStatus(label, healthy = false) {
  const status = byId("monitoring-status");
  status.classList.toggle("healthy", healthy);
  status.innerHTML = "<i></i> ";
  status.append(label);
}

function updateDashboard(payload) {
  const reading = payload.latest_reading;
  const prediction = payload.latest_prediction;

  if (!reading) {
    setStatus("Awaiting sensor data");
    byId("sensor-status").textContent = "No readings received";
    return;
  }

  setStatus(payload.monitoring_status.replaceAll("_", " "), payload.monitoring_status === "OPERATIONAL");
  byId("device-id").textContent = reading.device_id;
  byId("sensor-status").textContent = `Quality: ${reading.quality_status}`;
  byId("last-update").textContent = new Date(reading.measured_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", timeZoneName: "short" });
  byId("pressure-value").textContent = formatNumber(reading.pressure_hpa, 1);
  byId("water-value").textContent = formatNumber(reading.water_level_cm, 1);
  byId("acceleration-value").textContent = formatNumber(reading.acceleration_rms, 3);

  if (prediction) {
    byId("prediction-value").textContent = prediction.predicted_class.replaceAll("_", " ");
    byId("prediction-copy").textContent = `Model: ${prediction.model_version || "unversioned"}. This experimental result is informational only.`;
  } else {
    byId("prediction-value").textContent = "No prediction available";
    byId("prediction-copy").textContent = "The latest packet did not produce a prediction. A complete, quality-approved feature window and some reading history are required.";
  }
}

async function loadDashboard() {
  try {
    const response = await fetch(API_URL);
    if (!response.ok) throw new Error("Dashboard API unavailable");
    updateDashboard(await response.json());
  } catch {
    setStatus("Backend offline");
    byId("sensor-status").textContent = "Start the FastAPI backend to connect";
  }
}

document.querySelector(".menu-button").addEventListener("click", () => {
  document.querySelector("nav").classList.toggle("open");
});

loadDashboard();
setInterval(loadDashboard, 15000);
