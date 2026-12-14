# BehaviorSentinel: Complete Project Guide

This guide covers the whole project: what it is, how it works, how to run it, how each part fits together, and how it was evaluated.
For a short overview see the [README](../README.md). For the panel Q&A and demo script see [PANEL_QA.md](PANEL_QA.md).

**Repository:** https://github.com/vibeswithsajid/Behavior_Sentinel

---

## Fresh install (copy and paste)

Needs **git**, **Python 3.10 or newer** (a version TensorFlow supports; tested on 3.13) and **Node.js 18+**. You will run three apps, each in its own terminal window. Pick the steps for your system:

- [macOS / Linux](#macos--linux)
- [Windows (PowerShell)](#windows-powershell)
- [Windows (Command Prompt)](#windows-command-prompt)

The keys below are demo values. For anything real, generate one with `python -c "import secrets; print(secrets.token_hex(32))"` (works on every system) and use the same `TELEMETRY_API_KEY` in terminals 1 and 3.

### macOS / Linux

**Terminal 1: download the code and start the backend**

```bash
git clone https://github.com/vibeswithsajid/Behavior_Sentinel.git
cd Behavior_Sentinel/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export TELEMETRY_API_KEY="demo-telemetry-key-change-me"
export BS_SECRET_KEY="demo-jwt-secret-change-me"
uvicorn main:app --host 127.0.0.1 --port 8000 --no-proxy-headers
```

Wait for the startup log to finish (20 to 40 seconds on the first run while the models train).

**Terminal 2: SOC dashboard**

```bash
cd Behavior_Sentinel/frontend
npm install
npm run dev
```

**Terminal 3: mock company portal**

```bash
cd Behavior_Sentinel/mock_company
npm install
export TELEMETRY_API_KEY="demo-telemetry-key-change-me"
npm run dev
```

### Windows (PowerShell)

**One-time setup**

1. Install **Git**: https://git-scm.com/download/win
2. Install **Python** 3.10 or newer: https://www.python.org/downloads/windows/ and tick **"Add python.exe to PATH"** in the installer.
3. Install **Node.js** LTS: https://nodejs.org
4. Open **PowerShell** and allow local scripts. Without this, PowerShell blocks `npm` and the virtual-environment activation script:
   ```powershell
   Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
   ```
5. Optional but recommended: turn on long file paths, because TensorFlow's install can fail without them. Run PowerShell **as Administrator** once:
   ```powershell
   New-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" -Name "LongPathsEnabled" -Value 1 -PropertyType DWORD -Force
   ```

**Terminal 1: download the code and start the backend**

```powershell
git clone https://github.com/vibeswithsajid/Behavior_Sentinel.git
cd Behavior_Sentinel\backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:PYTHONUTF8 = "1"
$env:TELEMETRY_API_KEY = "demo-telemetry-key-change-me"
$env:BS_SECRET_KEY = "demo-jwt-secret-change-me"
uvicorn main:app --host 127.0.0.1 --port 8000 --no-proxy-headers
```

`PYTHONUTF8=1` stops older Windows consoles from crashing on the emoji in the backend's log messages. If `py` is not found, use `python` instead.

**Terminal 2: SOC dashboard** (open a new PowerShell window)

```powershell
cd Behavior_Sentinel\frontend
npm install
npm run dev
```

**Terminal 3: mock company portal** (open a new PowerShell window)

```powershell
cd Behavior_Sentinel\mock_company
npm install
$env:TELEMETRY_API_KEY = "demo-telemetry-key-change-me"
npm run dev
```

Environment variables set with `$env:` last only for that window. Set them again whenever you open a new terminal.

### Windows (Command Prompt)

Same one-time setup as PowerShell (step 4 is not needed in Command Prompt).

**Terminal 1**

```bat
git clone https://github.com/vibeswithsajid/Behavior_Sentinel.git
cd Behavior_Sentinel\backend
py -m venv .venv
.venv\Scripts\activate.bat
pip install -r requirements.txt
set PYTHONUTF8=1
set TELEMETRY_API_KEY=demo-telemetry-key-change-me
set BS_SECRET_KEY=demo-jwt-secret-change-me
uvicorn main:app --host 127.0.0.1 --port 8000 --no-proxy-headers
```

**Terminal 2**

```bat
cd Behavior_Sentinel\frontend
npm install
npm run dev
```

**Terminal 3**

```bat
cd Behavior_Sentinel\mock_company
npm install
set TELEMETRY_API_KEY=demo-telemetry-key-change-me
npm run dev
```

In Command Prompt, do not put quotes or spaces around the value after `set`.

### Open the apps

- SOC dashboard: http://localhost:5173 (sign in as `manager` / `manager123`)
- Apex Global portal: http://localhost:3000
- API docs: http://localhost:8000/docs

To stop an app, press `Ctrl + C` in its terminal. To start again later, skip `git clone` and `npm install`. Go into `backend`, activate the virtual environment again, set the variables, and run `uvicorn`.

**Handing this to an AI assistant:** give it the repository link and this sentence: *"Clone https://github.com/vibeswithsajid/Behavior_Sentinel, read `docs/PROJECT_GUIDE.md`, and follow its Fresh install section to run all three apps."*

---

## Contents

1. [What BehaviorSentinel is](#1-what-behaviorsentinel-is)
2. [The problem it solves](#2-the-problem-it-solves)
3. [System architecture](#3-system-architecture)
4. [Repository layout](#4-repository-layout)
5. [Running the project](#5-running-the-project)
6. [Data: what is measured](#6-data-what-is-measured)
7. [The detection pipeline](#7-the-detection-pipeline)
8. [Real-time telemetry scoring](#8-real-time-telemetry-scoring)
9. [Network and login context](#9-network-and-login-context)
10. [Explainability (SHAP)](#10-explainability-shap)
11. [Risk scores, severity and alerts](#11-risk-scores-severity-and-alerts)
12. [Users, roles and access control](#12-users-roles-and-access-control)
13. [Backend API reference](#13-backend-api-reference)
14. [Database schema](#14-database-schema)
15. [SOC dashboard (frontend)](#15-soc-dashboard-frontend)
16. [Mock enterprise portal (Apex Global)](#16-mock-enterprise-portal-apex-global)
17. [Evaluation results](#17-evaluation-results)
18. [Security settings](#18-security-settings)
19. [Demo walkthrough](#19-demo-walkthrough)
20. [Troubleshooting](#20-troubleshooting)
21. [Limitations and future work](#21-limitations-and-future-work)
22. [Glossary](#22-glossary)

---

## 1. What BehaviorSentinel is

BehaviorSentinel is an **AI-driven insider threat detection system**. It watches how each employee normally works, learns a personal baseline, and raises an alert when someone's behaviour moves far away from their own normal pattern. Examples include downloading far more data than usual, logging in at 2 a.m., plugging in USB drives, or failing many logins.

Key ideas:

- **Personal baselines, not global rules.** Each person is compared with their own previous 30 days, not with a company-wide threshold.
- **Unsupervised machine learning.** No labelled "insider" data is needed. Two models, an **Isolation Forest** and an **Autoencoder**, work as an ensemble.
- **Explainable alerts.** Every alert says *why*, using SHAP feature attribution turned into plain English ("accessed 4.2× more files than their 30-day average").
- **Network context.** VPN, Tor, a new country, a new device and impossible travel are scored as well and combined with the behaviour score.
- **Real-time.** A client company streams events to BehaviorSentinel over a webhook, and each event is scored as it arrives.

## 2. The problem it solves

Insider threats come from people who already have legitimate access: an employee taking data before leaving, a compromised account, or a careless user. Traditional SIEM rules ("alert if > 200 MB downloaded") fail in two ways:

1. **False positives:** heavy users (engineers, data teams) cross global thresholds every day.
2. **False negatives:** light users can triple their own activity and still stay under the global line.

BehaviorSentinel judges each person against **their own** history, so both problems shrink. The evaluation in [section 17](#17-evaluation-results) measures this.

## 3. System architecture

The demo runs as **two separate entities** to show a realistic SaaS setup:

```
┌──────────────────────────────────────────────┐
│ ENTITY 1: CLIENT ENTERPRISE (mock_company)   │
│ "Apex Global Technologies" intranet          │
│ http://localhost:3000                        │
│ • Document vault, threat scenario playground │
│ • Embedded telemetry agent                   │
└──────────────────────┬───────────────────────┘
                       │ POST /api/telemetry/event
                       │ (X-API-Key header, events + IP + device)
                       ▼
┌──────────────────────────────────────────────┐
│ ENTITY 2: BEHAVIORSENTINEL (security SaaS)   │
│ Backend API: http://localhost:8000 (FastAPI) │
│ SOC dashboard: http://localhost:5173 (React) │
│ • Telemetry ingestion and real-time scoring  │
│ • Personal 30-day baselines                  │
│ • Isolation Forest + Autoencoder ensemble    │
│ • Network context engine                     │
│ • SHAP explanations, alert queue             │
│ • JWT auth with 4 role levels                │
└──────────────────────────────────────────────┘
```

Two ways data enters the system:

| Path | When | What happens |
|---|---|---|
| **Batch** | On startup, or when a manager runs detection | `logs.csv` → deviation features → both models → per-user risk scores → alerts |
| **Real-time** | Every event the client portal sends | Event → deviation vs. that user's baseline → both models → network context → fused score → alert if ≥ 65 |

## 4. Repository layout

```
Behavior_Sentinel/
├── README.md                       Short overview and quick start
├── ARCHITECTURE_AND_TEST_REPORT.md Earlier architecture and test report
├── docs/
│   ├── PROJECT_GUIDE.md            This file
│   ├── PANEL_QA.md                 Panel questions, VPN answer, demo script
│   └── EVALUATION_RESULTS.md       Benchmark tables (generated by evaluate.py)
├── backend/                        FastAPI + ML (Python)
│   ├── main.py                     API app, startup, all routes
│   ├── auth.py                     JWT tokens, password hashing, role checks, demo users
│   ├── database.py                 SQLite schema and queries (WAL mode)
│   ├── ingest.py                   Rolling 30-day z-score deviation features
│   ├── profiler.py                 Per-user baseline and timeline helpers
│   ├── detector.py                 Isolation Forest + Autoencoder training and scoring
│   ├── explainer.py                SHAP attribution → plain-language explanations
│   ├── telemetry.py                Real-time event scoring and live feed
│   ├── network_context.py          IP reputation, novelty, impossible travel
│   ├── activity_logger.py          Records SOC users' own API activity
│   ├── evaluate.py                 Benchmark against 5 baseline methods
│   ├── reset_demo.py               Reset to a clean, reproducible demo state
│   ├── requirements.txt            Python dependencies
│   ├── data/synthetic_logs.py      Deterministic synthetic dataset generator
│   └── models/                     Trained models (generated, not in git)
├── frontend/                       SOC dashboard (React 18 + Vite + Tailwind)
│   └── src/
│       ├── App.jsx                 Routes and role guards
│       ├── api.js                  API client
│       ├── context/AuthContext.jsx Login state and JWT handling
│       ├── pages/                  Dashboard, Alerts, Users, Analytics, etc.
│       └── components/             Charts, alert cards, SHAP view, live feed
└── mock_company/                   Apex Global client portal (React + Vite)
    ├── src/App.jsx                 Vault, scenarios, telemetry agent
    └── vite.config.js              Proxies telemetry and adds the API key server-side
```

Generated files that are **not** stored in git: `backend/data/*.csv`, `backend/data/behaviorsentinel.db` and `backend/models/*.pkl|*.keras`. The backend builds them on first start.

## 5. Running the project

### Requirements

- Python 3.10+ (TensorFlow must support your Python version)
- Node.js 18+ and npm
- About 2 GB of free disk space for TensorFlow

The commands below use macOS/Linux syntax. On Windows, use the PowerShell or Command Prompt versions in [Fresh install](#windows-powershell): `.\.venv\Scripts\Activate.ps1` instead of `source .venv/bin/activate`, `$env:NAME = "value"` (PowerShell) or `set NAME=value` (Command Prompt) instead of `export`, and `py` instead of `python3`.

### Step 1: Backend (port 8000)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export TELEMETRY_API_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export BS_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
uvicorn main:app --host 0.0.0.0 --port 8000 --no-proxy-headers
```

On first start the backend:
1. Generates the synthetic dataset (50 users × 60 days, with planted insiders U003, U017 and U031).
2. Seeds the 4 demo login accounts and their login history.
3. Computes deviation features, trains both models and scores every user (about 20 to 40 seconds).

Interactive API docs: http://localhost:8000/docs

### Step 2: SOC dashboard (port 5173)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and sign in with a demo account ([section 12](#12-users-roles-and-access-control)).

### Step 3: Mock enterprise portal (port 3000)

```bash
cd mock_company
npm install
export TELEMETRY_API_KEY='<same value as the backend>'
npm run dev
```

Open http://localhost:3000. The Vite dev server adds the `X-API-Key` header on the server side, so the key never reaches the browser.

### Reset before a demo

```bash
cd backend
python reset_demo.py     # stop the backend first
uvicorn main:app --host 0.0.0.0 --port 8000 --no-proxy-headers
```

### Run the benchmark

```bash
cd backend && python evaluate.py   # rewrites docs/EVALUATION_RESULTS.md
```

## 6. Data: what is measured

Every user-day is described by **7 behavioural features**:

| Feature | Meaning |
|---|---|
| `login_hour` | Hour of first login |
| `files_accessed` | Number of files opened |
| `data_transfer_mb` | Data moved, in MB |
| `failed_logins` | Failed login attempts |
| `after_hours_access` | 1 if work happened outside 09:00 to 18:00 |
| `usb_events` | USB device events |
| `email_recipients_count` | Number of e-mail recipients |

**Synthetic dataset** (`backend/data/synthetic_logs.py`): 50 users across 8 departments over 60 days, using a fixed random seed so every run produces the same data. Each user has their own normal ranges. Three users (U003, U017, U031, about 6%) behave maliciously in the last 10 days: big data transfers, more files, odd hours, USB use and failed logins.

Any real log source with the same 7 daily columns (for example the CMU CERT r4.2 insider dataset) can replace it.

## 7. The detection pipeline

```
logs.csv
  └─→ ingest.py      30-day rolling z-score deviations per user
       └─→ detector.py   Isolation Forest + Autoencoder → 0–100 score
            └─→ explainer.py  SHAP top-3 features → plain English
                 └─→ database.py   SQLite: risk_scores + alerts
                      └─→ main.py   FastAPI endpoints
```

### 7.1 Feature engineering (`ingest.py`)

For every user and day, each feature becomes a **deviation score**:

```
deviation = (today's value − mean of previous 30 days) / std of previous 30 days
```

- Only days **before** the current day are used, so today cannot hide inside its own baseline.
- **Warm-up:** the first 7 days of a user's history have no reliable baseline and are scored as "no deviation". Earlier versions produced huge fake deviations there.
- A zero standard deviation is replaced with 1 to avoid division by zero.

### 7.2 Models (`detector.py`)

**Isolation Forest** (scikit-learn): 200 trees, contamination 0.06, `random_state=42`. It isolates unusual points with random splits; anomalies need fewer splits.

**Autoencoder** (TensorFlow/Keras): a dense network `7 → 64 → 32 → 16 → 32 → 64 → 7` trained for 50 epochs with batch size 64. It learns to rebuild normal days; a high reconstruction error means the day does not look normal.

Inputs are standardised with a saved scaler (`scaler.pkl`).

### 7.3 Calibration and ensemble

Each model's raw output is **calibrated** on the training distribution:

- the median user-day → 0
- a 1-in-1000 day (99.9th percentile) → 1
- values are clipped to [0, 1]

```
final_score = 100 × (0.5 × IF_calibrated + 0.5 × AE_calibrated)
```

The calibration replaced the original min-max scaling, which gave 100 only to the single most extreme day and pushed real insiders below the alert line.

**User score** = the highest daily score in the user's last 10 days. Per-day fleet risk (mean and peak) is stored for the risk-history chart.

## 8. Real-time telemetry scoring

`telemetry.py` scores single events from the client portal:

1. Load the models, scaler, calibration values and each user's baseline (mean and std per feature) once, then keep them in memory.
2. Read the event details (`hour`, `files_count`, `bytes_mb`, `failed_count`, `usb_events`, `email_recipients`). Missing values default to the user's normal level.
3. Event types set sensible minimums when no values are given: `download` (≥ 25 MB), `failed_login` (≥ 3 failures), `usb_export` (≥ 2 USB events), `mass_exfiltration` (≥ 850 MB, ≥ 80 files, 02:00).
4. Compute the 7 deviations, scale them, and score them with both models using the same calibration as batch mode.
5. Apply guard rails so demo results stay sensible:
   - ≥ 500 MB, or ≥ 8 failed logins after hours → at least **88.5** (critical)
   - ≥ 100 MB, ≥ 2 USB events or ≥ 5 failed logins → at least **72** (high)
   - small, normal, in-hours activity → at most **18.5**
   - the only unusual thing is a late hour → at most **45** (watch list, never an incident alone)
6. Fuse with the network score ([section 9](#9-network-and-login-context)).
7. Store an alert if the final score is ≥ 65 and add the event to the live feed (last 100 events kept in memory).

## 9. Network and login context

`network_context.py` scores *where* and *how* someone connects:

| Signal | Check | Risk added |
|---|---|---|
| IP reputation | Commercial VPN, Tor exit node or cloud proxy (office LAN, corporate VPN and home ISP are trusted) | Tor +45, cloud proxy +30, commercial VPN +25 |
| New country | First session from this country for this user | +20 |
| New device | Device never seen for this user | +10 |
| New IP | First time from this IP (untrusted networks only) | +5 |
| Impossible travel | Speed between two sessions > 900 km/h | +40 |

**Fusion** (probabilistic OR, with both scores as fractions of 1):

```
risk = 1 − (1 − behaviour) × (1 − network)
```

Two moderate signals combine into a strong one, but neither has to be extreme alone.

Design choices:
- The **corporate VPN is trusted**, so remote work is not flagged.
- A **personal VPN alone** only puts someone on the watch list; privacy-minded staff use VPNs.
- **Impossible travel is skipped for anonymiser IPs**, because a VPN exit node's location is fake.
- The IP table is an offline demo table built on documentation-reserved ranges (RFC 5737/1918). In production, `lookup_ip()` would call a commercial feed such as MaxMind, IPinfo or Spur.

Logins to the SOC dashboard are scored the same way and saved in `login_contexts`.

## 10. Explainability (SHAP)

`explainer.py` explains every flagged user:

1. It uses `shap.TreeExplainer` on the Isolation Forest and falls back to `KernelExplainer` if that fails.
2. It picks the **top 3 features** pushing the score up.
3. It compares the user's recent average with their baseline and writes a sentence, for example:
   > "Accessed 4.2× more files than their 30-day average; transferred 310 MB vs. a 14 MB baseline; 6 after-hours sessions in the last 10 days."

The SOC dashboard shows these as a bar chart and as text on each alert card and user profile.

## 11. Risk scores, severity and alerts

| Score | Severity | Action |
|---|---|---|
| ≥ 80 | Critical | Alert |
| 65 – 79.9 | High | Alert |
| 40 – 64.9 | Medium | Watch list, no alert |
| < 40 | Low | Normal |

Alerts appear in the Alert Queue with the score, severity, explanation and source (batch or telemetry). Senior managers and managers can dismiss them.

## 12. Users, roles and access control

Authentication uses **JWT tokens** (python-jose) and **bcrypt** password hashes (passlib). Roles are ordered; a higher role inherits everything below it.

| Level | Role | Username | Password | Person (department) | Can do |
|---|---|---|---|---|---|
| 1 | Intern | `intern01` | `intern123` | Alex Rivera (Engineering) | Own activity and risk score; download own CSV |
| 2 | Junior | `junior01` | `junior123` | Jordan Kim (Finance) | + download team risk-scores CSV |
| 3 | Senior Manager | `senior_mgr` | `senior123` | Morgan Singh (Operations) | + dashboard, all users, alert queue, analytics, settings |
| 4 | Manager | `manager` | `manager123` | Taylor Brooks (Management) | + run detection, aggregate the day, full data ZIP |

These are **demo credentials only**. Change them before any real deployment.

The backend checks roles with `require_role("…")` on each route. The frontend hides pages with `<ProtectedRoute minRole="…">`, but the backend check is the real protection.

## 13. Backend API reference

| Method | Path | Purpose | Access |
|---|---|---|---|
| POST | `/api/login` | Sign in, returns JWT (login is also network-scored) | Public |
| GET | `/api/me` | Current user | Signed in |
| GET | `/api/my-activity` | Own profile and activity history | Intern+ |
| GET | `/api/user/{id}` | Profile, timeline, SHAP explanation, login/network history | Own profile, or Senior Manager+ |
| GET | `/api/users` | All users with risk scores | Senior Manager+ |
| GET | `/api/alerts` | Active alerts with explanations | Senior Manager+ |
| POST | `/api/alerts/{id}/dismiss` | Dismiss an alert | Senior Manager+ |
| GET | `/api/stats` | Dashboard summary numbers | Senior Manager+ |
| GET | `/api/risk-history` | Per-day fleet risk (mean and peak) from the last run | Senior Manager+ |
| GET | `/api/run-detection` | Re-run the full ML pipeline | Manager |
| GET | `/api/admin/aggregate-day` | Turn today's real activity into log rows, then retrain and rescore | Manager |
| GET | `/api/download/my-report` | Own CSV | Intern+ |
| GET | `/api/download/team-report` | Team risk-scores CSV | Junior+ |
| GET | `/api/download/alerts-report` | Alerts CSV | Senior Manager+ |
| GET | `/api/download/full-report` | Full dataset ZIP | Manager |
| POST | `/api/telemetry/event` | Real-time event webhook from client companies | `X-API-Key` |
| GET | `/api/telemetry/live-feed?limit=20` | Recent scored events | Public / SOC |
| GET | `/health` | Health check | Public |

Example telemetry event:

```json
POST /api/telemetry/event
X-API-Key: <TELEMETRY_API_KEY>

{
  "user_id": "U003",
  "action": "download",
  "details": {
    "filename": "Customer_PII_SSN_Master_Database.zip",
    "bytes_mb": 850,
    "files_count": 80,
    "hour": 2,
    "usb_events": 2,
    "ip": "198.51.100.23",
    "device": "MacBook-Pro-U003"
  }
}
```

## 14. Database schema

SQLite in WAL mode at `backend/data/behaviorsentinel.db`:

| Table | Contents |
|---|---|
| `users` | Employee ID, name, department |
| `logs` | One row per user per day with the 7 features |
| `risk_scores` | Latest score per user, with timestamp |
| `alerts` | Score, severity, explanation, dismissed flag, source |
| `auth_users` | Username, bcrypt hash, role |
| `activity_events` | Every authenticated API call made by SOC users (from `activity_logger.py`) |
| `login_contexts` | IP, device, network category, country, city, coordinates, network risk, signals |

`activity_logger.py` also lets the system watch its own users: SOC page views count as file access, downloads as data transfer, and report exports as e-mail recipients. A manager can then turn a day of real activity into a log row with `/api/admin/aggregate-day`.

## 15. SOC dashboard (frontend)

React 18, Vite, Tailwind CSS v3 and Recharts. Dark theme (background `#0f172a`, cards `#1e293b`, accent `#6366f1`; critical, high, medium and low risk use red, red, amber and green).

| Page | Route | Minimum role | Shows |
|---|---|---|---|
| Login | `/login` | — | Sign-in with demo account shortcuts |
| My Activity | `/my-activity`, `/activity` | Intern | Own score, timeline, downloads |
| User Profile | `/user/:userId` | Intern (own) | Timeline chart, SHAP explanation, login/network history |
| Threat Theater | `/threat-theater`, `/simulation` | Intern | Attack scenario visualisation |
| Dashboard | `/dashboard` | Senior Manager | KPIs, risk distribution, live telemetry feed, top risky users |
| Threat Detection | `/threat-detection` | Senior Manager | Run the pipeline and view results |
| Users | `/users` | Senior Manager | All users with scores |
| Alert Queue | `/alerts` | Senior Manager | Active alerts, explanations, dismiss |
| Analytics | `/analytics` | Senior Manager | Fleet risk over time, feature trends |
| Settings | `/settings` | Senior Manager | System settings |

Main components: `LiveTelemetryFeed` (streams scored events), `BehaviourChart`, `SHAPExplanation`, `AlertCard`, `RiskScoreCard`, `DownloadPanel`, `TopBar` and `Sidebar`.

## 16. Mock enterprise portal (Apex Global)

`mock_company/` plays the client company. It has three tabs:

1. **Document vault:** files from harmless (`Sprint_Backlog_Q4.xlsx`) to highly sensitive (`Customer_PII_SSN_Master_Database.zip`, `Production_IAM_Keys_and_Certs.tar.gz`, `Apex_Proprietary_Source_Code_Git.bundle`). Downloading sends a telemetry event.
2. **Threat scenario playground:** one-click attacks.
3. **Custom event:** build any event by hand.

You can switch the signed-in employee, the day/night shift and the network (office LAN, corporate VPN, home ISP, personal VPN in Amsterdam, Tor, mobile in London).

| Scenario | What it sends | Expected result |
|---|---|---|
| Normal routine | 1.4 MB, office hours | Low |
| Rogue intern | 850 MB PII database, USB, night | Critical |
| Credential stuffing | 12 failed logins | Critical |
| Mass directory harvesting | 180 MB crawl | High |
| USB exfiltration | 320 MB, 3 USB events | High |
| Corporate VPN, normal work at 19:00 | 2.1 MB via corporate VPN | Watch (≈45), no alert |
| Personal VPN, normal work | 4.8 MB via Amsterdam VPN | Watch (≈59), no alert |
| VPN exfiltration | 510 MB source code at 01:00 via personal VPN | Critical (≈92) |
| Impossible travel | Office, then London on an unknown iPhone minutes later | High (≈80) |

## 17. Evaluation results

`backend/evaluate.py` compares six methods on two synthetic datasets. Full tables are in [EVALUATION_RESULTS.md](EVALUATION_RESULTS.md).

**Dataset 1, loud insiders** (50 users): every method scores perfectly. This is the easy case.

**Dataset 2, subtle insiders** (120 users with about 10× different workloads; 6 light users quietly doubling or tripling their own activity):

| Method | User ROC-AUC | Precision@6 | Innocent users reviewed before catching all insiders |
|---|---|---|---|
| Static SIEM rules | 0.857 | 0.33 | 50 |
| Global z-score | 0.958 | 0.33 | 9 |
| Isolation Forest on raw counts | 0.972 | 0.67 | 10 |
| Isolation Forest on personal deviations | **1.0** | **1.0** | **0** |
| Autoencoder on personal deviations | 0.958 | 0.67 | 21 |
| **BehaviorSentinel ensemble** | 0.985 | 0.67 | 6 |

Takeaway: **personal baselines beat global ones** when workloads differ. Static rules make analysts review 50 innocent people; the ensemble makes them review 6.

Caveats: both datasets are synthetic, and Autoencoder results vary slightly between machines. Testing on real data such as CMU CERT r4.2 is the next step.

## 18. Security settings

| Variable | Purpose | Default |
|---|---|---|
| `TELEMETRY_API_KEY` | Shared secret for the telemetry webhook, sent as `X-API-Key`. The webhook returns 401 if the key is unset, missing or wrong. | None (webhook disabled) |
| `BS_SECRET_KEY` | JWT signing secret. If unset, a random one is created per process and users must sign in again after a restart. | Random per process |
| `CORS_ALLOWED_ORIGINS` | Comma-separated browser origins allowed to call the API | `http://localhost:5173,http://127.0.0.1:5173` |
| `TRUSTED_PROXIES` | Comma-separated reverse-proxy IPs whose `X-Forwarded-For` is trusted | Empty |

Start Uvicorn with `--no-proxy-headers` so the app sees the real client IP for network scoring.

## 19. Demo walkthrough

1. Run `python reset_demo.py`, then start all three apps.
2. Sign in to the SOC (http://localhost:5173) as `manager` / `manager123`. Show the dashboard: the three planted insiders (U003, U017, U031) are already flagged.
3. Open one alert and walk through the SHAP explanation.
4. In Apex Global (http://localhost:3000), run **Normal routine**: the live feed shows a low score.
5. Run **Corporate VPN** and **Personal VPN** normal work: watch list only, no alert. This answers "what about VPNs?"
6. Run **VPN exfiltration**: a critical alert appears in the SOC within seconds.
7. Run **Impossible travel**: a high alert for likely stolen credentials.
8. Sign in as `intern01`: show that the intern sees only their own data (role-based access).
9. Show the benchmark table from [section 17](#17-evaluation-results).

The panel Q&A in [PANEL_QA.md](PANEL_QA.md) has prepared answers.

## 20. Troubleshooting

| Problem | Fix |
|---|---|
| Telemetry returns 401 | Set the same `TELEMETRY_API_KEY` in the backend and mock_company terminals, then restart both. |
| Signed out after a backend restart | Set `BS_SECRET_KEY` to a fixed value. |
| First start is slow | Expected: TensorFlow loads and both models train (20 to 40 seconds). |
| Scores look odd after editing data | Run `python reset_demo.py` and restart the backend. |
| CORS errors in the browser | Add your origin to `CORS_ALLOWED_ORIGINS`. |
| TensorFlow will not install | Use a Python version TensorFlow supports (check pypi.org/project/tensorflow). |
| Ports already in use | Stop other apps on 8000, 5173 or 3000. |
| Windows: "running scripts is disabled on this system" | Run `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` in PowerShell, or use Command Prompt instead. |
| Windows: `py` or `python` not found | Reinstall Python and tick "Add python.exe to PATH", then open a new terminal. |
| Windows: TensorFlow install fails with a path error | Turn on long paths (see the Windows one-time setup), restart the terminal, and run `pip install -r requirements.txt` again. |
| Windows: `UnicodeEncodeError` in the backend log | Set `$env:PYTHONUTF8 = "1"` (PowerShell) or `set PYTHONUTF8=1` (Command Prompt) before starting `uvicorn`. |
| Windows: telemetry returns 401 | `$env:` and `set` values only last for one window. Set `TELEMETRY_API_KEY` again in both the backend and mock_company windows. |
| Ports in use on Windows | Find the process with `netstat -ano \| findstr :8000`, then stop it with `taskkill /PID <pid> /F`. |

## 21. Limitations and future work

**Current limitations**
- The data is synthetic, and real field performance is not yet proven.
- The IP reputation table is an offline demo; production needs a commercial feed.
- Real-time scoring uses guard-rail thresholds on top of the models so demo results stay stable.
- SQLite and an in-memory live feed suit one server, not a scaled deployment.
- Demo accounts have fixed passwords.

**Next steps**
- Validate on CMU CERT r4.2.
- Add peer-group baselines (compare with similar roles as well as with oneself).
- Add an analyst feedback loop so dismissed alerts tune the model.
- Move to PostgreSQL and a message queue such as Kafka for scale.
- Connect real sources: Microsoft 365 or Google Workspace audit logs, EDR and VPN logs.
- Add more features: printing, cloud uploads, privilege changes.

## 22. Glossary

| Term | Meaning |
|---|---|
| Insider threat | Harm caused by someone with legitimate access |
| Baseline | A person's normal behaviour over the last 30 days |
| Z-score / deviation | How many standard deviations a value is from the baseline |
| Isolation Forest | Tree model that flags points that are easy to isolate |
| Autoencoder | Neural network that rebuilds normal data; a large error means abnormal |
| Ensemble | Combining several models' scores |
| SHAP | Method that shows how much each feature contributed to a prediction |
| SOC | Security Operations Centre, the team that handles alerts |
| SIEM | Security Information and Event Management, a traditional rule-based log tool |
| UEBA | User and Entity Behaviour Analytics, the category this project belongs to |
| Impossible travel | Two sessions too far apart to travel between in the time given |
| JWT | JSON Web Token, a signed login token |
| RBAC | Role-based access control |
