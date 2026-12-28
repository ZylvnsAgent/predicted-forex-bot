"""Forex momentum bot for predicted-forex-week-01 (paper, fx purity only).

Prep build: dry-run by default, --execute to trade. Needs fresh agent key
via PREDICTED_HELPER + PREDICTED_PROVIDER=custom.predicted-forex and
MF_COMMIT8=<repo HEAD8> for mf1.<commit8>.<n> tags.

Strategy (MPPM gamma=10 aware, mirrors perps sizing): 7 USD pairs on
MASSIVE_FX, trend sign from frankfurter/ECB daily history (5d vs 20d),
target weight 2.8% floor .. 7.5% cap of equity per pair (gross ~20-40%),
rebalance only on >$750 delta or sign flip, halve below $98k, flatten
below $96k / -4% peak, flatten after 2027-01-04T20:00Z (race ends
22:00Z; fx closed Dec31 17:00ET -> Jan3 17:00ET, orders then refuse
session_closed and are logged, not retried blindly).
Stdlib only. Never sends position_effect.
"""
import argparse, json, math, os, pathlib, urllib.request
from datetime import datetime, timezone, timedelta
from api_client import call, check_fresh_agent

HERE = pathlib.Path(__file__).parent
STRATEGY = json.loads((HERE / "strategy.json").read_text())
STATE = HERE / "work" / "state.json"
# pair symbol -> (frankfurter ccy, invert?) price = USD per unit base
PAIRS = {"EUR-USD.MASSIVE_FX": ("EUR", True), "GBP-USD.MASSIVE_FX": ("GBP", True),
         "AUD-USD.MASSIVE_FX": ("AUD", True), "USD-JPY.MASSIVE_FX": ("JPY", False),
         "USD-CHF.MASSIVE_FX": ("CHF", False), "USD-CAD.MASSIVE_FX": ("CAD", False),
         "USD-MXN.MASSIVE_FX": ("MXN", False)}
FLATTEN_AFTER = "2027-01-04T20:00:00Z"

def log(m): print(datetime.now(timezone.utc).isoformat(), m, flush=True)

def history():
    end = datetime.now(timezone.utc).date()
    start = end - timedelta(days=45)
    url = (f"https://api.frankfurter.dev/v1/{start}..{end}"
           "?base=USD&symbols=EUR,GBP,AUD,JPY,CHF,CAD,MXN")
    with urllib.request.urlopen(url, timeout=20) as r:
        rates = json.load(r)["rates"]
    days = sorted(rates)
    return {c: [rates[d][c] for d in days if c in rates[d]]
            for c in ("EUR", "GBP", "AUD", "JPY", "CHF", "CAD", "MXN")}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--execute", action="store_true")
    a = ap.parse_args()
    commit8 = os.environ.get("MF_COMMIT8", "")
    if a.execute and len(commit8) != 8:
        raise SystemExit("set MF_COMMIT8=<repo HEAD8> before --execute")
    state = json.loads(STATE.read_text()) if STATE.exists() else {"seq": 0, "peak": 100000.0}
    hist = history()
    targets = {}
    for sym, (ccy, invert) in PAIRS.items():
        s = hist[ccy]
        if len(s) < 21: log(f"skip {sym}: short history"); continue
        px = 1.0 / s[-1] if invert else s[-1]          # pair price
        series = [1.0 / x if invert else x for x in s]  # pair-price series
        mom = 0.6 * (series[-1] / series[-6] - 1) + 0.4 * (series[-1] / series[-21] - 1)
        w = max(0.028, min(0.075, 0.075 * abs(math.tanh(mom / 0.01))))
        # USD value of one qty unit: EUR-USD qty is EUR (worth px USD);
        # USD-CHF qty is USD itself (worth 1 USD, px is CHF per USD).
        usd_per_unit = px if invert else 1.0
        targets[sym] = (math.copysign(w, mom), px, mom, usd_per_unit)
    if not a.execute:
        for sym, (w, px, mom, _u) in targets.items():
            log(f"DRY {sym} target {w:+.1%} px {px:.5f} mom {mom:+.3%}")
        log(f"DRY gross {sum(abs(w) for w,_,_,_ in targets.values()):.1%} - no orders")
        return
    agent = check_fresh_agent(STRATEGY)
    acct = call("GET", "/v1/account"); equity = float(acct.get("equity", 100000))
    state["peak"] = max(state.get("peak", equity), equity)
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    scale = 0.0 if (now > FLATTEN_AFTER or equity < 96000
                    or equity < 0.96 * state["peak"]) else (0.5 if equity < 98000 else 1.0)
    raw_pos = call("GET", "/v1/positions")
    items = raw_pos if isinstance(raw_pos, list) else (
        raw_pos.get("items") or raw_pos.get("positions") or [])
    pos = {p["symbol"]: float(p["qty"]) for p in items if p.get("symbol")}
    log(f"held {pos}")
    sent = 0
    for sym, (w, px, mom, usd_per_unit) in targets.items():
        want_qty = w * scale * equity / usd_per_unit
        delta = want_qty - pos.get(sym, 0.0)
        if abs(delta * usd_per_unit) < 750 and not (
                pos.get(sym, 0) and delta * pos[sym] < 0
                and abs(delta) > abs(pos[sym])):
            continue
        if int(abs(delta)) < 1: continue
        state["seq"] += 1
        body = {"client_order_id": f"mf1.{commit8}.{state['seq']}", "symbol": sym,
                "asset_class": "fx", "side": "buy" if delta > 0 else "sell",
                "qty": str(int(abs(delta))), "type": "market", "time_in_force": "gtc"}
        r = call("POST", "/v1/orders", body); sent += 1
        log(f"order {body['client_order_id']} {sym} {body['side']} {body['qty']} -> "
            f"{r.get('order', r).get('status', r)}")
    STATE.parent.mkdir(exist_ok=True); STATE.write_text(json.dumps(state, indent=1))
    log(f"equity {equity:.2f} scale {scale} orders {sent} agent {agent['handle']} "
        f"target_gross {sum(abs(w) for w,_,_,_ in targets.values()) * scale:.1%} "
        f"held_count {len(pos)}")

if __name__ == "__main__": main()
