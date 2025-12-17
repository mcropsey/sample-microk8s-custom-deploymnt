import os
import socket
import time
import hashlib
from flask import Flask

try:
    import psutil
except ImportError:
    psutil = None

APP_START = time.time()
app = Flask(__name__)

def stable_bg_color(seed: str) -> str:
    h = hashlib.sha256(seed.encode()).digest()
    return "#{:02x}{:02x}{:02x}".format(h[0], h[1], h[2])

def fmt_bytes(n):
    for unit in ["B", "KiB", "MiB", "GiB"]:
        if n < 1024:
            return f"{n:.2f} {unit}"
        n /= 1024
    return f"{n:.2f} TiB"

@app.route("/")
def index():
    hostname = socket.gethostname()
    bg = stable_bg_color(hostname)

    pod_name = os.getenv("POD_NAME", "")
    pod_ip = os.getenv("POD_IP", "")
    node_name = os.getenv("NODE_NAME", "")

    stats = {}
    if psutil:
        stats["CPU Cores"] = psutil.cpu_count()
        stats["CPU Usage"] = f"{psutil.cpu_percent(interval=0.2)}%"
        vm = psutil.virtual_memory()
        stats["Memory Used"] = fmt_bytes(vm.used)
        stats["Memory Total"] = fmt_bytes(vm.total)
        du = psutil.disk_usage("/")
        stats["Disk Used"] = fmt_bytes(du.used)
        stats["Disk Total"] = fmt_bytes(du.total)

    uptime = int(time.time() - APP_START)

    return f"""
    <html>
    <head>
        <title>Host Stats</title>
        <style>
            body {{
                background: {bg};
                font-family: Arial, sans-serif;
            }}
            .card {{
                background: rgba(255,255,255,0.9);
                padding: 20px;
                margin: 40px auto;
                max-width: 800px;
                border-radius: 12px;
            }}
            table {{ width: 100%; }}
            td {{ padding: 6px; }}
        </style>
    </head>
    <body>
        <div class="card">
            <h1>Host Stats Web App</h1>
            <p><b>Hostname:</b> {hostname}</p>
            <p><b>Pod:</b> {pod_name}</p>
            <p><b>Pod IP:</b> {pod_ip}</p>
            <p><b>Node:</b> {node_name}</p>
            <p><b>Uptime:</b> {uptime}s</p>

            <h2>Stats</h2>
            <table>
                {''.join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k,v in stats.items())}
            </table>
        </div>
    </body>
    </html>
    """

@app.route("/healthz")
def healthz():
    return {"ok": True}
