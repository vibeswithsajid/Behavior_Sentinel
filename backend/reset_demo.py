"""
reset_demo.py — restore a clean, reproducible demo state.

    cd backend && python reset_demo.py

Regenerates the deterministic synthetic dataset (50 users × 60 days, 3 planted
insiders: U003, U017, U031), deletes the SQLite DB, feature matrix, scores and
trained models. The next `uvicorn main:app` start re-seeds the 4 demo accounts,
their 45-day history and login baselines, retrains both models and rebuilds alerts.
Stop the backend before running this.
"""

import os
import runpy

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
MODELS = os.path.join(BASE, "models")

for path in [
    os.path.join(DATA, "behaviorsentinel.db"),
    os.path.join(DATA, "behaviorsentinel.db-wal"),
    os.path.join(DATA, "behaviorsentinel.db-shm"),
    os.path.join(DATA, "feature_matrix.csv"),
    os.path.join(DATA, "risk_scores.csv"),
    os.path.join(DATA, "daily_risk.csv"),
    os.path.join(MODELS, "isolation_forest.pkl"),
    os.path.join(MODELS, "autoencoder.keras"),
    os.path.join(MODELS, "scaler.pkl"),
]:
    if os.path.exists(path):
        os.remove(path)
        print(f"  removed {os.path.relpath(path, BASE)}")

# Regenerates data/logs.csv and data/users_meta.csv (seeded RNG → identical every time)
runpy.run_path(os.path.join(DATA, "synthetic_logs.py"), run_name="__main__")
print("\n✅ Demo state reset. Start the backend: uvicorn main:app --port 8000 --no-proxy-headers")
