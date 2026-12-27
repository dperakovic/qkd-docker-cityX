# %% Analysis notebook source (executed by the jupyter service via nbclient)
import json, csv, sys, os
sys.path.insert(0, "/shared"); sys.path.insert(0, os.environ.get("SHARED_DIR", "/shared"))
import numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, networkx as nx
import plotly.graph_objects as go
from physics import analytic_bb84
DATA = os.environ.get("DATA_DIR", "/data"); FIG = f"{DATA}/figures"; os.makedirs(FIG, exist_ok=True)
plt.rcParams.update({"font.size": 9, "font.family": "DejaVu Sans"})
topo = json.load(open(f"{DATA}/topology.json")); links = json.load(open(f"{DATA}/l2_links.json"))
routes = json.load(open(f"{DATA}/l3_routes.json")); relay = json.load(open(f"{DATA}/l2_relay.json"))
sweep = list(csv.DictReader(open(f"{DATA}/l1_sweep.csv")))
P = dict(freq=80e6, mu=0.5, dead_s=20e-9, eta_d=0.8, dark=100, gate=1/80e6, pol_err=0.015, alpha=0.2, extra_db=1.0)
# %% Fig: validation against analytical model
L = np.array([float(r["length_km"]) for r in sweep]); S = np.array([float(r["sifted_rate"]) for r in sweep]); Q = np.array([float(r["qber"]) for r in sweep])
Sci = np.array([float(r["sifted_ci95"]) for r in sweep]); Qci = np.array([float(r["qber_ci95"]) for r in sweep])
Lc = np.linspace(0.5, 100, 200); A = [analytic_bb84(x, P) for x in Lc]
fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.7), dpi=300)
ax[0].semilogy(Lc, [a["sifted_rate"] for a in A], "-", color="#1F4E79", label="analytical model")
ax[0].errorbar(L, S, yerr=Sci, fmt="o", color="#C55A11", ms=4, capsize=2, label="SeQUeNCe (L1), mean ± 95% CI"); ax[0].set_yscale("log")
ax[0].set_xlabel("Fibre length (km)"); ax[0].set_ylabel("Sifted key rate (bit/s)"); ax[0].legend(frameon=False)
ax[1].plot(Lc, [100*a["qber"] for a in A], "-", color="#1F4E79", label="analytical model")
ax[1].errorbar(L, 100*Q, yerr=100*Qci, fmt="o", color="#C55A11", ms=4, capsize=2, label="SeQUeNCe (L1), mean ± 95% CI")
ax[1].set_xlabel("Fibre length (km)"); ax[1].set_ylabel("QBER (%)"); ax[1].set_ylim(0, 4); ax[1].legend(frameon=False)
for a in ax: a.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig(f"{FIG}/fig_validation.png"); fig.savefig(f"{FIG}/fig_validation.pdf")
dev = [abs(s/analytic_bb84(l, P)["sifted_rate"]-1) for l, s in zip(L, S)]
sdev = [s/analytic_bb84(l, P)["sifted_rate"]-1 for l, s in zip(L, S)]
json.dump({"mean_abs_dev_rate": float(np.mean(dev[:-1])), "max_abs_dev_rate_le80km": float(np.max(dev[:-1])),
           "dev_100km": float(dev[-1]), "signed_dev": [float(x) for x in sdev], "rel_ci95": [float(c/s) for c, s in zip(Sci, S)]}, open(f"{DATA}/validation_stats.json", "w"), indent=1)
# %% S2 Monte Carlo validation against Ma-Fung-Lo
import pandas as pd
from physics import H2
v2 = pd.read_csv(f"{DATA}/l1s_validation.csv")
fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.7), dpi=300)
ax[0].semilogy(v2.length_km, v2.sifted_mfl, "-", color="#1F4E79", label="analytical (Ma, Fung & Lo)")
ax[0].errorbar(v2.length_km, v2.sifted_mc, yerr=v2.sifted_ci95, fmt="o", color="#C55A11", ms=4, capsize=2, label="L1S Monte Carlo, mean ± 95% CI")
ax[0].set_xlabel("Link length, source in the middle (km)"); ax[0].set_ylabel("Sifted key rate (bit/s)"); ax[0].legend(frameon=False, fontsize=7)
ax[1].plot(v2.length_km, 100*v2.qber_mfl, "-", color="#1F4E79", label="analytical (Ma, Fung & Lo)")
vv = v2[v2.sifted_mc > 0]
ax[1].errorbar(vv.length_km, 100*vv.qber_mc, yerr=100*vv.qber_ci95, fmt="o", color="#C55A11", ms=4, capsize=2, label="L1S Monte Carlo, mean ± 95% CI")
ax[1].set_xlabel("Link length, source in the middle (km)"); ax[1].set_ylabel("QBER (%)"); ax[1].set_ylim(0, 6); ax[1].legend(frameon=False, fontsize=7)
for a in ax: a.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig(f"{FIG}/fig_s2_validation.png"); fig.savefig(f"{FIG}/fig_s2_validation.pdf")
# %% S1 versus S2: key rate per user pair, and scaling with the number of users
from physics import skr_decoy_dt, best_mu
s2p = pd.read_csv(f"{DATA}/l1s_pairs.csv"); s2i = pd.read_csv(f"{DATA}/l1s_pairs_ingaas.csv")
s2w = pd.read_csv(f"{DATA}/l1s_window.csv"); s2m = json.load(open(f"{DATA}/l1s_meta.json"))
cap = {tuple(sorted((c["src"], c["dst"]))): c for c in relay["capacity"]["key_rate_aware"]}
rows = []
for _, r in s2p.iterrows():
    k = tuple(sorted((r.src, r.dst))); c = cap[k]
    rows.append(dict(pair=f"{k[0]}–{k[1]}", hops_s1=len(c["path"]) - 1, s1=c["e2e_rate"], s2=r.skr, s2_ci=r.skr_ci95, qber_s2=r.qber, capture_s2=r.capture))
cmp_ = pd.DataFrame(rows); cmp_.to_csv(f"{DATA}/compare_pairs.csv", index=False)
# S1 variants from the validated analytical model (signal intensity optimised), equal sharing of each hub link
DETS = {"snspd": dict(eta_d=0.8, dark=100.0, dead_s=20e-9), "ingaas": dict(eta_d=0.2, dark=500.0, dead_s=10e-6)}
arms = topo["arms_km"]; hub = topo.get("s1", {}).get("hub", "A"); users = sorted(arms)
def s1_pairs(det, freq):
    link = {}
    for u in users:
        if u == hub: continue
        L = arms[u]; kw = dict(freq=freq, **DETS[det])
        link[u] = skr_decoy_dt(L, mu=best_mu(L, **kw), **kw)[0]
    load = len(users) - 1
    out = {}
    for x in range(len(users)):
        for y in range(x + 1, len(users)):
            u, v = users[x], users[y]
            out[f"{u}–{v}"] = min(link[w] / load for w in (u, v) if w != hub)
    return out, link
s1_an = {(d, f): s1_pairs(d, f) for d in DETS for f in (80e6, 1e9)}
AUTH, KEY = 256.0, 256.0
def max_demand(min_pair_bps): return max((min_pair_bps - AUTH) / KEY, 0.0)
CONF = []   # configurations compared in the paper
def add(name, scen, det, slot_ns, pairs_bps, source):
    v = np.array(list(pairs_bps)); CONF.append(dict(config=name, scenario=scen, detector=det, slot_ns=slot_ns, total_bps=float(v.sum()),
                                                    min_pair_bps=float(v.min()), max_pair_bps=float(v.max()), max_demand_keys_s=max_demand(v.min()), source=source))
add("S1, SNSPD, 80 MHz", "S1", "snspd", 12.5, cmp_.s1, "SeQUeNCe + QuNetSim (simulated)")
add("S1, SNSPD, 1 GHz", "S1", "snspd", 1.0, s1_an[("snspd", 1e9)][0].values(), "analytical model")
add("S1, InGaAs, 80 MHz", "S1", "ingaas", 12.5, s1_an[("ingaas", 80e6)][0].values(), "analytical model")
add("S1, InGaAs, 1 GHz", "S1", "ingaas", 1.0, s1_an[("ingaas", 1e9)][0].values(), "analytical model")
add(f"S2, SNSPD, {s2m['main']['tau_ns']:g} ns", "S2", "snspd", s2m["main"]["tau_ns"], cmp_.s2, "L1S Monte Carlo (simulated)")
add(f"S2, InGaAs, {s2m['ingaas']['tau_ns']:g} ns", "S2", "ingaas", s2m["ingaas"]["tau_ns"], s2i.skr, "L1S Monte Carlo (simulated)")
conf = pd.DataFrame(CONF); conf.to_csv(f"{DATA}/configs.csv", index=False)
an_main = s1_an[("snspd", 80e6)][0]
s1_an_check = float(np.mean([abs(an_main[p]/v - 1) for p, v in zip(cmp_.pair, cmp_.s1)]))
sc = pd.read_csv(f"{DATA}/l1s_scaling.csv")
mean_link = float(np.mean([l["skr"] for l in links]))
from matplotlib.ticker import FixedLocator, NullLocator, FuncFormatter
fig, ax = plt.subplots(1, 2, figsize=(7.2, 3.0), dpi=300, gridspec_kw={"width_ratios": [1.7, 1]})
x = np.arange(len(cmp_)); bw = 0.38
ax[0].bar(x - bw/2, cmp_.s1/1e3, bw, color="#1F4E79", label="S1: BB84, trusted relay via A")
ax[0].bar(x + bw/2, cmp_.s2/1e3, bw, color="#C55A11", hatch="//", edgecolor="white", lw=0.3, yerr=cmp_.s2_ci/1e3, capsize=1.5, error_kw=dict(lw=0.6), label="S2: one pair source, direct BBM92")
ax[0].set_xticks(x, cmp_.pair, fontsize=6.5, rotation=90)
ax[0].set_ylabel("Key rate per pair (kbit/s)"); ax[0].legend(frameon=False, fontsize=7, loc="upper right")
ax[0].set_ylim(0, 1.25*max(cmp_.s1.max(), cmp_.s2.max())/1e3)
ax[0].set_title("(a) all 15 user pairs served concurrently (SNSPD)", fontsize=8, loc="left")
N = sc.n_users.values
ax[1].loglog(N, sc.mean_pair_skr/1e3, "s-", color="#C55A11", ms=4, label="S2 (simulated)")
ax[1].loglog(N, mean_link/(N - 1)/1e3, "o-", color="#1F4E79", ms=4, label="S1 (mean link rate / (N−1))")
ax[1].set_xlabel("Number of users N"); ax[1].set_ylabel("Mean key rate per pair (kbit/s)")
ax[1].xaxis.set_major_locator(FixedLocator(list(N))); ax[1].xaxis.set_minor_locator(NullLocator()); ax[1].set_xticklabels([str(n) for n in N])
ax[1].yaxis.set_major_locator(FixedLocator([100, 200, 500, 1000, 2000, 5000])); ax[1].yaxis.set_minor_locator(NullLocator())
ax[1].yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
ax[1].legend(frameon=False, fontsize=7); ax[1].set_title("(b) scaling with users", fontsize=8, loc="left")
for a in ax: a.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig(f"{FIG}/fig_pairs.png"); fig.savefig(f"{FIG}/fig_pairs.pdf")
# %% Sensitivity to timing resolution and detector class (total network key rate)
fig, ax = plt.subplots(figsize=(3.6, 3.6), dpi=300)
for det, mk, ls, lab in (("snspd", "s", "-", "S2, SNSPD (simulated)"), ("ingaas", "D", "-", "S2, InGaAs SPAD (simulated)")):
    d = s2w[s2w.detector == det].sort_values("tau_ns")
    ax.loglog(d.tau_ns, d.total_skr/1e6, mk+ls, color="#C55A11", ms=4, mfc="white" if det == "ingaas" else "#C55A11", label=lab)
for det, mk, lab in (("snspd", "o", "S1, SNSPD"), ("ingaas", "^", "S1, InGaAs SPAD")):
    y = [conf[(conf.scenario == "S1") & (conf.detector == det) & (conf.slot_ns == s)].total_bps.iloc[0]/1e6 for s in (12.5, 1.0)]
    ax.loglog([12.5, 1.0], y, mk+"--", color="#1F4E79", ms=4, mfc="white" if det == "ingaas" else "#1F4E79", label=lab + " (12.5 ns: sim., 1 ns: model)" if det == "snspd" else lab + " (model)")
need = 15*(20*KEY + AUTH)/1e6
ax.axhline(need, color="#6B6B6B", lw=0.8, ls=":"); ax.text(0.2, need*1.25, "15 pairs × 20 keys/s + auth.", fontsize=6.5, color="#6B6B6B")
ax.set_xlabel("Pulse period (S1) / window (S2), ns"); ax.set_ylabel("Total network key rate (Mbit/s)")
ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}")); ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
ax.set_xlim(0.18, 18); ax.set_ylim(1e-3, 200); ax.legend(frameon=False, fontsize=6.3, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=1); ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig(f"{FIG}/fig_sens.png"); fig.savefig(f"{FIG}/fig_sens.pdf")
# %% KMS: share of encryptor key requests served
kd = pd.read_csv(f"{DATA}/kms_demand.csv"); ko = pd.read_csv(f"{DATA}/kms_outage.csv")
fig, ax = plt.subplots(figsize=(3.5, 2.6), dpi=300)
for scen, c, m in (("S1", "#1F4E79", "o"), ("S2", "#C55A11", "s")):
    d = kd[kd.scenario == scen]
    ax.semilogx(d.demand_keys_per_s, 100*d.served_frac, m+"-", color=c, ms=4, label=f"{scen}: all pairs")
    ax.semilogx(d.demand_keys_per_s, 100*d.min_pair_frac, m+"--", color=c, ms=3, mfc="white", label=f"{scen}: worst pair")
ax.set_xlabel("Demand per pair (256-bit keys/s)"); ax.set_ylabel("Requests served (%)"); ax.set_ylim(0, 105)
ax.legend(frameon=False, fontsize=6.5, loc="lower left"); ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig(f"{FIG}/fig_kms.png"); fig.savefig(f"{FIG}/fig_kms.pdf")
# %% Cost
import cost as cm
CC = [("S1", "snspd", "S1, SNSPD, 80 MHz"), ("S1", "ingaas", "S1, InGaAs, 80 MHz"), ("S2", "snspd", f"S2, SNSPD, {s2m['main']['tau_ns']:g} ns"), ("S2", "ingaas", f"S2, InGaAs, {s2m['ingaas']['tau_ns']:g} ns")]
costs = {lab: {lv: cm.scenario_cost(s, 6, lv, d) for lv in ("low", "central", "high")} for s, d, lab in CC}
tot = {lab: float(conf[conf.config == lab].total_bps.iloc[0]) for _, _, lab in CC}
GROUP = {"SNSPD at hub (one cryostat)": "detectors", "SNSPD per user": "detectors", "SPAD units at hub": "detectors", "SPAD units per user": "detectors",
         "BB84 transmitters": "transmitters / pair source + WDM", "entangled-pair source": "transmitters / pair source + WDM",
         "WDM multiplexing unit": "transmitters / pair source + WDM", "receiver optics at hub": "receiver optics",
         "receiver optics (all users)": "receiver optics", "time tagging and sync": "time tagging, sync",
         "KMS (all nodes)": "KMS", "trusted-node protection": "trusted-node protection", "integration and commissioning": "integration, commissioning"}
order = ["detectors", "transmitters / pair source + WDM", "receiver optics", "time tagging, sync", "KMS", "trusted-node protection", "integration, commissioning"]
gcol = dict(zip(order, ["#4D4D4D", "#2E75B6", "#9DC3E6", "#BF9000", "#548235", "#C00000", "#BFBFBF"]))
ghatch = dict(zip(order, ["", "", "//", "", "..", "xx", ""]))
xl = ["S1\nSNSPD", "S1\nInGaAs", "S2\nSNSPD", "S2\nInGaAs"]
fig, ax = plt.subplots(1, 2, figsize=(7.2, 3.0), dpi=300, gridspec_kw={"width_ratios": [1.45, 1]})
seen = set()
for j, (_, _, lab) in enumerate(CC):
    g = {}
    for k, v in costs[lab]["central"]["items"].items(): g[GROUP[k]] = g.get(GROUP[k], 0) + v
    b = 0
    for k in order:
        v = g.get(k, 0)
        if v:
            ax[0].bar(j, v/1e3, 0.55, bottom=b/1e3, color=gcol[k], hatch=ghatch[k], edgecolor="white", lw=0.5, label=None if k in seen else k); seen.add(k); b += v
    lo, hi = costs[lab]["low"]["capex"], costs[lab]["high"]["capex"]
    ax[0].errorbar(j + 0.36, b/1e3, yerr=[[(b-lo)/1e3], [(hi-b)/1e3]], color="black", capsize=2.5, lw=0.8, fmt="none")
ax[0].set_xticks(range(4), xl, fontsize=7); ax[0].set_xlim(-0.5, 3.6); ax[0].set_ylabel("CAPEX (M$)")
ax[0].set_title("(a) CAPEX, central prices (whisker: low–high)", fontsize=8, loc="left")
h, l = ax[0].get_legend_handles_labels(); idx = sorted(range(len(l)), key=lambda q: order.index(l[q]))
ax[0].legend([h[q] for q in idx], [l[q] for q in idx], frameon=False, fontsize=6, loc="upper left", ncol=2, bbox_to_anchor=(0.0, 1.0)); ax[0].set_ylim(0, 4.2)
for j, (s, d, lab) in enumerate(CC):
    vals = [costs[lab][lv]["tco5"] / (tot[lab]/1e3) for lv in ("low", "central", "high")]
    ax[1].bar(j, vals[1], 0.55, color="#1F4E79" if s == "S1" else "#C55A11", hatch="" if d == "snspd" else "//", edgecolor="white", lw=0.3)
    ax[1].errorbar(j, vals[1], yerr=[[vals[1]-vals[0]], [vals[2]-vals[1]]], color="black", capsize=2.5, lw=0.8)
    ax[1].text(j, vals[2]*1.25, f"{vals[1]:.2g}" if vals[1] < 10 else f"{vals[1]:.0f}", ha="center", fontsize=6.5)
ax[1].set_xticks(range(4), xl, fontsize=7); ax[1].set_ylabel("5-year TCO per kbit/s of key (k$)"); ax[1].set_yscale("log")
ax[1].set_ylim(0.03, 3e3); ax[1].yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
ax[1].set_title("(b) cost per unit of total key rate", fontsize=8, loc="left")
for a in ax: a.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig(f"{FIG}/fig_cost.png"); fig.savefig(f"{FIG}/fig_cost.pdf")
# %% Memory-based extension (L1E): swapping at the hub router
def bbm92(rate, F):
    if not (F == F) or rate <= 0: return 0.0
    Q = 2*(1-F)/3
    return max(0.5*rate*(1-1.16*H2(Q)-H2(Q)), 0.0)
el = pd.read_csv(f"{DATA}/l1e_links.csv"); ee = pd.read_csv(f"{DATA}/l1e_e2e.csv")
el["key"] = [bbm92(r, f) for r, f in zip(el.pairs_per_s, el.mean_fidelity)]
ee["key"] = [bbm92(r, f) for r, f in zip(ee.pairs_per_s, ee.mean_fidelity)]
elm = el.groupby(["u", "v"], sort=False).agg(length_km=("length_km", "first"), pairs=("pairs_per_s", "mean"), fid=("mean_fidelity", "mean"), key=("key", "mean")).reset_index()
eem = ee.groupby(["src", "dst"], sort=False).agg(pairs=("pairs_per_s", "mean"), pairs_sd=("pairs_per_s", "std"), fid=("mean_fidelity", "mean"), key=("key", "mean"), path=("path", "first")).reset_index()
elm.to_csv(f"{DATA}/l1e_summary_links.csv", index=False); eem.to_csv(f"{DATA}/l1e_summary_e2e.csv", index=False)
# %% Summary numbers
km = json.load(open(f"{DATA}/kms_api_check.json"))
def sustain(scen):
    d = kd[(kd.scenario == scen) & (kd.min_pair_frac >= 0.99)]
    return float(d.demand_keys_per_s.max()) if len(d) else 0.0
summ = {"s1_link_skr_bps": {f"{l['u']}-{l['v']}": l["skr"] for l in links},
        "s1_pair_bps": dict(zip(cmp_.pair, cmp_.s1)), "s2_pair_bps": dict(zip(cmp_.pair, cmp_.s2)),
        "s1_analytic_vs_sim_mean_abs_dev": s1_an_check, "configs": CONF, "s2_meta": {k: s2m[k] for k in ("main", "ingaas", "clicks_per_s", "clicks_per_s_ingaas")},
        "kms_max_demand_all_pairs_99pct": {"S1": sustain("S1"), "S2": sustain("S2")}, "kms_api": km,
        "cost": {lab: {lv: {"capex": costs[lab][lv]["capex"], "opex": costs[lab][lv]["opex"], "tco5": costs[lab][lv]["tco5"],
                         "tco5_per_kbps": costs[lab][lv]["tco5"]/(tot[lab]/1e3)} for lv in costs[lab]} for lab in costs},
        "cost_items_central": {lab: costs[lab]["central"]["items"] for lab in costs}}
json.dump(summ, open(f"{DATA}/summary.json", "w"), indent=1, default=float)
print("figures done")
