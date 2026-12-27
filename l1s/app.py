"""Layer 1S (physical, scenario S2) service: Monte Carlo of a wavelength-multiplexed BBM92 network with one
entangled-pair source at the fibre distribution point. Detectors, misalignment and error correction as in L1.
The coincidence window tau_c and the source's pair rate are operator settings and are optimised; timing spread from
detector jitter and chromatic dispersion sets the share of true coincidences inside the window."""
import json, os, sys, time, csv, subprocess, threading
import numpy as np
from fastapi import FastAPI
import uvicorn
import mc

DATA = os.environ.get("DATA_DIR", "/data")
SHARED = os.environ.get("SHARED_DIR", "/shared")
N_SEEDS = int(os.environ.get("N_SEEDS_S2", "5"))
DET = {   # detector classes; jitter = FWHM per detector
    "snspd":  dict(eta_d=0.8, dark=100.0, dead_ns=20.0, jitter_ps=35.0, T_scan=0.004, T_run=0.04,
                   rate_grid=[1e5 * 2**k for k in range(10)]),
    "ingaas": dict(eta_d=0.2, dark=500.0, dead_ns=10000.0, jitter_ps=150.0, T_scan=0.2, T_run=1.0,
                   rate_grid=[2.5e3 * 2**k for k in range(8)]),
}
P = dict(pol_err=0.015, alpha=0.2, conn_db=0.5, mux_db=1.0, disp_ps_nm_km=18.0, chan_nm=0.8,
         tau_grid_ns=[0.25, 0.5, 1.0, 2.5, 12.5], tau_main_ns=0.5)   # rate grids: pairs/s per channel pair
app = FastAPI(title="L1S BBM92 Monte Carlo")

def ci95(x):
    x = np.asarray(x, float)
    if x.size < 2: return 0.0
    t = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776}.get(x.size, 2.0)
    return float(t * x.std(ddof=1) / np.sqrt(x.size))

def pdict(det, tau_ns):
    d = DET[det]
    return dict(freq=1e9 / tau_ns, eta_d=d["eta_d"], dark=d["dark"], pol_err=P["pol_err"])

def captures(arms_km, pairs, det, tau_ns):
    j = DET[det]["jitter_ps"]
    out = {}
    for (a, b) in pairs:
        disp = P["disp_ps_nm_km"] * P["chan_nm"] * (arms_km[a] + arms_km[b])     # relative delay spread, ps
        fwhm = np.sqrt(2 * j**2 + disp**2) * 1e-12
        out[(a, b)] = mc.capture_prob(tau_ns * 1e-9, fwhm)
    return out

def optimise(arms_db, arms_km, pairs, det, tau_ns, seed):
    p = pdict(det, tau_ns); cap = captures(arms_km, pairs, det, tau_ns); scan = []
    for r in DET[det]["rate_grid"]:
        lam = r / (2 * p["freq"])
        if lam > 0.2: break
        o, cl = mc.simulate(arms_db, pairs, lam, p, T=DET[det]["T_scan"], seed=seed, dead_ns=DET[det]["dead_ns"], capture=cap)
        scan.append(dict(detector=det, tau_ns=tau_ns, pair_rate=r, lam=lam, total_skr=sum(v["skr"] for v in o.values()),
                         min_skr=min(v["skr"] for v in o.values()), max_qber=max(v["qber"] for v in o.values()),
                         clicks_max=max(cl.values())))
    return scan, max(scan, key=lambda x: x["total_skr"])

def run_net(arms_db, arms_km, pairs, det, tau_ns, r):
    p = pdict(det, tau_ns); cap = captures(arms_km, pairs, det, tau_ns); lam = r / (2 * p["freq"])
    res = {pr: [] for pr in pairs}; clicks = []
    for k in range(N_SEEDS):
        o, cl = mc.simulate(arms_db, pairs, lam, p, T=DET[det]["T_run"], seed=1000 + 17*k, dead_ns=DET[det]["dead_ns"], capture=cap)
        clicks.append(cl)
        for pr in pairs: res[pr].append(o[pr])
    rows = []
    for (i, j), rs in res.items():
        rows.append(dict(detector=det, tau_ns=tau_ns, src=i, dst=j, pair_rate=r, lam=lam, capture=cap[(i, j)],
                         sifted_rate=np.mean([x["sifted_rate"] for x in rs]), sifted_ci95=ci95([x["sifted_rate"] for x in rs]),
                         qber=np.mean([x["qber"] for x in rs]), qber_ci95=ci95([x["qber"] for x in rs]),
                         skr=np.mean([x["skr"] for x in rs]), skr_ci95=ci95([x["skr"] for x in rs]), n_seeds=N_SEEDS))
    return rows, {u: float(np.mean([c[u] for c in clicks])) for u in arms_db}

def write(name, data):
    with open(f"{DATA}/{name}", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0])); w.writeheader(); w.writerows(data)

def run_all():
    t0 = time.time()
    topo = json.load(open(f"{DATA}/topology.json")) if os.path.exists(f"{DATA}/topology.json") else json.load(open(f"{SHARED}/topology.json"))
    # (1) validation: one channel pair, two users at L/2 each, no dead time, no timing loss, against Ma-Fung-Lo
    pv = dict(freq=80e6, eta_d=DET["snspd"]["eta_d"], dark=DET["snspd"]["dark"], pol_err=P["pol_err"])
    val = []
    for L in [0, 10, 20, 40, 60, 80, 100]:
        loss = P["alpha"] * L / 2 + P["conn_db"]
        eta = 10**(-loss/10) * pv["eta_d"]
        a = mc.mfl_analytic(eta, eta, 0.01, pv)
        rs = [mc.simulate({"X": loss, "Y": loss}, [("X", "Y")], 0.01, pv, T=0.2, seed=700 + 31*k + L, dead_ns=0.0)[0][("X", "Y")] for k in range(5)]
        val.append(dict(length_km=L, sifted_mc=np.mean([r["sifted_rate"] for r in rs]), sifted_ci95=ci95([r["sifted_rate"] for r in rs]),
                        qber_mc=np.mean([r["qber"] for r in rs]), qber_ci95=ci95([r["qber"] for r in rs]),
                        sifted_mfl=a["sifted_rate"], qber_mfl=a["qber"]))
    arms_km = topo["arms_km"]
    arms = {u: P["alpha"] * L + P["conn_db"] + P["mux_db"] for u, L in arms_km.items()}
    pairs = [tuple(r) for r in topo["requests"]]
    # (2) coincidence window x detector class: pair rate optimised for each point
    grid, scans = [], []
    for det in DET:
        for tau in P["tau_grid_ns"]:
            sc, best = optimise(arms, arms_km, pairs, det, tau, seed=900)
            scans += sc; grid.append(best)
    # (3) main case (SNSPD, tau_main) and best low-cost case (InGaAs, best window), five seeds each
    tm = P["tau_main_ns"]
    bm = next(g for g in grid if g["detector"] == "snspd" and g["tau_ns"] == tm)
    rows, clicks = run_net(arms, arms_km, pairs, "snspd", tm, bm["pair_rate"])
    bi = max((g for g in grid if g["detector"] == "ingaas"), key=lambda g: g["total_skr"])
    rows_i, clicks_i = run_net(arms, arms_km, pairs, "ingaas", bi["tau_ns"], bi["pair_rate"])
    # (4) scaling: N users on arms drawn cyclically from the plant, main case, pair rate re-optimised for each N
    names = sorted(arms_km); scal = []
    for N in (2, 4, 6, 8, 10):
        users = [f"U{i}" for i in range(N)]
        ak = {u: arms_km[names[i % len(names)]] for i, u in enumerate(users)}
        a = {u: P["alpha"] * ak[u] + P["conn_db"] + P["mux_db"] for u in users}
        prs = [(x, y) for ii, x in enumerate(users) for y in users[ii+1:]]
        _, best = optimise(a, ak, prs, "snspd", tm, seed=1200 + N)
        scal.append(dict(n_users=N, n_pairs=len(prs), pair_rate_opt=best["pair_rate"], total_skr=best["total_skr"],
                         min_pair_skr=best["min_skr"], mean_pair_skr=best["total_skr"] / len(prs)))
    for name, data in (("l1s_validation.csv", val), ("l1s_scan.csv", scans), ("l1s_window.csv", grid), ("l1s_pairs.csv", rows),
                       ("l1s_pairs_ingaas.csv", rows_i), ("l1s_scaling.csv", scal)):
        write(name, data)
    json.dump(dict(params=P, detectors=DET, main=dict(tau_ns=tm, pair_rate=bm["pair_rate"]),
                   ingaas=dict(tau_ns=bi["tau_ns"], pair_rate=bi["pair_rate"]), n_seeds=N_SEEDS, arms_db=arms,
                   clicks_per_s=clicks, clicks_per_s_ingaas=clicks_i, runtime_s=time.time() - t0),
              open(f"{DATA}/l1s_meta.json", "w"), indent=1)
    open(f"{DATA}/DONE_S2", "w").write("ok")

@app.get("/health")
def health(): return {"ok": True}

if __name__ == "__main__":
    if os.environ.get("AUTORUN") == "1":
        here = os.path.dirname(os.path.abspath(__file__))
        threading.Thread(target=lambda: (time.sleep(6), subprocess.run([sys.executable, "-c", "import app; app.run_all()"], cwd=here)), daemon=True).start()
    uvicorn.run(app, host="0.0.0.0", port=8004, log_level="warning")
