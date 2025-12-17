Below is a single, complete, copy-and-paste Markdown document.
Nothing is split apart.
It is written as documentation first, with all YAML included, and it explains both Deployment and DaemonSet as selectable options, including when and why you would use each.

You can save this as:

host-stats-webapp-microk8s-guide.md

and treat it as a reference + lab guide.

⸻


# Python Host-Stats Web App on MicroK8s (containerd)
## Complete End-to-End Guide with Explanations

This document explains **what each part does and why it exists**, not just *how* to type commands.

By the end, you will understand:
- How a Python app becomes a container
- How Kubernetes gets that container
- How traffic enters the cluster
- Why pods ≠ nodes
- When to use **Deployment vs DaemonSet**
- How to force **1 pod per node**

---

# 1. High-Level Architecture (Mental Model)

Before touching files, understand the flow:

Python App
↓
Container Image (Dockerfile)
↓
Container Registry (Docker Hub or MicroK8s registry)
↓
Kubernetes Controller (Deployment or DaemonSet)
↓
Pods (running containers)
↓
Service (stable networking)
↓
Ingress (external access)
↓
Laptop Browser

Each layer has **one responsibility**.  
Kubernetes works because these responsibilities are *separated*.

---

# 2. Project Layout (Why these folders exist)

host-stats-webapp/
├── app/
│   ├── app.py
│   ├── requirements.txt
│   └── Dockerfile
└── manifests/
├── namespace.yaml
├── service.yaml
├── ingress.yaml
├── deployment.yaml
└── daemonset.yaml

### Why this structure matters

- `app/` → everything needed to **build the container**
- `manifests/` → everything Kubernetes needs to **run the container**

This mirrors real-world Git repositories.

---

# 3. The Python Application (What runs inside the container)

## `app/app.py`

```python
import os
import socket
import time
import hashlib
from flask import Flask

try:
    import psutil
except ImportError:
    psutil = None

app = Flask(__name__)
APP_START = time.time()

def stable_bg_color(seed: str) -> str:
    """
    Generates a deterministic color from a string.
    Same hostname → same color.
    """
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
    node = os.getenv("NODE_NAME", "")
    pod = os.getenv("POD_NAME", "")
    ip = os.getenv("POD_IP", "")

    bg = stable_bg_color(hostname)
    uptime = int(time.time() - APP_START)

    stats = {}
    if psutil:
        stats["CPU Cores"] = psutil.cpu_count()
        stats["CPU Usage"] = f"{psutil.cpu_percent(interval=0.2)}%"
        mem = psutil.virtual_memory()
        stats["Memory Used"] = fmt_bytes(mem.used)
        stats["Memory Total"] = fmt_bytes(mem.total)

    return f"""
    <html>
    <body style="background:{bg}; font-family:Arial;">
      <div style="background:white; padding:20px; margin:40px;">
        <h1>Host Stats Web App</h1>
        <p><b>Hostname:</b> {hostname}</p>
        <p><b>Node:</b> {node}</p>
        <p><b>Pod:</b> {pod}</p>
        <p><b>Pod IP:</b> {ip}</p>
        <p><b>Uptime:</b> {uptime}s</p>
        <h2>Stats</h2>
        <ul>
          {''.join(f"<li>{k}: {v}</li>" for k,v in stats.items())}
        </ul>
      </div>
    </body>
    </html>
    """

@app.route("/healthz")
def healthz():
    return {"ok": True}

Key points
	•	The app does not talk to Kubernetes
	•	Kubernetes injects metadata via environment variables
	•	Background color proves which pod handled the request
	•	/healthz exists only for Kubernetes probes

⸻

4. Python Dependencies (Why requirements.txt exists)

app/requirements.txt

flask==3.0.3
gunicorn==22.0.0
psutil==6.0.0

What this file is
	•	A dependency contract
	•	Ensures builds are reproducible
	•	Prevents “worked yesterday” failures

Why Gunicorn
	•	Flask’s dev server is unsafe
	•	Gunicorn handles:
	•	Signals
	•	Multiple workers
	•	Graceful shutdown (important for Kubernetes)

⸻

5. Container Image Definition (How code becomes portable)

app/Dockerfile

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

RUN useradd -u 10001 appuser
USER 10001

EXPOSE 8080

CMD ["gunicorn", "-b", "0.0.0.0:8080", "app:app"]

Why each step exists
	•	FROM → defines runtime
	•	WORKDIR → consistent execution path
	•	COPY requirements.txt first → Docker layer caching
	•	USER appuser → security best practice
	•	EXPOSE → documentation for humans
	•	CMD → production-grade process manager

⸻

6. How Kubernetes Gets the Image

Kubernetes cannot see your local Docker images.

You must push to a registry:
	•	Docker Hub (public/private)
	•	MicroK8s internal registry (localhost:32000)

Example (Docker Hub):

docker build -t mcropsey/host-stats-webapp:1.0 .
docker push mcropsey/host-stats-webapp:1.0


⸻

7. Kubernetes Namespace (Isolation)

manifests/namespace.yaml

apiVersion: v1
kind: Namespace
metadata:
  name: host-stats

Namespaces:
	•	Group resources
	•	Avoid naming collisions
	•	Enable RBAC later

⸻

8. Service (Stable Networking)

manifests/service.yaml

apiVersion: v1
kind: Service
metadata:
  name: host-stats-webapp
  namespace: host-stats
spec:
  selector:
    app: host-stats-webapp
  ports:
    - port: 80
      targetPort: 8080
  type: ClusterIP

Why Services exist

Pods:
	•	Are ephemeral
	•	Change IPs
	•	Come and go

Services provide:
	•	Stable IP
	•	Load balancing
	•	DNS name

⸻

9. Ingress (External Access)

manifests/ingress.yaml

apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: host-stats-webapp
  namespace: host-stats
spec:
  rules:
    - host: host-stats.local
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: host-stats-webapp
                port:
                  number: 80

Ingress:
	•	Is Kubernetes’ L7 entry point
	•	Routes by hostname/path
	•	Mimics real load balancers

⸻

10. OPTION A — Deployment (Replica-based workload)

manifests/deployment.yaml

apiVersion: apps/v1
kind: Deployment
metadata:
  name: host-stats-webapp
  namespace: host-stats
spec:
  replicas: 2
  selector:
    matchLabels:
      app: host-stats-webapp
  template:
    metadata:
      labels:
        app: host-stats-webapp
    spec:
      containers:
        - name: web
          image: mcropsey/host-stats-webapp:1.0
          ports:
            - containerPort: 8080
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_IP
              valueFrom:
                fieldRef:
                  fieldPath: status.podIP
            - name: NODE_NAME
              valueFrom:
                fieldRef:
                  fieldPath: spec.nodeName

When to use a Deployment
	•	Stateless web apps
	•	APIs
	•	Scale by load
	•	Replica count is explicit

Deployment does not guarantee one pod per node.

⸻

11. OPTION B — DaemonSet (One pod per node)

manifests/daemonset.yaml

apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: host-stats-webapp
  namespace: host-stats
spec:
  selector:
    matchLabels:
      app: host-stats-webapp
  template:
    metadata:
      labels:
        app: host-stats-webapp
    spec:
      containers:
        - name: web
          image: mcropsey/host-stats-webapp:1.0
          ports:
            - containerPort: 8080
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_IP
              valueFrom:
                fieldRef:
                  fieldPath: status.podIP
            - name: NODE_NAME
              valueFrom:
                fieldRef:
                  fieldPath: spec.nodeName

What makes DaemonSet different

Deployment	DaemonSet
Replica-based	Node-based
Manual scaling	Automatic per node
App-centric	Host-centric
Can colocate pods	Guaranteed 1 per node

DaemonSet is exactly what you want for:
	•	Node visibility
	•	Host diagnostics
	•	Per-node agents

⸻

12. Choosing Between Deployment and DaemonSet

Use Deployment when:
	•	You care about throughput
	•	You want autoscaling
	•	Pods ≠ nodes

Use DaemonSet when:
	•	You want exactly one pod per node
	•	You want host-level awareness
	•	Node count defines pod count

⸻

13. Accessing from Your Laptop
	1.	Find node IP:

kubectl get nodes -o wide


	2.	Add to laptop /etc/hosts:

192.168.1.75 host-stats.local


	3.	Open browser:

http://host-stats.local



Ingress → Service → Pod

⸻

14. Final Lock-In Summary
	•	Git stores source
	•	Registries store images
	•	Kubernetes runs desired state
	•	Deployment = replicas
	•	DaemonSet = one per node
	•	Services stabilize pods
	•	Ingress exposes apps

Kubernetes does nothing implicitly — everything is declared.

⸻

15. Next Logical Extensions
	•	TLS with cert-manager
	•	Prometheus metrics
	•	Node selectors & taints
	•	HPA autoscaling
	•	OpenShift Routes
	•	MetalLB LoadBalancers

You now understand Kubernetes at an architectural level, not just commands.

---

If you want, next I can:
- Convert this into a **GitHub repo structure**
- Add **diagrams** (ASCII or PNG)
- Translate this 1-for-1 into **OpenShift**
- Add **security hardening**
- Turn this into an **interview demo**

Just tell me where you want to go next.# sample-microk8s-custom-deploymnt
