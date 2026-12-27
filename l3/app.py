"""Layer 3 (network) service: SimQN topology and Dijkstra routing of the S1 requests."""
import json, os, sys, random, math
sys.path.insert(0, "/shared")
from fastapi import FastAPI, BackgroundTasks
import requests, uvicorn
from qns.entity.node.node import QNode
from qns.entity.qchannel.qchannel import QuantumChannel
from qns.network.route import DijkstraRouteAlgorithm

DATA = os.environ.get("DATA_DIR", "/data")
NEXT = os.environ.get("NEXT_URL", "http://qunetsim:8002/relay")
app = FastAPI(title="L3 SimQN")
METRICS = {
    "hop_count": lambda ch: 1.0,                        # equivalent to the preliminary per-km attenuation metric when alpha is identical on all links
    "total_loss_db": lambda ch: ch.loss_db,             # alpha*L + insertion loss
    "key_rate_aware": lambda ch: 1.0/ch.skr,            # time to supply one key bit on the link
}

def widest_path(names, chans, s, d):
    """Max-min (bottleneck) path on link key rate; ties broken by fewer hops, then lexicographic order."""
    best = {n: (-1.0, 0, []) for n in names}; best[s] = (math.inf, 0, [s]); done = set()
    while True:
        cand = [(b, -h, p) for n, (b, h, p) in best.items() if n not in done and b >= 0]
        if not cand: break
        b, nh, p = max(cand, key=lambda x: (x[0], x[1], [-ord(c) for c in "".join(x[2])]))
        u = p[-1]; done.add(u)
        if u == d: break
        for ch in chans:
            ends = [x.name for x in ch.node_list]
            if u not in ends: continue
            v = ends[1-ends.index(u)]
            if v in done: continue
            nb = min(b, ch.skr); nh2 = -nh + 1
            if (nb, -nh2) > (best[v][0], -best[v][1]):
                best[v] = (nb, nh2, p + [v])
    return best[d][2]

def route_set(qn, chans, requests):
    def ch_of(a, b):
        return next(c for c in chans if {x.name for x in c.node_list} == {a, b})
    def pack(path):
        hops = list(zip(path[:-1], path[1:]))
        return {"path": path, "length_km": sum(ch_of(a, b).length_km for a, b in hops),
                "loss_db": sum(ch_of(a, b).loss_db for a, b in hops)}
    allr = {}
    for m, f in METRICS.items():
        alg = DijkstraRouteAlgorithm(name=m, metric_func=f)
        alg.build(list(qn.values()), chans)
        allr[m] = [pack([n.name for n in alg.query(qn[s], qn[d])[0][2]]) for s, d in requests]
    allr["widest_path"] = [pack(widest_path(list(qn), chans, s, d)) for s, d in requests]
    use = {}; reqs = []
    for s, d in requests:
        alg = DijkstraRouteAlgorithm(name="load_aware", metric_func=lambda ch: (1 + use.get(ch.name, 0))/ch.skr)
        alg.build(list(qn.values()), chans)
        path = [n.name for n in alg.query(qn[s], qn[d])[0][2]]
        for a, b in zip(path[:-1], path[1:]):
            use[ch_of(a, b).name] = use.get(ch_of(a, b).name, 0) + 1
        reqs.append(pack(path))
    allr["load_aware"] = reqs
    return allr

def build(links):
    names = sorted({l["u"] for l in links} | {l["v"] for l in links})
    qn = {n: QNode(n) for n in names}; chans = []
    for l in links:
        if l["skr"] <= 0: continue
        ch = QuantumChannel(name=f"{l['u']}-{l['v']}", node_list=[qn[l["u"]], qn[l["v"]]], length=l["length_km"])
        ch.loss_db, ch.skr, ch.length_km = l["loss_db"], l["skr"], l["length_km"]
        chans.append(ch)
    return qn, chans

def route():
    """Paths of all user-pair requests in scenario S1 (trusted-node relay over the BB84 links). On the star topology
    of city X every request has exactly one loop-free path, so all metrics agree; the key-rate-aware Dijkstra is kept."""
    links = json.load(open(f"{DATA}/l2_links.json"))
    topo = json.load(open(f"{DATA}/topology.json"))
    qn, chans = build(links)
    alg = DijkstraRouteAlgorithm(name="key_rate_aware", metric_func=METRICS["key_rate_aware"])
    alg.build(list(qn.values()), chans)
    def ch_of(a, b):
        return next(c for c in chans if {x.name for x in c.node_list} == {a, b})
    prim = []
    for s_, d in topo["requests"]:
        path = [n.name for n in alg.query(qn[s_], qn[d])[0][2]]
        hops = list(zip(path[:-1], path[1:]))
        prim.append({"path": path, "length_km": sum(ch_of(a, b).length_km for a, b in hops),
                     "loss_db": sum(ch_of(a, b).loss_db for a, b in hops)})
    out = {"primary": prim, "all": {"key_rate_aware": prim}}
    json.dump(out, open(f"{DATA}/l3_routes.json", "w"), indent=1)
    if NEXT != "none":
        requests.post(NEXT, json={"routes": "l3_routes.json"}, timeout=10)
    return out

@app.post("/route")
def route_ep(bg: BackgroundTasks):
    bg.add_task(route); return {"status": "started"}

@app.get("/health")
def health(): return {"ok": True}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001, log_level="warning")
