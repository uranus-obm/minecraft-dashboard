import os
import shlex
import signal
import subprocess
import time
from pathlib import Path

from flask import Flask, jsonify, render_template, request


app = Flask(__name__)

SERVER_DIR = Path(os.getenv("MC_SERVER_DIR", "/home/sc/minecraft-server")).expanduser()
START_COMMAND = os.getenv(
    "MC_START_COMMAND",
    "java -Xms1G -Xmx2G -jar server.jar nogui",
)
PID_FILE = Path(os.getenv("MC_PID_FILE", str(Path.home() / ".mc-dashboard" / "server.pid")))
LOG_FILE = Path(os.getenv("MC_LOG_FILE", str(Path.home() / ".mc-dashboard" / "server.log")))


def ensure_runtime_paths() -> None:
    PID_FILE.parent.mkdir(parents=True, exist_ok=True)
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)


def read_pid() -> int | None:
    if not PID_FILE.exists():
        return None
    try:
        return int(PID_FILE.read_text().strip())
    except (ValueError, OSError):
        return None


def is_pid_running(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def running_pid() -> int | None:
    pid = read_pid()
    if pid is None:
        return None
    if is_pid_running(pid):
        return pid
    try:
        PID_FILE.unlink(missing_ok=True)
    except OSError:
        pass
    return None


def start_server() -> tuple[bool, str]:
    ensure_runtime_paths()
    if running_pid() is not None:
        return False, "Server is already running."
    if not SERVER_DIR.exists():
        return False, f"Server directory does not exist: {SERVER_DIR}"

    with LOG_FILE.open("a", encoding="utf-8") as log:
        log.write(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] Starting server\n")
        proc = subprocess.Popen(
            shlex.split(START_COMMAND),
            cwd=str(SERVER_DIR),
            stdout=log,
            stderr=log,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    PID_FILE.write_text(str(proc.pid), encoding="utf-8")
    return True, f"Server started with PID {proc.pid}."


def stop_server() -> tuple[bool, str]:
    pid = running_pid()
    if pid is None:
        return False, "Server is not running."
    try:
        os.kill(pid, signal.SIGTERM)
        time.sleep(1)
        if is_pid_running(pid):
            os.kill(pid, signal.SIGKILL)
        PID_FILE.unlink(missing_ok=True)
        return True, f"Server process {pid} stopped."
    except OSError as exc:
        return False, f"Failed to stop server: {exc}"


def read_logs(lines: int = 120) -> str:
    if not LOG_FILE.exists():
        return "No logs yet."
    try:
        content = LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()
        return "\n".join(content[-lines:]) if content else "No logs yet."
    except OSError as exc:
        return f"Failed to read logs: {exc}"


@app.get("/")
def index():
    return render_template(
        "index.html",
        server_dir=str(SERVER_DIR),
        start_command=START_COMMAND,
    )


@app.get("/glass")
def glass():
    return render_template(
        "glass.html",
        server_dir=str(SERVER_DIR),
        start_command=START_COMMAND,
    )


@app.get("/api/status")
def api_status():
    pid = running_pid()
    return jsonify(
        {
            "running": pid is not None,
            "pid": pid,
            "server_dir": str(SERVER_DIR),
            "start_command": START_COMMAND,
            "log_file": str(LOG_FILE),
        }
    )


@app.get("/api/logs")
def api_logs():
    lines = request.args.get("lines", default=120, type=int)
    lines = max(20, min(lines, 1000))
    return jsonify({"logs": read_logs(lines)})


@app.post("/api/start")
def api_start():
    ok, message = start_server()
    return jsonify({"ok": ok, "message": message}), (200 if ok else 400)


@app.post("/api/stop")
def api_stop():
    ok, message = stop_server()
    return jsonify({"ok": ok, "message": message}), (200 if ok else 400)


@app.post("/api/restart")
def api_restart():
    was_running = running_pid() is not None
    if was_running:
        stop_ok, stop_message = stop_server()
        if not stop_ok:
            return jsonify({"ok": False, "message": stop_message}), 400
    ok, message = start_server()
    return jsonify({"ok": ok, "message": message}), (200 if ok else 400)


if __name__ == "__main__":
    ensure_runtime_paths()
    app.run(host="0.0.0.0", port=6767, debug=False)
