"""
evaluate.py — benchmark BehaviorSentinel against the approaches it replaces.

    cd backend && python evaluate.py          # writes ../docs/EVALUATION_RESULTS.md

Answers the panel question "how is your project different from existing models?"
with numbers, on labelled data, comparing:

  A. Static SIEM rules     — global thresholds (what most SOCs run today)
  B. Global z-score         — one statistical baseline for the whole company
  C. Isolation Forest (raw) — off-the-shelf anomaly detection on raw counts
  D. IF on personal deviations          (BehaviorSentinel, single model)
  E. Autoencoder on personal deviations (BehaviorSentinel, single model)
  F. IF + AE ensemble on personal deviations (BehaviorSentinel, full)

Two datasets (both synthetic, both with ground-truth insider labels):
  1. "obvious"  — the project's demo dataset (50 users, 3 insiders, loud exfiltration)
  2. "subtle"   — 120 users with very different normal workloads; 6 insiders are
                  LOW-volume employees who double/triple their OWN behaviour —
                  still below company-wide thresholds that heavy users exceed daily.
                  This is the realistic "intern quietly stealing" case.

Nothing here touches the app's DB, models or data files.
"""

import os
import sys
import warnings
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

from sklearn.ensemble import IsolationForest
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

from ingest import compute_deviation_features, FEATURES
from detector import DEV_FEATURES, build_autoencoder, _minmax

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_MD = os.path.join(BASE, "..", "docs", "EVALUATION_RESULTS.md")
LAST_N = 10  # user score = max over last 10 days (same as detector.py)


# ── Datasets ──────────────────────────────────────────────────────────────────

def dataset_obvious():
    sys.path.insert(0, os.path.join(BASE, "data"))
    import synthetic_logs as sl
    np.random.seed(42)
    df = sl.generate_logs()
    labels = {f"U{i:03d}": int(i in sl.MALICIOUS_INDICES) for i in range(sl.N_USERS)}
    return df, labels, sl.ANOMALY_START_DAY


def dataset_subtle(n_users=120, n_days=60, n_insiders=6, seed=7):
    rng = np.random.RandomState(seed)
    start = n_days - 10
    # heterogeneous workloads: light users (interns) … heavy users (data engineers)
    scale = rng.lognormal(mean=0.0, sigma=0.7, size=n_users)
    light = np.argsort(scale)[: n_users // 3]
    insiders = set(rng.choice(light, n_insiders, replace=False).tolist())
    rows = []
    for u in range(n_users):
        s = scale[u]
        mu_files, mu_mb = 20 * s, 40 * s
        mu_login, p_ah = rng.uniform(8, 10.5), rng.uniform(0.02, 0.10)
        mu_email = 5 * s
        for d in range(1, n_days + 1):
            bad = u in insiders and d > start
            files = rng.normal(mu_files * (2.2 if bad else 1), mu_files * 0.25)
            mb = rng.normal(mu_mb * (3.0 if bad else 1), mu_mb * 0.3)
            rows.append({
                "user_id": f"S{u:03d}", "day": d,
                "login_hour": int(np.clip(rng.normal(mu_login + (2.5 if bad else 0), 1.0), 0, 23)),
                "files_accessed": int(max(files, 0)),
                "data_transfer_mb": round(max(mb, 0), 2),
                "failed_logins": int(rng.binomial(5, 0.06)),
                "after_hours_access": int(rng.random() < (0.45 if bad else p_ah)),
                "usb_events": int(rng.poisson(0.6 if bad else 0.08)),
                "email_recipients_count": int(max(rng.normal(mu_email * (1.6 if bad else 1), mu_email * 0.3), 0)),
            })
    labels = {f"S{u:03d}": int(u in insiders) for u in range(n_users)}
    return pd.DataFrame(rows), labels, start


# ── Methods (each returns a per-row anomaly score) ────────────────────────────

def m_rules(df, _fm):
    """Typical SIEM correlation rules with company-wide thresholds."""
    hits = (
        (df["data_transfer_mb"] > 200).astype(int)
        + (df["files_accessed"] > 100).astype(int)
        + (df["failed_logins"] >= 4).astype(int)
        + (df["usb_events"] >= 2).astype(int)
        + (df["email_recipients_count"] > 40).astype(int)
    )
    return hits.values.astype(float)


def m_global_z(df, _fm):
    X = df[FEATURES].values.astype(float)
    z = np.abs((X - X.mean(0)) / (X.std(0) + 1e-6))
    return z.sum(1)


def _if(X, seed=42):
    m = IsolationForest(n_estimators=200, contamination=0.06, random_state=seed, n_jobs=-1).fit(X)
    return _minmax(-m.score_samples(X))


def _ae(X, seed=42):
    import tensorflow as tf
    tf.keras.utils.set_random_seed(seed)
    ae = build_autoencoder(X.shape[1])
    ae.fit(X, X, epochs=50, batch_size=64, validation_split=0.1, verbose=0)
    return _minmax(np.mean((X - ae.predict(X, verbose=0)) ** 2, axis=1))


def m_if_raw(df, _fm):
    return _if(StandardScaler().fit_transform(df[FEATURES].values.astype(float)))


def _dev(fm):
    return StandardScaler().fit_transform(fm[DEV_FEATURES].fillna(0).values.astype(float))


def m_if_dev(_df, fm):  return _if(_dev(fm))
def m_ae_dev(_df, fm):  return _ae(_dev(fm))
def m_ensemble(_df, fm):
    X = _dev(fm)
    return 0.5 * _if(X) + 0.5 * _ae(X)


METHODS = [
    ("A. Static SIEM rules (global thresholds)", m_rules),
    ("B. Global z-score (company-wide baseline)", m_global_z),
    ("C. Isolation Forest on raw counts", m_if_raw),
    ("D. Isolation Forest on personal deviations", m_if_dev),
    ("E. Autoencoder on personal deviations", m_ae_dev),
    ("F. BehaviorSentinel ensemble (D + E)", m_ensemble),
]


# ── Metrics ───────────────────────────────────────────────────────────────────

def user_scores(frame, row_scores):
    t = pd.DataFrame({"user_id": frame["user_id"].values, "day": frame["day"].values, "s": row_scores})
    t = t.sort_values(["user_id", "day"])
    return t.groupby("user_id")["s"].apply(lambda s: s.tail(LAST_N).max())


def evaluate(df, labels, start):
    df = df.sort_values(["user_id", "day"]).reset_index(drop=True)
    fm = compute_deviation_features(df)          # sorted by user_id, day too
    y_day = np.array([labels[u] and d > start for u, d in zip(fm["user_id"], fm["day"])], dtype=int)
    k = sum(labels.values())
    out = []
    for name, fn in METHODS:
        frame = fm if fn in (m_if_dev, m_ae_dev, m_ensemble) else df
        rs = fn(df, fm)
        us = user_scores(frame, rs)
        y = np.array([labels[u] for u in us.index])
        order = np.argsort(-us.values, kind="stable")
        prec_k = y[order[:k]].sum() / k
        # false positives you must review before every insider is caught
        last_tp = max(np.where(y[order] == 1)[0]) + 1
        fp_full = int(last_tp - k)
        out.append({
            "Method": name,
            "User ROC-AUC": round(roc_auc_score(y, us.values), 3),
            f"Precision@{k}": round(prec_k, 2),
            "False positives to catch all insiders": fp_full,
            "Day-level ROC-AUC": round(roc_auc_score(y_day, rs), 3),
        })
        print(f"  {name:45} AUC={out[-1]['User ROC-AUC']}  P@{k}={prec_k:.2f}  FP@100%recall={fp_full}")
    return pd.DataFrame(out), len(labels), k


def to_md(df):
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(lines)


if __name__ == "__main__":
    sections = []
    for title, ds, blurb in [
        ("Dataset 1 — demo data (loud exfiltration)", dataset_obvious,
         "50 users × 60 days, 3 insiders who spike every indicator in the last 10 days. "
         "Most methods handle this; it is the easy case."),
        ("Dataset 2 — subtle insiders with heterogeneous workloads", dataset_subtle,
         "120 users × 60 days. Normal workloads differ ~10× between light and heavy users. "
         "6 insiders are light users who roughly double/triple their *own* files, MB and e-mail "
         "and shift to later hours — often still below what heavy users do on a normal day."),
    ]:
        print(f"\n{title}")
        res, n_users, k = evaluate(*ds())
        sections.append(f"## {title}\n\n{blurb}\n\n{n_users} users, {k} insiders. "
                        f"User score = max of the last {LAST_N} daily scores.\n\n{to_md(res)}\n")

    md = f"""# BehaviorSentinel — Evaluation Results

Generated by `backend/evaluate.py` (re-run any time: `cd backend && python evaluate.py`).

**How to read this**
- **User ROC-AUC** — probability an insider is ranked above a normal employee (1.0 = perfect, 0.5 = random).
- **Precision@k** — of the top-k users the analyst looks at (k = number of insiders), how many are insiders.
- **False positives to catch all insiders** — innocent employees an analyst must review, walking down the
  ranked list, before the last insider is found. This is the SOC workload metric.
- **Day-level ROC-AUC** — same as AUC but per user-day (did we flag the right *days*).

{chr(10).join(sections)}
## Honest caveats

- Both datasets are **synthetic**. Real insider data (e.g. CMU CERT r4.2) is the recommended next step;
  the pipeline accepts any daily-aggregate log with the same 7 columns.
- Dataset 2 was designed to test the core claim — *personal* baselines beat *global* ones when workloads
  differ. It is a controlled experiment, not proof of field performance.
- Autoencoder results vary slightly between runs/hardware (seeded, but TensorFlow is not bit-reproducible on all CPUs).
"""
    os.makedirs(os.path.dirname(OUT_MD), exist_ok=True)
    with open(OUT_MD, "w") as f:
        f.write(md)
    print(f"\nWrote {os.path.relpath(OUT_MD, BASE)}")
