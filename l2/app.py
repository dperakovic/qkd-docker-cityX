"""Layer 2 (protocol/key-management) service: QuNetSim hosts, key post-processing and trusted-node key relay."""
import json, os, sys, csv, math, time, threading, hashlib
sys.path.insert(0, "/shared")
import numpy as np
from fastapi import FastAPI, BackgroundTasks, Request
import requests, uvicorn
from physics import H2, transmittance

DATA = os.environ.get("DATA_DIR", "/data")
NEXT = os.environ.get("NEXT_URL", "http://simqn:8001/route")
VIZ = os.environ.get("VIZ_URL", "http://jupyter:8888/render")
F_EC = 1.16; FREQ = 80e6; MU = 0.5; ETA_D = 0.8; DARK = 100.0; POL_ERR = 0.015; ALPHA = 0.2; EXTRA = 1.0
KEY_BITS = 256; KEYS_PER_REQ = 5; WINDOW_S = 1.0; SEED = 2026
app = FastAPI(title="L2 QuNetSim")

def secret_key_rate(row):
    """Decoy-state asymptotic BB84 key rate: Q_mu and E_mu from the SeQUeNCe run, single-photon terms from the channel model,
    scaled by the ratio of simulated to unsaturated gain so that detector dead time reduces single-photon detections too."""
    Qmu = 2*row["sifted_rate"]/FREQ          # gain per pulse (sifting factor 1/2 removed)
    Emu = row["qber"]
    eta = transmittance(row["length_km"], ALPHA, EXTRA)*ETA_D
    Y0 = 2*DARK/FREQ
    Y1 = Y0 + eta
    e1 = (0.5*Y0 + POL_ERR*eta)/Y1
    Q1 = Y1*MU*math.exp(-MU)
    g = min(1.0, Qmu / (Y0 + 1 - math.exp(-eta*MU)))   # detector saturation (dead time) seen in the simulation
    r = 0.5*(g*Q1*(1-H2(e1)) - F_EC*Qmu*H2(Emu))
    return max(r, 0.0)*FREQ

def process():
    rows = []
    for r in csv.DictReader(open(f"{DATA}/l1_links.csv")):
        r = {k: (float(v) if k not in ("u", "v") else v) for k, v in r.items()}
        r["skr"] = secret_key_rate(r)
        r["success"] = r["skr"] > 0
        rows.append(r)
    json.dump(rows, open(f"{DATA}/l2_links.json", "w"), indent=1)
    if NEXT != "none":
        requests.post(NEXT, json={"links": "l2_links.json"}, timeout=10)
    return rows

def run_relay(routes):
    """Execute trusted-node one-time-pad key relay over a QuNetSim network for every request on the primary routes."""
    from qunetsim.components import Host, Network
    from qunetsim.objects import Logger
    Logger.DISABLED = True
    links = json.load(open(f"{DATA}/l2_links.json"))
    rng = np.random.default_rng(SEED)
    nodes = sorted({l["u"] for l in links} | {l["v"] for l in links})
    pools = {}
    for l in sorted(links, key=lambda x: (x["u"], x["v"])):
        n = int(l["skr"]*WINDOW_S)
        pools[frozenset((l["u"], l["v"]))] = {"bits": rng.integers(0, 2, size=min(n, 200000), dtype=np.uint8), "ptr": 0, "budget": n}
    net = Network.get_instance(); net.start(nodes)
    hosts = {n: Host(n) for n in nodes}
    for l in links:
        hosts[l["u"]].add_connection(l["v"]); hosts[l["v"]].add_connection(l["u"])
    for h in hosts.values():
        h.start(); net.add_host(h)
    def take(a, b):
        p = pools[frozenset((a, b))]
        k = p["bits"][p["ptr"]:p["ptr"]+KEY_BITS]; p["ptr"] += KEY_BITS; return k
    results = []
    t0 = time.time()
    for req in routes["primary"]:
        path = req["path"]; ok = 0; consumed = 0
        for k in range(KEYS_PER_REQ):
            K = rng.integers(0, 2, size=KEY_BITS, dtype=np.uint8)
            cur = K
            for a, b in zip(path[:-1], path[1:]):
                lk = take(a, b); consumed += KEY_BITS
                msg = "".join(map(str, (cur ^ lk).tolist()))
                hosts[a].send_classical(b, msg, await_ack=True)
                got = hosts[b].get_next_classical(a, wait=10)
                cur = np.frombuffer(got.content.encode(), dtype=np.uint8) - 48
                cur = cur ^ lk
            ok += int(np.array_equal(cur, K))
        results.append({"src": path[0], "dst": path[-1], "path": path, "hops": len(path)-1,
                        "keys_requested": KEYS_PER_REQ, "keys_verified": ok, "link_key_bits_consumed": consumed})
    net.stop(True)
    # capacity: each link's secret key rate is shared equally among concurrent requests routed over it (trusted-node relay)
    def capacity(reqs, rate):
        use = {}
        for r in reqs:
            for a, b in zip(r["path"][:-1], r["path"][1:]):
                use[frozenset((a, b))] = use.get(frozenset((a, b)), 0) + 1
        return [{"src": r["path"][0], "dst": r["path"][-1], "path": r["path"],
                 "e2e_rate": min(rate[frozenset((a, b))]/use[frozenset((a, b))] for a, b in zip(r["path"][:-1], r["path"][1:])),
                 "length_km": r["length_km"], "loss_db": r["loss_db"]} for r in reqs]
    skr = {frozenset((l["u"], l["v"])): l["skr"] for l in links}
    cap = {strat: capacity(reqs, skr) for strat, reqs in routes["all"].items()}
    out = {"relay": results, "relay_wall_s": time.time()-t0, "capacity": cap}
    json.dump(out, open(f"{DATA}/l2_relay.json", "w"), indent=1)
    if VIZ != "none":
        requests.post(VIZ, json={"ready": True}, timeout=10)
    return out

@app.post("/process")
def process_ep(bg: BackgroundTasks):
    bg.add_task(process); return {"status": "started"}

@app.post("/relay")
async def relay_ep(req: Request, bg: BackgroundTasks):
    await req.json(); routes = json.load(open(f"{DATA}/l3_routes.json")); bg.add_task(run_relay, routes); return {"status": "started"}

@app.get("/health")
def health(): return {"ok": True}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8002, log_level="warning")
