"""Layer 1E (physical, entanglement-based) service: SeQUeNCe quantum routers with memories, meet-in-the-middle
entanglement generation per link and end-to-end entanglement distribution with swapping (no trusted nodes).
Outputs entanglement rates and fidelities; BBM92 key rates are computed in the analysis stage."""
import json, os, sys, time, random, csv
import warnings; warnings.filterwarnings("ignore")
import numpy as np
from fastapi import FastAPI
import uvicorn
from sequence.topology.router_net_topo import RouterNetTopo
from sequence.app.request_app import RequestApp

DATA = os.environ.get("DATA_DIR", "/data")
P = dict(memo_freq=2e3, memo_coherence=1.3, memo_eff=0.75, memo_raw_fid=0.95, memo_size=20,
         bsm_eff=0.8, bsm_count_rate=5e7, bsm_res=100, alpha=0.2, extra_db=1.0,
         swap_succ=0.64, swap_degr=0.99, sim_s=2.0, req_start_s=0.1, fid_target=0.7, req_memo=10, req_memo_conc=4)
N_SEEDS = int(os.environ.get("N_SEEDS_ENT", "2"))
app = FastAPI(title="L1E SeQUeNCe entanglement")

class App(RequestApp):
    """RequestApp that tallies delivered pairs and fidelities per responder, so that one node can
    originate several concurrent requests (the stock app keeps a single counter per node)."""
    def __init__(s, *a, **k):
        super().__init__(*a, **k); s.per = {}; s.paths = {}
    def get_memory(s, info):
        if info.state in ("ENTANGLED", "PURIFIED") and info.index in s.memo_to_reservation:
            r = s.memo_to_reservation[info.index]
            if r.initiator == s.node.name and info.remote_node == r.responder and info.fidelity >= r.fidelity:
                s.per.setdefault(r.responder, []).append(info.fidelity); s.paths[r.responder] = "-".join(r.path)
        super().get_memory(info)

def seed_all(seed):
    np.random.seed(seed); random.seed(seed)
    import sequence.kernel.entity as ent
    g = np.random.default_rng(seed + 7); ent.default_rng = lambda *a, **k: g

def build(nodes, links, seed, tag):
    cfg = {"nodes": [{"name": n, "type": "QuantumRouter", "seed": seed + i, "memo_size": P["memo_size"]} for i, n in enumerate(nodes)],
           "qconnections": [{"node1": a, "node2": b, "distance": L*1000,
                             "attenuation": (P["alpha"]*L + P["extra_db"])/(L*1000), "type": "meet_in_the_middle"} for a, b, L in links],
           "cconnections": [{"node1": a, "node2": b, "delay": 5_000_000} for i, a in enumerate(nodes) for b in nodes[i+1:]],
           "stop_time": P["sim_s"]*1e12}
    path = f"/tmp/cfg_{tag}.json"; json.dump(cfg, open(path, "w"))
    topo = RouterNetTopo(path)
    for n in topo.get_nodes_by_type(RouterNetTopo.QUANTUM_ROUTER):
        m = n.get_components_by_type("MemoryArray")[0]
        for k, v in dict(frequency=P["memo_freq"], coherence_time=P["memo_coherence"], efficiency=P["memo_eff"], raw_fidelity=P["memo_raw_fid"]).items():
            m.update_memory_params(k, v)
        n.swapping_success_prob = P["swap_succ"]; n.swapping_degradation = P["swap_degr"]
    for n in topo.get_nodes_by_type(RouterNetTopo.BSM_NODE):
        b = n.get_components_by_type("SingleAtomBSM")[0]
        for k, v in dict(efficiency=P["bsm_eff"], count_rate=P["bsm_count_rate"], time_resolution=P["bsm_res"]).items():
            b.update_detectors_params(k, v)
    return topo

def run(nodes, links, requests, seed, tag, req_memo=None):
    seed_all(seed)
    topo = build(nodes, links, seed, tag); tl = topo.get_timeline()
    r = {n.name: n for n in topo.get_nodes_by_type(RouterNetTopo.QUANTUM_ROUTER)}
    apps = {n: App(r[n]) for n in nodes}
    s0, s1 = int(P["req_start_s"]*1e12), int((P["sim_s"]-0.05)*1e12)
    for a, b in requests:
        apps[a].start(b, s0, s1, req_memo or P["req_memo"], P["fid_target"])
    tl.init(); tl.run()
    dur = (s1 - s0) / 1e12
    out = []
    for a, b in requests:
        f = apps[a].per.get(b, [])
        out.append({"src": a, "dst": b, "pairs_per_s": len(f) / dur, "pairs": len(f),
                    "mean_fidelity": float(np.mean(f)) if f else float("nan"), "path": apps[a].paths.get(b, "")})
    return out

RETRIES = []
def safe_run(nodes, links, requests, seed, tag, **kw):
    """SeQUeNCe 1.3.1 occasionally aborts entanglement generation with an internal assertion
    ('Invalid eg emit times'); such a run is repeated with a deterministic new seed and logged."""
    for k in range(5):
        try:
            return run(nodes, links, requests, seed + 100003 * k, tag, **kw)
        except AssertionError as e:
            RETRIES.append({"tag": tag, "seed": seed + 100003 * k, "error": str(e)[:80]})
    raise RuntimeError(f"run {tag} failed 5 times")

def run_all():
    t0 = time.time()
    topo = json.load(open(f"{DATA}/topology.json")) if os.path.exists(f"{DATA}/topology.json") else json.load(open("/shared/topology.json"))
    links = [(l["u"], l["v"], l["length_km"]) for l in topo["links"]]
    rows = []
    for i, (u, v, L) in enumerate(links if os.environ.get("SKIP_LINKS") != "1" else []):
        for k in range(N_SEEDS):
            res = safe_run([u, v], [(u, v, L)], [(u, v)], seed=300 + i*10 + k, tag=f"l{i}")[0]
            rows.append(dict(u=u, v=v, length_km=L, seed_idx=k, **{x: res[x] for x in ("pairs_per_s", "pairs", "mean_fidelity")}))
    if rows:
     with open(f"{DATA}/l1e_links.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    nodes = sorted({l[0] for l in links} | {l[1] for l in links})
    e2e = []
    # end-to-end requests between non-hub users: entanglement swapping at the hub router A (no trusted node)
    for k in range(N_SEEDS):
        for j, rq in enumerate(topo["l1e_requests"]):
            res = safe_run(nodes, links, [tuple(rq)], seed=900 + 10*j + k, tag=f"iso{j}")[0]
            e2e.append(dict(mode="isolated", seed_idx=k, **res))
    with open(f"{DATA}/l1e_e2e.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(e2e[0])); w.writeheader(); w.writerows(e2e)
    json.dump(dict(params=P, n_seeds=N_SEEDS, retries=RETRIES, runtime_s=time.time()-t0), open(f"{DATA}/l1e_meta.json", "w"), indent=1)
    open(f"{DATA}/DONE_ENT", "w").write("ok")

@app.get("/health")
def health(): return {"ok": True}

if __name__ == "__main__":
    if os.environ.get("AUTORUN") == "1":
        import threading
        # The simulation runs in a separate main-thread process: SeQUeNCe 1.3.1's Barrett-Kok entanglement
        # generation fails an internal timing assertion when executed in a non-main thread.
        import subprocess
        threading.Thread(target=lambda: (time.sleep(8), subprocess.run([sys.executable, "-c", "import app; app.run_all()"], cwd=os.path.dirname(os.path.abspath(__file__)))), daemon=True).start()
    uvicorn.run(app, host="0.0.0.0", port=8003, log_level="warning")
