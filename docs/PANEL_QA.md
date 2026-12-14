# BehaviorSentinel — Panel Q&A and Demo Script

## 1. What the project does (30-second version)

BehaviorSentinel is an **insider-threat detection system**. A client company (our mock "Apex Global"
intranet) streams employee activity events to us. For every employee we learn a **personal 30-day
baseline** (login hour, files accessed, MB transferred, failed logins, after-hours sessions, USB use,
e-mail recipients) and score each day/event by how far it deviates *from that person's own normal*,
using two unsupervised models (**Isolation Forest + Autoencoder**). Every alert comes with a
**SHAP explanation** ("accessed 4.2× more files than their 30-day average…").
Since this revision, every event is also scored on **network/login context** (VPN, Tor, new country,
new device, impossible travel), and the two scores are fused.

```
Apex intranet (3000) ──events + IP + device──▶ BehaviorSentinel API (8000) ──▶ SOC dashboard (5173)
                                                 │  behavioural ensemble (IF + AE, personal baselines)
                                                 │  network context (IP intel, novelty, geo-velocity)
                                                 └─ fused risk → alert + SHAP / driver explanation
```

---

## 2. "What if the person uses a VPN?"

**Short answer:** a VPN hides *where* someone connects from, not *what they do*. Our main model
never relied on location. It scores behaviour (data volume, files, hours, USB, failed logins), and
that still deviates when the insider is on a VPN. On top of that, we now treat the VPN itself as a signal.

**How the network-context engine works** (`backend/network_context.py`):

| Signal | What it checks | Risk added |
|---|---|---|
| IP reputation | Source IP is a commercial VPN / Tor exit / cloud proxy, not office LAN, corporate VPN or a home ISP | Tor +45, cloud proxy +30, commercial VPN +25 |
| New country | First-ever session from this country for this user | +20 |
| New device | Device fingerprint never seen for this user | +10 |
| New IP | First time from this IP (untrusted networks only) | +5 |
| Impossible travel | Distance ÷ time since last session > 900 km/h (faster than a plane) | +40 |

The behavioural score `b` and network score `n` are fused as a **probabilistic OR**:
`risk = 1 − (1 − b)(1 − n)`. Neither signal alone has to be extreme. Two moderate, independent
pieces of evidence combine into a strong one.

**Design decisions to mention:**
1. **Corporate VPN is trusted.** The company's own VPN gateway range is allow-listed, so remote work is
   not flagged. A system that alerts on every VPN login would drown the SOC.
2. **A consumer VPN alone is a watch-list entry, not an incident.** Privacy-conscious employees use VPNs.
3. **No double counting.** Impossible-travel checks are skipped for anonymiser IPs, because a VPN exit node's
   location is fake. That is the classic false positive of geo-velocity rules.

**Measured behaviour** (exact values vary by ±2 between retrains; run the scenarios yourself, see §5):

| Scenario | Behaviour score | Network score | Final | Outcome |
|---|---|---|---|---|
| Normal work from office | ≈18 | 0 | ≈18 | low |
| Remote work 19:00 via **corporate VPN** | 45 (capped: late hour is the only signal) | 0 | 45 | watch, no alert |
| Normal work via **personal VPN** (Amsterdam) | ≈18 | 50 | ≈59 | watch, no alert |
| **510 MB exfiltration via personal VPN** at 01:00 | ≈89 | 30 | **≈92** | **critical alert** |
| Office, then **London on an unknown iPhone** minutes later | ≈18 | 75 | **≈80** | **high alert** (stolen credentials) |

**If the panel pushes further:**
- *"The attacker uses a residential proxy that looks like a home ISP."* Then IP reputation is blind, but
  new-IP / new-country / new-device and impossible-travel still apply. Above all, the behaviour
  (bulk download, USB, odd hours) is unchanged. Network signals are a second layer, not the foundation.
- *"Your IP table is fake."* Correct, it is an offline demo table built on documentation-reserved IP ranges
  (RFC 5737/1918). In production the same `lookup_ip()` interface is backed by a commercial feed such as
  MaxMind GeoIP2 Anonymous-IP, IPinfo Privacy Detection or Spur. Nothing else changes.
- *"What about failed logins / brute force from a VPN?"* Failed logins are a behavioural feature. The
  credential-stuffing scenario scores 88.5 (critical) regardless of network.

---

## 3. "How is this different from existing models?"

| | Static SIEM rules | Commercial UEBA (e.g. Microsoft Sentinel UEBA, Exabeam, Splunk UBA) | Typical academic work on CERT data | **BehaviorSentinel** |
|---|---|---|---|---|
| Baseline | One global threshold ("> 200 MB") | Per-user + peer-group | Usually global or supervised | **Per-user rolling 30-day baseline** |
| Labels needed | No | No | Often yes (supervised classifiers / LSTM) | **No (unsupervised)** |
| Model | Hand-written rules | Proprietary | Single model | **Ensemble: Isolation Forest + Autoencoder** |
| Explanation | Rule name | Partial, proprietary | Usually none | **SHAP feature attribution, in plain language** |
| Network context | Separate rules | Yes | Rarely | **Fused with behaviour (probabilistic OR)** |
| Cost / openness | Expensive SIEM | Enterprise licences | Research code | **Open, runs on a laptop, reproducible** |

**What we do NOT claim:** we do not claim to outperform commercial UEBA products. They use many
more data sources. Our contribution is a transparent, explainable, reproducible implementation of the
same core idea, with measured evidence that personal baselines beat global ones.

**Evidence** (`backend/evaluate.py`, full table in `docs/EVALUATION_RESULTS.md`). On the subtle-insider
dataset (120 employees with ~10× different workloads; 6 light users quietly tripling their own activity):

| Method | User ROC-AUC | False positives an analyst reviews before catching all 6 insiders |
|---|---|---|
| Static SIEM rules | 0.857 | **50** |
| Global z-score | 0.958 | 9 |
| Isolation Forest on raw counts | 0.972 | 10 |
| BehaviorSentinel: Isolation Forest on personal deviations | **1.000** | **0** |
| **BehaviorSentinel ensemble (IF + AE on personal deviations)** | **0.985** | **6** |

Key sentence: *"100 MB is normal for a data engineer and alarming for an intern. Global rules can't
tell the difference, personal baselines can. That cuts analyst workload from 50 false alarms to 6, or to 0 with the personal-baseline Isolation Forest."*

Be upfront: on our original demo data the attacks are loud, and **every** method (rules included)
catches them. That is why we built the harder dataset.

---

## 4. Other questions to expect

| Question | Answer |
|---|---|
| False positives? | Model outputs are calibrated on historical user-days: a typical day ≈ 0, only a 1-in-1000 day reaches 100. A single weak signal (late hour, or a VPN) is capped at "watch" and cannot raise an incident alone. Analysts can dismiss alerts. |
| New employee, no history (cold start)? | Telemetry falls back to a default department-style baseline until enough days exist; the 30-day window fills in a month. Peer-group baselines are future work. |
| Slow, gradual insider ("boiling frog")? | Honest limitation: a rolling baseline slowly absorbs a sustained change. You can see it in the dashboard trend: the peak drops after day 51 as the attack becomes "normal". Fix: freeze the baseline on flagged days / add a long-term baseline. |
| Why unsupervised? | Real insider incidents are rare and unlabeled; supervised models need examples of attacks we haven't seen yet. |
| Why two models? | IF isolates rare points; the AE flags unusual *combinations* of features. Honestly: on the subtle dataset the IF alone is best (AUC 1.0) and the AE is weaker (0.958); the ensemble (0.985) is a hedge, so no single model's blind spot decides alone. Weighting the ensemble by validation performance is future work. |
| Privacy? | We only use activity metadata (counts, times, IP/device), never file contents or e-mail bodies. Role-based access (intern → manager) limits who sees what. |
| Is the data real? | Synthetic, CERT-style, with planted insiders so we can measure accuracy. The pipeline accepts any daily-aggregate log with the same 7 columns; CERT r4.2 is the next step. |

---

## 5. Live demo script (≈ 6 minutes)

**Before the presentation (once):**
Set the same `TELEMETRY_API_KEY` in the backend and mock portal shells. [Quick start](../README.md#quick-start-running-both-entities)

```
cd backend && python reset_demo.py && uvicorn main:app --port 8000 --no-proxy-headers
cd frontend && npm run dev          # SOC  → http://localhost:5173
cd mock_company && npm run dev      # Apex → http://localhost:3000
```

1. **SOC overview** (5173, auto-logged in as manager). Show the *Risk Activity* chart: the red peak at
   day 51 is exactly when the 3 planted insiders start, and the 3 critical alerts in the queue are
   exactly those insiders (U003, U017, U031). That's real model output, not a mock-up.
2. **Threat Detection → U003** opens the profile with its SHAP explanation, 60-day charts and investigation steps.
3. **Apex portal → Threat Vectors**, user *Jordan*:
   - *Remote Work over Corporate VPN* → watch only, **no false alarm**.
   - *Normal Work via Personal VPN* → watch, **no incident**.
   - *Exfiltration Hidden Behind a VPN* → **critical**.
4. Switch user to *Morgan* → *Stolen Credentials · Impossible Travel* → **high alert**.
5. Back in the SOC: the **Live Telemetry Evaluations** panel shows each event with
   `behaviour X · network Y → final` and the drivers. Open Morgan's profile → **Login & Network Context**
   table shows the Bengaluru office sessions and the London iPhone session.
6. **Investigation Queue**: the alerts are there. Click **Run Detection**; the live alerts **stay**
   (batch re-scoring no longer wipes real-time incidents).
7. Close with the evaluation table (§3).

Log in as `intern01 / intern123` to show role-based access: an intern sees only their own activity.
