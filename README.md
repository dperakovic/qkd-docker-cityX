# Containerized multi-layer QKD network simulation: trusted-node BB84 vs one shared entangled-photon source

Reproduction package for: Cvitić, Peraković, Bošnjak, *Trusted-Node BB84 or One Shared Entangled-Photon Source? A Reproducible Containerized Simulation Study for a New Metropolitan Dark-Fibre Plant* (submitted to Quantum Reports).

Scenario: an anonymised newly installed dark-fibre star in "city X" (distribution point P, user sites A–F, arms 0, 0.6, 1.065, 8.823, 8.946, 13.61 km; `shared/topology.json`). Site names and locations are withheld.
- **S1**: decoy-state BB84 links B–F → trusted hub A, key relay through A.
- **S2**: one polarisation-entangled pair source + WDM at P (untrusted), direct BBM92 for all 15 user pairs.

Repository: https://github.com/dperakovic/qkd-docker-cityX · Archived version 1.0.0: https://doi.org/10.5281/zenodo.25695147

## Services
| Service | Function | Port | Code |
|---|---|---|---|
| sequence | L1: BB84 per link, S1 (SeQUeNCe 1.3.1) | 8000 | `l1/app.py` |
| sequence-s2 | L1S: event-driven Monte Carlo of a shared-source BBM92 network (coincidence window, jitter, dispersion, dead time), S2; window × detector-class grid; validation vs Ma–Fung–Lo | 8004 | `l1s/` |
| sequence-ent | L1E: memories + entanglement swapping at the hub (extension; SeQUeNCe) | 8003 | `l1e/app.py` |
| qunetsim | L2: decoy-state key rate, trusted-node OTP relay (QuNetSim) | 8002 | `l2/app.py` |
| simqn | L3: key-rate-aware Dijkstra paths (SimQN/qns) | 8001 | `l3/app.py` |
| kms | KMS: key buffers, encryptor demand, outages; ETSI GS QKD 014-style REST | 8005 | `kms/app.py` |
| jupyter | analysis, figures, S1 analytical variants (1 GHz, InGaAs), cost model with detector class | 8888 | `viz/`, `shared/cost.py`, `shared/physics.py` |

Chain: L1 → L2 `/process` → L3 `/route` → L2 `/relay` → KMS `/run` (waits for L1S) → analysis `/render` (waits for L1E, L1S, KMS).

## Run
```
./build_base.sh            # once: base image qkd-base:1.0 (no registry access)
# or, with registry access: docker build -t qkd-base:1.0 base/
docker compose build
./run_pipeline.sh runs/A_full                               # full resources
./run_pipeline.sh runs/B_lowres docker-compose.lowres.yml   # 1 CPU / 2 GB per service
./run_native.sh runs/C_native                               # same services without Docker
python3 hashout.py runs/A_full                              # SHA-256 of outputs
```

## Reproducibility notes
- SeQUeNCe's BB84 draws bases/bits from the global NumPy RNG, owner-less entities fall back to an unseeded `default_rng()`, and the kernel uses Python `random`: all three are seeded from the link seed (monkey-patch of `sequence.kernel.entity.default_rng`).
- L1E and L1S run each experiment in a separate process (`python3 -c "import app; app.run_all()"`); from a web-service worker thread SeQUeNCe's Barrett–Kok protocol fails with "Invalid eg emit times".
- Prices in `shared/cost.py` are indicative; sources and assumptions are listed in the paper (Table 3).

## Measured on the test host (2 vCPU, Docker Engine 29.10.2; single runs)
| | A Docker | B Docker 1 CPU | C native |
|---|---|---|---|
| End-to-end (s) | 1627 | 1625 | 1539 |
| Peak memory (GB) | 1.10 | 1.10 | 1.37 |

## Expected output hashes (SHA-256, first 16 hex digits; identical in runs A, B and C)
| File | Hash |
|---|---|
| `l1_links.csv` | `5c9ce330d79396b1` |
| `l1_sweep.csv` | `f437e845e5d5714e` |
| `l2_links.json` | `009f5c33dd7dca89` |
| `l3_routes.json` | `24b553efca20eea3` |
| `l2_relay(minus wall time)` | `6778d66659796212` |
| `l1e_links.csv` | `c98891e01b3a38c8` |
| `l1e_e2e.csv` | `666e4efb04dca7fc` |
| `l1s_validation.csv` | `67daef205ed33164` |
| `l1s_scan.csv` | `40ddbe1c94de079a` |
| `l1s_window.csv` | `aeda0851b17c7edb` |
| `l1s_pairs.csv` | `062ff7d0ef8ef5c8` |
| `l1s_pairs_ingaas.csv` | `4c7664b36c1979e0` |
| `l1s_scaling.csv` | `ca9cf629d24162cd` |
| `kms_demand.csv` | `94845a3565e96c8c` |
| `kms_outage.csv` | `8010680a4e4c7f10` |
| `kms_api_check.json` | `b9adb88adb83f262` |

## Licence
Code: MIT (`LICENSE`). Input topology, outputs, figures and article source (`runs/`, `paper/`): CC BY 4.0 (`LICENSE-DATA`).

## Citation
See `CITATION.cff`.
