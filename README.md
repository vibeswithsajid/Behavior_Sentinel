# BehaviorSentinel 🛡️

> **AI-driven insider threat detection** — real-time behavioural profiling, ensemble anomaly detection, and SHAP-explainable analyst alerts.

📘 **Full project guide, including copy-paste install steps for a fresh machine:** [`docs/PROJECT_GUIDE.md`](docs/PROJECT_GUIDE.md)

---

## Architecture & Multi-Entity Model

```
┌────────────────────────────────────────────────────────┐
│ [ENTITY 1] THE CLIENT ENTERPRISE                       │
│ Port: http://localhost:3000                            │
│ "Apex Global Technologies — Enterprise Cloud Intranet" │
├────────────────────────────────────────────────────────┤
│ • Employees: Intern, Junior, Senior Manager, Exec      │
│ • Corporate Document Vault (up to 850 MB databases)    │
│ • Threat Playground (Rogue Exfiltration, Brute-Force)  │
│ • Embedded Sentinel EDR Telemetry Agent v2.4 HUD       │
└───────────────────────────┬────────────────────────────┘
                            │ Real-Time HTTP Telemetry Webhook
                            │ (POST http://localhost:8000/api/telemetry/event)
                            ▼
┌────────────────────────────────────────────────────────┐
│ [ENTITY 2] BEHAVIORSENTINEL (3rd-Party Security SaaS)  │
│ Backend: http://localhost:8000                         │
│ SOC UI:  http://localhost:5173                         │
├────────────────────────────────────────────────────────┤
│ • Telemetry Ingestion Engine (`telemetry.py`)          │
│ • 30-Day Rolling Statistical Baseline Deviation Engine │
│ • Dual-Model Ensemble: Isolation Forest + Autoencoder  │
│ • Real-time Mathematical SHAP Attribution (Tree Expl.) │
│ • SOC Dashboard, Live Telemetry Stream, Alert Queue    │
└────────────────────────────────────────────────────────┘
```

---

## Quick Start (Running Both Entities)

> **On Windows?** The commands below are for macOS/Linux. Use the PowerShell or Command Prompt steps in [`docs/PROJECT_GUIDE.md`](docs/PROJECT_GUIDE.md#windows-powershell).

### 1. Start the BehaviorSentinel Backend (Port 8000)
```bash
cd backend
pip install -r requirements.txt
export TELEMETRY_API_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
uvicorn main:app --host 0.0.0.0 --port 8000 --reload --no-proxy-headers
```
API docs: **http://localhost:8000/docs**

### 2. Start the BehaviorSentinel SOC Dashboard (Port 5173)
```bash
cd frontend
npm install
npm run dev
```
SOC panel: **http://localhost:5173** (Demo Logins: Intern, Junior, Sr. Manager, Manager)

### 3. Start the Mock Enterprise Client Portal (Port 3000)
```bash
cd mock_company
npm install
export TELEMETRY_API_KEY='<same value as the backend>'
npm run dev
```
Client Enterprise Workspace: **http://localhost:3000**

### Backend security settings

| Variable | Behavior |
|---|---|
| `TELEMETRY_API_KEY` | Set a distinct secret for this client integration and configure the same value in both processes. Send it in `X-API-Key`. The webhook returns 401 when the backend key is unset or the header is missing or incorrect. The local mock portal's Vite server attaches the header using its server-side environment. |
| `BS_SECRET_KEY` | Set a persistent random signing secret for JWTs. When unset, the backend logs a warning and generates a process-local secret. Users must sign in again after a restart. Use a shared key across workers. |
| `CORS_ALLOWED_ORIGINS` | Comma-separated list of permitted browser origins. Defaults to `http://localhost:5173,http://127.0.0.1:5173`. |
| `TRUSTED_PROXIES` | Comma-separated list of trusted reverse proxy IP addresses. Defaults to empty. Configure trusted proxies to overwrite incoming `X-Forwarded-For` or append the IP of their actual peer. Start Uvicorn with `--no-proxy-headers` so the application can check the original socket peer. |

---

### Reset to a clean demo state (do this before every presentation)
```bash
cd backend
python reset_demo.py            # stop the backend first
uvicorn main:app --host 0.0.0.0 --port 8000 --no-proxy-headers
```
On first start the backend generates the synthetic dataset (50 users × 60 days, planted insiders U003/U017/U031),
seeds the 4 demo accounts and their login baselines, and trains both models (~20–40 s).

### Benchmark against existing approaches
```bash
cd backend && python evaluate.py   # writes docs/EVALUATION_RESULTS.md
```

📄 **Panel Q&A, VPN answer and demo script:** [`docs/PANEL_QA.md`](docs/PANEL_QA.md)

---

## Network / Login Context (VPN, Tor, impossible travel)

Every telemetry event that carries an `ip` (and optional `device`) is also scored by `backend/network_context.py`:
IP reputation (office / corporate VPN = trusted; commercial VPN, Tor, cloud proxy = anonymiser),
new IP / country / device for that user, and impossible travel (> 900 km/h between sessions).
The network score is fused with the behavioural score as `1 − (1−b)(1−n)`, so a VPN alone is a watch-list
entry while a VPN plus abnormal behaviour is an incident. Logins to the SOC are scored the same way.

---

## 4 Demo User Accounts & Roles

| Role | Username | Password | User Name & Department | Access Scope |
|---|---|---|---|---|
| **Intern** | `intern01` | `intern123` | Alex Rivera (Engineering) | View personal activity & risk score; Download personal CSV |
| **Junior** | `junior01` | `junior123` | Jordan Kim (Finance) | All Intern capabilities + Download Team Risk Scores CSV |
| **Senior Manager** | `senior_mgr` | `senior123` | Morgan Singh (Operations) | Full Dashboard access, user risk overview, active Alert Queue |
| **Manager** | `manager` | `manager123` | Taylor Brooks (Management) | Full administrative access, trigger ML Detection, Full Data ZIP |

---

## Real-Time Telemetry & Core Endpoints

| Method | Path | Description | Access |
|---|---|---|---|
| `POST` | `/api/login` | Authenticate and obtain JWT token | Public |
| `POST` | `/api/telemetry/event` | Real-time webhook ingestion from client enterprises | `X-API-Key` |
| `GET`  | `/api/telemetry/live-feed` | Live telemetry stream ticker | Public / SOC |
| `GET`  | `/api/my-activity` | Personal profile and activity history | All Roles |
| `GET`  | `/api/users` | All users with current risk scores | Senior Manager+ |
| `GET`  | `/api/alerts` | Active threat alerts with SHAP explanations | Senior Manager+ |
| `GET`  | `/api/risk-history` | Real per-day fleet risk (mean / peak) from the last detection run | Senior Manager+ |
| `GET`  | `/api/user/{id}` | Profile, timeline, SHAP explanation and login/network history | Own profile or Senior Manager+ |
| `POST` | `/api/alerts/{id}/dismiss`| Dismiss an alert | Senior Manager+ |
| `GET`  | `/api/run-detection` | Trigger ensemble ML pipeline | Manager only |
| `GET`  | `/api/download/full-report`| Full dataset ZIP archive export | Manager only |

---

## ML Pipeline

```
logs.csv
  └─→ ingest.py          (30-day rolling z-score deviations per user)
       └─→ detector.py   (IsolationForest + Autoencoder ensemble → 0–100 score)
            └─→ explainer.py  (SHAP top-3 features → natural language)
                 └─→ database.py  (SQLite: risk_scores + alerts tables)
                      └─→ main.py  (FastAPI REST endpoints)
```

**Ensemble scoring:**  
`final_score = 0.5 × IF_calibrated + 0.5 × AE_calibrated`, where each model's raw score is calibrated
so the median user-day = 0 and a 1-in-1000 day (p99.9) = 1. Scaled to **0–100**; alerts at **≥ 65**.
The first 7 days of each user's history are a warm-up period (no baseline yet, so no deviation is scored).

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend API | FastAPI + Uvicorn |
| ML Models | scikit-learn (IsolationForest), TensorFlow/Keras (Autoencoder) |
| Explainability | SHAP (TreeExplainer / KernelExplainer fallback) |
| Database | SQLite (WAL mode) |
| Frontend | React 18 + Vite |
| Styling | Tailwind CSS v3 |
| Charts | Recharts |

---

## Design System

| Role | Value |
|------|-------|
| Background | `#0f172a` |
| Card | `#1e293b` |
| Critical risk | `#dc2626` |
| High risk | `#ef4444` |
| Medium risk | `#f59e0b` |
| Low risk | `#22c55e` |
| Accent | `#6366f1` |
