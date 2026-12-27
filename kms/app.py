"""Key-management (KMS) service: one KMS instance per node with an ETSI GS QKD 014-style REST interface.
It (1) simulates key buffers, trusted-node relay (S1) or direct pair keys (S2), authentication consumption and
encryptor demand over simulated time, and (2) serves real key material to applications through
/api/v1/keys/{slave_SAE_ID}/enc_keys and /dec_keys so that both ends can be checked to hold the same key."""
import json, os, sys, csv, time, base64, uuid, threading, subprocess, zlib
import numpy as np
from fastapi import FastAPI, HTTPException
import uvicorn, requests as rq

DATA = os.environ.get("DATA_DIR", "/data")
NEXT = os.environ.get("NEXT_URL", "http://jupyter:8888/render")
P = dict(key_bits=256, auth_bits_per_s=256, buffer_bits=10e6, T_s=600, warmup_s=60, seed=2027,
         demands=[1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000], outage=dict(start_s=200, dur_s=120, demand=20))
app = FastAPI(title="KMS (ETSI GS QKD 014 style)")

def load_rates():
    l2 = json.load(open(f"{DATA}/l2_links.json"))
    routes = json.load(open(f"{DATA}/l3_routes.json"))["primary"]
    s1_links = {frozenset((l["u"], l["v"])): l["skr"] for l in l2}
    s1_paths = {tuple(sorted((r["path"][0], r["path"][-1]))): r["path"] for r in routes}
    s2 = {tuple(sorted((r["src"], r["dst"]))): float(r["skr"]) for r in csv.DictReader(open(f"{DATA}/l1s_pairs.csv"))}
    return s1_links, s1_paths, s2

def simulate(scen, s1_links, s1_paths, s2, demand, T, rng, outage=None):
    """Time-stepped (1 s) KMS model. Buffers fill at the key rate minus authentication; each pair's encryptor
    requests Poisson(demand) keys per second. S1: a key for a pair is relayed hop by hop and consumes one key
    from every link buffer on its path; S2: it consumes one key from the pair's own buffer."""
    kb = P["key_bits"]
    if scen == "S1":
        buffers = {e: 0.0 for e in s1_links}; rate = {e: max(r - P["auth_bits_per_s"], 0) for e, r in s1_links.items()}
        paths = {p: [frozenset(h) for h in zip(path[:-1], path[1:])] for p, path in s1_paths.items()}
    else:
        buffers = {p: 0.0 for p in s2}; rate = {p: max(r - P["auth_bits_per_s"], 0) for p, r in s2.items()}
        paths = {p: [p] for p in s2}
    for e in buffers: buffers[e] = min(rate[e] * P["warmup_s"], P["buffer_bits"])
    pairs = sorted(paths)
    req = {p: 0 for p in pairs}; served = {p: 0 for p in pairs}; relay_keys_at_hub = 0
    for t in range(T):
        down = outage is not None and outage["start_s"] <= t < outage["start_s"] + outage["dur_s"]
        hub_kms_down = down and outage.get("type") == "hub_kms"
        for e in buffers:
            if not down or hub_kms_down: buffers[e] = min(buffers[e] + rate[e], P["buffer_bits"])
        order = rng.permutation(len(pairs))
        for k in order:
            p = pairs[k]; n = rng.poisson(demand); req[p] += n
            hops = paths[p]
            can = 0 if (hub_kms_down and len(hops) > 1) else int(min(buffers[h] for h in hops) // kb)
            m = min(n, can)
            for h in hops: buffers[h] -= m * kb
            served[p] += m
            if scen == "S1" and len(hops) > 1: relay_keys_at_hub += m
    return dict(requested=sum(req.values()), served=sum(served.values()),
                served_frac=sum(served.values()) / max(sum(req.values()), 1),
                min_pair_frac=min(served[p] / max(req[p], 1) for p in pairs),
                relay_keys_at_hub=relay_keys_at_hub, keys_known_to_hub=(sum(served.values()) if scen == "S1" else 0))

def run_all():
    for _ in range(3600):                      # S2 key rates come from the L1S service
        if os.path.exists(f"{DATA}/DONE_S2"): break
        time.sleep(1)
    t0 = time.time()
    s1_links, s1_paths, s2 = load_rates()
    rows = []
    for scen in ("S1", "S2"):
        for d in P["demands"]:
            rng = np.random.default_rng(P["seed"] + d)
            r = simulate(scen, s1_links, s1_paths, s2, d, P["T_s"], rng)
            rows.append(dict(scenario=scen, demand_keys_per_s=d, **r))
    out_rows = []
    o = P["outage"]
    cases = [("S1", "quantum"), ("S2", "quantum"), ("S1", "hub_kms")]   # quantum layer at the hub/source down; S1 relay KMS down
    for scen, typ in cases:
        for buf in (1e6, 10e6, 100e6):
            P_old = P["buffer_bits"]; P["buffer_bits"] = buf
            rng = np.random.default_rng(P["seed"])
            r = simulate(scen, s1_links, s1_paths, s2, o["demand"], P["T_s"], rng, outage=dict(o, type=typ))
            P["buffer_bits"] = P_old
            out_rows.append(dict(scenario=scen, outage_type=typ, buffer_bits=buf, demand_keys_per_s=o["demand"], outage_s=o["dur_s"], **r))
    for name, data in (("kms_demand.csv", rows), ("kms_outage.csv", out_rows)):
        with open(f"{DATA}/{name}", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0])); w.writeheader(); w.writerows(data)
    json.dump(dict(params=P, runtime_s=time.time() - t0), open(f"{DATA}/kms_meta.json", "w"), indent=1)
    api_check()
    open(f"{DATA}/DONE_KMS", "w").write("ok")
    if NEXT != "none":
        try: rq.post(NEXT, json={"ready": True}, timeout=10)
        except Exception: pass

# ---------------------------------------------------------------- ETSI GS QKD 014-style key delivery
STORE = {}          # (sae_a, sae_b) -> {key_ID: key bytes}; filled from pair-key material
def _pair(a, b): return tuple(sorted((a, b)))

@app.get("/api/v1/keys/{slave}/status")
def status(slave: str, master: str):
    p = _pair(master, slave)
    return {"source_KME_ID": f"KME-{master}", "target_KME_ID": f"KME-{slave}", "master_SAE_ID": master,
            "slave_SAE_ID": slave, "key_size": P["key_bits"], "stored_key_count": len(STORE.get(p, {})), "max_key_per_request": 8}

@app.get("/api/v1/keys/{slave}/enc_keys")
def enc_keys(slave: str, master: str, number: int = 1):
    p = _pair(master, slave); s = STORE.setdefault(p, {})
    rng = np.random.default_rng(zlib.crc32("-".join(p).encode()) + len(s))
    keys = []
    for _ in range(number):
        kid = str(uuid.UUID(bytes=rng.bytes(16)))
        s[kid] = rng.bytes(P["key_bits"] // 8)          # pseudo-random stand-in for distilled QKD key
        keys.append({"key_ID": kid, "key": base64.b64encode(s[kid]).decode()})
    return {"keys": keys}

@app.post("/api/v1/keys/{master}/dec_keys")
def dec_keys(master: str, body: dict):
    slave = body["slave"]; p = _pair(master, slave); s = STORE.get(p, {})
    out = []
    for k in body["key_IDs"]:
        if k["key_ID"] not in s: raise HTTPException(404, "unknown key_ID")
        out.append({"key_ID": k["key_ID"], "key": base64.b64encode(s.pop(k["key_ID"])).decode()})
    return {"keys": out}

def api_check():
    """Both encryptors of every pair obtain the same key through the 014-style calls (in-process client)."""
    base = os.environ.get("KMS_SELF", "http://127.0.0.1:8005"); ok = 0; n = 0
    topo = json.load(open(f"{DATA}/topology.json"))
    for a, b in topo["requests"]:
        e = rq.get(f"{base}/api/v1/keys/{b}/enc_keys", params={"master": a, "number": 2}, timeout=10).json()["keys"]
        d = rq.post(f"{base}/api/v1/keys/{a}/dec_keys", json={"slave": b, "key_IDs": [{"key_ID": k["key_ID"]} for k in e]}, timeout=10).json()["keys"]
        n += len(e); ok += sum(x["key"] == y["key"] for x, y in zip(e, d))
    json.dump({"pairs": len(topo["requests"]), "keys": n, "matched": ok}, open(f"{DATA}/kms_api_check.json", "w"))

@app.post("/run")
def run_ep():
    threading.Thread(target=run_all, daemon=True).start(); return {"status": "started"}

@app.get("/health")
def health(): return {"ok": True}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8005, log_level="warning")
