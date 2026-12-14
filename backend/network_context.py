"""
network_context.py
Login / session network-context analysis — answers "what if the attacker uses a VPN?"

Behavioural features (files, MB, USB, after-hours …) describe WHAT a user does.
A VPN hides WHERE they connect from, not what they do — so exfiltration is still
caught by the behavioural ensemble. This module adds the WHERE as extra signals:

  1. IP reputation      — is the source an anonymiser (commercial VPN / Tor / cloud
                           hosting) rather than the office LAN, corporate VPN or a
                           residential ISP?
  2. Novelty            — first time this user is seen from this IP / country / device.
  3. Impossible travel  — two sessions whose distance ÷ time implies > 900 km/h.
  4. Failed-auth burst  — counted by the behavioural model (failed_logins feature).

A corporate VPN is NOT suspicious by itself: we whitelist the company's own VPN
gateway range. Only consumer anonymisers and unexplained context changes add risk.

IP intelligence here is an offline demo table built on RFC 5737 / RFC 1918
documentation ranges. In production this lookup is replaced by a feed such as
MaxMind GeoIP2 Anonymous-IP, IPinfo Privacy Detection or Spur — same interface.
"""

import ipaddress
import math
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import Request

# ── Offline IP intelligence table (demo) ──────────────────────────────────────
# category: office | corp_vpn | residential | commercial_vpn | tor | hosting
IP_INTEL = [
    {"cidr": "10.20.0.0/16",    "category": "office",         "label": "Apex HQ LAN",                 "country": "IN", "city": "Bengaluru", "lat": 12.97, "lon": 77.59},
    {"cidr": "172.16.0.0/12",   "category": "corp_vpn",       "label": "Apex Corporate VPN gateway",  "country": "IN", "city": "Bengaluru", "lat": 12.97, "lon": 77.59},
    {"cidr": "192.0.2.0/25",    "category": "residential",    "label": "Residential ISP (Hyderabad)", "country": "IN", "city": "Hyderabad", "lat": 17.39, "lon": 78.49},
    {"cidr": "192.0.2.128/25",  "category": "residential",    "label": "Residential ISP (Mumbai)",    "country": "IN", "city": "Mumbai",    "lat": 19.08, "lon": 72.88},
    {"cidr": "198.51.100.0/25", "category": "commercial_vpn", "label": "Commercial VPN exit node",    "country": "NL", "city": "Amsterdam", "lat": 52.37, "lon": 4.90},
    {"cidr": "198.51.100.128/25","category": "hosting",       "label": "Cloud hosting / proxy (VPS)", "country": "DE", "city": "Frankfurt", "lat": 50.11, "lon": 8.68},
    {"cidr": "203.0.113.0/24",  "category": "tor",            "label": "Tor exit relay",              "country": "??", "city": "Unknown",   "lat": None,  "lon": None},
    {"cidr": "198.18.0.0/15",   "category": "residential",    "label": "Mobile carrier (London)",     "country": "GB", "city": "London",    "lat": 51.51, "lon": -0.13},
    {"cidr": "127.0.0.0/8",     "category": "office",         "label": "Localhost (dev)",             "country": "IN", "city": "Bengaluru", "lat": 12.97, "lon": 77.59},
]
_NETS = [(ipaddress.ip_network(r["cidr"]), r) for r in IP_INTEL]

# Risk weights (points on a 0-100 scale)
WEIGHTS = {
    "tor":               45,
    "commercial_vpn":    25,
    "hosting":           30,
    "impossible_travel": 40,
    "new_country":       20,
    "new_device":        10,
    "new_ip":             5,
}
TRUSTED_CATEGORIES = {"office", "corp_vpn"}
MAX_PLAUSIBLE_KMH = 900  # roughly a commercial flight


def lookup_ip(ip: Optional[str]) -> Dict[str, Any]:
    """Return the intel record for an IP (unknown public IPs → 'unknown')."""
    try:
        addr = ipaddress.ip_address((ip or "").strip())
    except ValueError:
        return {"category": "unknown", "label": "Unparseable IP", "country": "??", "city": "Unknown", "lat": None, "lon": None}
    for net, rec in _NETS:
        if addr in net:
            return {k: v for k, v in rec.items() if k != "cidr"}
    return {"category": "unknown", "label": "Unclassified public IP", "country": "??", "city": "Unknown", "lat": None, "lon": None}


def _haversine_km(lat1, lon1, lat2, lon2) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _parse_ts(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", ""))


def evaluate_context(
    user_id: str,
    ip: Optional[str],
    device: Optional[str] = None,
    when: Optional[datetime] = None,
    record: bool = True,
) -> Dict[str, Any]:
    """
    Score the network context of a session for `user_id`.
    Returns {network_risk, signals[], drivers[], intel, ...}. Records the session.
    """
    import database as db

    when = when or datetime.utcnow()
    intel = lookup_ip(ip)
    history: List[Dict[str, Any]] = db.get_login_contexts(user_id, limit=200)

    signals: List[str] = []
    drivers: List[Dict[str, str]] = []
    risk = 0

    cat = intel["category"]
    if cat in ("tor", "commercial_vpn", "hosting"):
        risk += WEIGHTS[cat]
        signals.append(cat)
        drivers.append({"driver": f"Anonymised connection: {intel['label']} ({ip})", "weight": f"+{WEIGHTS[cat]}%"})

    if history:
        seen_ips = {h["ip"] for h in history}
        seen_countries = {h["country"] for h in history if h.get("country") and h["country"] != "??"}
        seen_devices = {h["device"] for h in history if h.get("device")}

        if ip and ip not in seen_ips and cat not in TRUSTED_CATEGORIES:
            risk += WEIGHTS["new_ip"]
            signals.append("new_ip")
            drivers.append({"driver": f"New source IP for this user ({ip})", "weight": f"+{WEIGHTS['new_ip']}%"})
        if intel["country"] not in ("??",) and seen_countries and intel["country"] not in seen_countries:
            risk += WEIGHTS["new_country"]
            signals.append("new_country")
            drivers.append({"driver": f"First-ever session from country {intel['country']} ({intel['city']})", "weight": f"+{WEIGHTS['new_country']}%"})
        if device and seen_devices and device not in seen_devices:
            risk += WEIGHTS["new_device"]
            signals.append("new_device")
            drivers.append({"driver": f"Unrecognised device fingerprint ({device})", "weight": f"+{WEIGHTS['new_device']}%"})

        # Impossible travel vs the most recent geolocated session
        last = next((h for h in history if h.get("lat") is not None
                     and h.get("category") not in ("tor", "commercial_vpn", "hosting")), None)
        # (skipped for anonymisers: their exit location is fake, already scored above —
        #  counting it twice is the classic VPN false-positive of geo-velocity rules)
        if last and intel["lat"] is not None and cat not in ("tor", "commercial_vpn", "hosting"):
            km = _haversine_km(last["lat"], last["lon"], intel["lat"], intel["lon"])
            hours = max((when - _parse_ts(last["ts"])).total_seconds() / 3600.0, 1 / 60)
            speed = km / hours
            if km > 500 and speed > MAX_PLAUSIBLE_KMH:
                risk += WEIGHTS["impossible_travel"]
                signals.append("impossible_travel")
                drivers.append({
                    "driver": f"Impossible travel: {last['city']} → {intel['city']} ({km:,.0f} km in {hours * 60:.0f} min ≈ {speed:,.0f} km/h)",
                    "weight": f"+{WEIGHTS['impossible_travel']}%",
                })

    risk = min(risk, 100)
    drivers.sort(key=lambda d: -int(d["weight"].strip("+%")))
    result = {
        "ip": ip,
        "device": device,
        "category": cat,
        "network_label": intel["label"],
        "country": intel["country"],
        "city": intel["city"],
        "network_risk": risk,
        "signals": signals,
        "drivers": drivers,
        "trusted_network": cat in TRUSTED_CATEGORIES,
        "first_session": not history,
    }

    if record:
        db.record_login_context(
            user_id=user_id, ts=when.isoformat(), ip=ip or "", device=device or "",
            category=cat, country=intel["country"], city=intel["city"],
            lat=intel["lat"], lon=intel["lon"], network_risk=risk,
            signals=",".join(signals),
        )
    return result


def client_ip(request: Request) -> str:
    """Resolve the client IP from the socket peer and any trusted proxy hops."""
    peer = request.client.host if request.client else ""
    trusted_proxies = {
        proxy.strip() for proxy in os.getenv("TRUSTED_PROXIES", "").split(",")
        if proxy.strip()
    }
    if peer not in trusted_proxies:
        return peer

    forwarded = ",".join(request.headers.getlist("x-forwarded-for"))
    # Walk toward the client from the trusted side of the proxy chain.
    for hop in reversed(forwarded.split(",")):
        hop = hop.strip()
        try:
            ipaddress.ip_address(hop)
        except ValueError:
            return peer
        if hop not in trusted_proxies:
            return hop
    return peer


def seed_login_history(user_ids: List[str], days: int = 30):
    """
    Give each demo user a realistic, *normal* session history (office LAN on
    weekdays, corporate VPN some evenings, one known laptop) so that novelty and
    impossible-travel checks have a baseline. Idempotent.
    """
    import random
    from datetime import timedelta
    import database as db

    rng = random.Random(7)
    now = datetime.utcnow()
    for uid in user_ids:
        if db.get_login_contexts(uid, limit=1):
            continue
        device = f"APEX-LAPTOP-{uid.upper()}"
        for d in range(days, 0, -1):
            when = now - timedelta(days=d, hours=rng.randint(0, 3))
            if rng.random() < 0.8:
                ip = f"10.20.{rng.randint(1, 20)}.{rng.randint(2, 250)}"
            else:
                ip = f"172.16.{rng.randint(0, 3)}.{rng.randint(2, 250)}"
            evaluate_context(uid, ip, device=device, when=when, record=True)
    print(f"[seed_login_history] Login baselines ready for {len(user_ids)} users")
