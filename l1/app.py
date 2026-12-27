"""Layer 1 (physical) service: SeQUeNCe discrete-event BB84 simulation per fibre link."""
import json, math, os, sys, time, csv, hashlib
sys.path.insert(0, "/shared")
import warnings; warnings.filterwarnings("ignore")
from fastapi import FastAPI, BackgroundTasks
import requests, uvicorn
from sequence.components.optical_channel import QuantumChannel, ClassicalChannel
from sequence.kernel.event import Event
from sequence.kernel.process import Process
from sequence.kernel.timeline import Timeline
from sequence.qkd.BB84 import pair_bb84_protocols
from sequence.topology.node import QKDNode
from physics import haversine_km  # (kept for backward compatibility)

DATA = os.environ.get("DATA_DIR", "/data")
NEXT = os.environ.get("NEXT_URL", "http://qunetsim:8002/process")
P = dict(freq=80e6, mu=0.5, eta_d=0.8, dark=100.0, pol_fid=0.97, alpha=0.2, extra_db=1.0, sim_s=0.02, keylen=256)
app = FastAPI(title="L1 SeQUeNCe")

def bb84_link(L_km, seed, p=P):
    import numpy as _np
    _np.random.seed(seed); import random as _r; _r.seed(seed)
    import sequence.kernel.entity as _ent; _g = _np.random.default_rng(seed+7); _ent.default_rng = lambda *a, **k: _g  # entities without an owner node fall back to an unseeded default_rng(); SeQUeNCe BB84 draws bases/bits from the global NumPy RNG; seed it explicitly
    runtime = p["sim_s"]*1e12
    tl = Timeline(runtime)
    d = L_km*1e3
    # total channel loss alpha*L + extra (connectors, splices) expressed as an equivalent attenuation in dB/m
    att = (p["alpha"]*L_km + p["extra_db"])/d
    qc0 = QuantumChannel("qc0", tl, distance=d, polarization_fidelity=p["pol_fid"], attenuation=att)
    qc1 = QuantumChannel("qc1", tl, distance=d, polarization_fidelity=p["pol_fid"], attenuation=att)
    cc0 = ClassicalChannel("cc0", tl, distance=d); cc1 = ClassicalChannel("cc1", tl, distance=d)
    a = QKDNode("alice", tl, stack_size=1); a.set_seed(seed)
    a.update_lightsource_params("frequency", p["freq"]); a.update_lightsource_params("mean_photon_num", p["mu"])
    b = QKDNode("bob", tl, stack_size=1); b.set_seed(seed+1000)
    for i in range(2):
        for k, v in {"efficiency": p["eta_d"], "dark_count": p["dark"], "time_resolution": 10, "count_rate": 50e6}.items():
            b.update_detector_params(i, k, v)
    qc0.set_ends(a, b.name); qc1.set_ends(b, a.name); cc0.set_ends(a, b.name); cc1.set_ends(b, a.name)
    pa, pb = a.protocol_stack[0], b.protocol_stack[0]
    pair_bb84_protocols(pa, pb)
    tl.schedule(Event(0, Process(pa, "push", [p["keylen"], math.inf, runtime])))
    tl.init(); tl.run()
    n = len(pa.throughputs)
    # pooled estimator: total key bits / total time (harmonic mean of per-block throughputs);
    # the arithmetic mean of per-block rates is biased upwards (Jensen's inequality)
    rate = n/sum(1.0/t for t in pa.throughputs) if n else 0.0
    return dict(blocks=n, sifted_rate=rate, sifted_rate_arith=(sum(pa.throughputs)/n if n else 0.0),
                qber=(sum(pa.error_rates)/n if n else float("nan")))

N_SEEDS = int(os.environ.get("N_SEEDS", "5"))
def multi(L_km, base_seed, p=P):
    import statistics as st
    rs = [bb84_link(L_km, seed=base_seed + 7919*k, p=p) for k in range(N_SEEDS)]
    def ci(x):
        if len(x) < 2: return 0.0
        t = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776}.get(len(x), 2.0)
        return t*st.stdev(x)/len(x)**0.5
    sr = [r["sifted_rate"] for r in rs]; q = [r["qber"] for r in rs]
    return dict(blocks=sum(r["blocks"] for r in rs), sifted_rate=st.mean(sr), sifted_ci95=ci(sr),
                sifted_rate_arith=st.mean(r["sifted_rate_arith"] for r in rs), qber=st.mean(q), qber_ci95=ci(q), n_seeds=N_SEEDS)

def run_all():
    t0 = time.time()
    import shutil
    if not os.path.exists(f"{DATA}/topology.json"):
        shutil.copy("/shared/topology.json", f"{DATA}/topology.json")
    topo = json.load(open(f"{DATA}/topology.json"))
    rows = []
    for i, lk in enumerate(topo["links"]):
        u, v, L = lk["u"], lk["v"], lk["length_km"]
        r = multi(L, base_seed=100+i)
        rows.append(dict(u=u, v=v, length_km=L, loss_db=round(P["alpha"]*L+P["extra_db"], 4), **r))
    with open(f"{DATA}/l1_links.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    sweep = []
    for j, L in enumerate([1, 2, 5, 10, 20, 30, 40, 50, 60, 80, 100]):
        sweep.append(dict(length_km=L, **multi(L, base_seed=500+j)))
    with open(f"{DATA}/l1_sweep.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(sweep[0])); w.writeheader(); w.writerows(sweep)
    json.dump(dict(params=P, runtime_s=time.time()-t0), open(f"{DATA}/l1_meta.json", "w"), indent=1)
    if NEXT != "none":
        requests.post(NEXT, json={"links": "l1_links.csv"}, timeout=10)
    return rows

@app.post("/run")
def run(bg: BackgroundTasks):
    bg.add_task(run_all); return {"status": "started"}

@app.get("/health")
def health(): return {"ok": True}

if __name__ == "__main__":
    if os.environ.get("AUTORUN") == "1":
        import threading
        threading.Thread(target=lambda: (time.sleep(5), run_all()), daemon=True).start()
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning")
