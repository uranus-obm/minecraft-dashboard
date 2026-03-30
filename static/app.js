const statusBadge = document.getElementById("status-badge");
const pidEl = document.getElementById("server-pid");
const logsEl = document.getElementById("logs");
const messageEl = document.getElementById("message");

function setMessage(text, isError = false) {
  messageEl.textContent = text;
  messageEl.style.color = isError ? "#fca5a5" : "#93c5fd";
}

async function refreshStatus() {
  const res = await fetch("/api/status");
  const data = await res.json();

  statusBadge.textContent = data.running ? "Online" : "Offline";
  statusBadge.classList.toggle("online", data.running);
  statusBadge.classList.toggle("offline", !data.running);
  pidEl.textContent = data.pid ?? "-";
}

async function refreshLogs() {
  const res = await fetch("/api/logs?lines=150");
  const data = await res.json();
  logsEl.textContent = data.logs;
}

async function callAction(path) {
  setMessage("Working...");
  try {
    const res = await fetch(path, { method: "POST" });
    const data = await res.json();
    setMessage(data.message, !data.ok);
    await refreshStatus();
    await refreshLogs();
  } catch (err) {
    setMessage(`Request failed: ${err}`, true);
  }
}

document.getElementById("start-btn").addEventListener("click", () => callAction("/api/start"));
document.getElementById("stop-btn").addEventListener("click", () => callAction("/api/stop"));
document.getElementById("restart-btn").addEventListener("click", () => callAction("/api/restart"));
document.getElementById("refresh-btn").addEventListener("click", async () => {
  await refreshStatus();
  await refreshLogs();
  setMessage("Refreshed.");
});

async function init() {
  try {
    await refreshStatus();
    await refreshLogs();
    setInterval(async () => {
      await refreshStatus();
      await refreshLogs();
    }, 5000);
  } catch (err) {
    setMessage(`Failed to load dashboard: ${err}`, true);
  }
}

init();
