# Outputs of the three deployments

`A_full` (Docker, no limits), `B_lowres` (Docker, 1 CPU / 2 GB per service) and `C_native` (no Docker) were produced
from the same code and parameters. `python3 hashout.py runs/<run>` prints SHA-256 hashes; they are identical for
all three runs (see the top-level README). Figures in `A_full/figures` are the ones used in the article.

| File | Service | Content |
|---|---|---|
| `topology.json` | input | anonymised plant: distribution point P, sites A–F, arm lengths (km), requests |
| `l1_links.csv`, `l1_sweep.csv`, `l1_meta.json` | L1 (SeQUeNCe) | S1 BB84 links; 1–100 km validation sweep (mean ± 95 % CI, 5 seeds) |
| `validation_stats.json` | analysis | L1 deviation from the analytical model |
| `l2_links.json`, `l2_relay.json` | L2 (QuNetSim) | decoy-state secret key rate per link; OTP relay results, per-request capacity |
| `l3_routes.json` | L3 (SimQN) | paths of the S1 requests |
| `l1s_validation.csv` | L1S | Monte Carlo vs Ma–Fung–Lo, one channel pair |
| `l1s_scan.csv`, `l1s_window.csv` | L1S | pair-rate scan for each coincidence window and detector class; best point of each |
| `l1s_pairs.csv`, `l1s_pairs_ingaas.csv` | L1S | S2 per-pair rates (SNSPD 0.5 ns; InGaAs best window), 5 seeds |
| `l1s_scaling.csv`, `l1s_meta.json` | L1S | 2–10 users; parameters, click rates, run time |
| `kms_demand.csv`, `kms_outage.csv`, `kms_api_check.json`, `kms_meta.json` | KMS | share of requests served vs demand; outages; ETSI 014-style API check |
| `l1e_*.csv`, `l1e_meta.json` | L1E (appendix) | memory-based extension: links and end-to-end requests |
| `compare_pairs.csv`, `configs.csv`, `summary.json` | analysis | S1 vs S2 per pair, all configurations, cost results |
| `analysis.ipynb`, `figures/` | analysis | executed notebook and figures |
| `timing.json`, `docker_stats.txt`, `native_rss_mb.txt`, `*.log` | run scripts | run time, memory samples, service logs |
