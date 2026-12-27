import hashlib, json, sys, os
d = sys.argv[1]; out = {}
for f in ["l1_links.csv", "l1_sweep.csv", "l2_links.json", "l3_routes.json"]:
    out[f] = hashlib.sha256(open(os.path.join(d, f), "rb").read()).hexdigest()[:16]
r = json.load(open(os.path.join(d, "l2_relay.json"))); r.pop("relay_wall_s", None)
out["l2_relay(minus wall time)"] = hashlib.sha256(json.dumps(r, sort_keys=True).encode()).hexdigest()[:16]
for f in ["l1e_links.csv", "l1e_e2e.csv", "l1s_validation.csv", "l1s_scan.csv", "l1s_window.csv", "l1s_pairs.csv", "l1s_pairs_ingaas.csv", "l1s_scaling.csv", "kms_demand.csv", "kms_outage.csv", "kms_api_check.json"]:
    p = os.path.join(d, f)
    if os.path.exists(p): out[f] = hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]
print(json.dumps(out))
