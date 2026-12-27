"""Indicative cost model for scenarios S1 (trusted-node BB84 hub) and S2 (one entangled-pair source, WDM).
Prices in thousands of US dollars (k$), as (low, central, high). 'src' tags: published figure or explicit assumption.
The dark fibre is already installed and the two scenarios use the same arms, so fibre is excluded from both."""
PRICES = {
    # key: (low, central, high, source)
    "snspd_4ch":      (100, 200, 250, "van Haagen et al. 2026 (200 k$ per four-channel system with one cryostat); range after Pittaluga et al."),
    "snspd_extra_ch": (5, 10, 20, "assumption: added channel in an existing cryostat"),
    "pair_source":    (35, 35, 150, "van Haagen et al. 2026 (35 k$); upper bound assumed for a rack-mounted telecom source"),
    "wdm_mux":        (5, 10, 20, "assumption: passive DWDM multiplexing unit for 30 channels"),
    "bb84_tx":        (40, 60, 100, "assumption, consistent with ~200 k$ per commercial DV-QKD pair (Tasdighi & Alleaume 2026)"),
    "rx_optics":      (10, 20, 40, "assumption: analyser optics, polarisation control, electronics per receiver"),
    "timetag_sync":   (10, 15, 30, "assumption: time tagger and clock distribution per S2 user"),
    "kms_node":       (10, 25, 50, "assumption: KMS server and HSM per node"),
    "hub_security":   (20, 50, 100, "assumption: physical protection of the trusted node in S1"),
    "spad_2ch":       (15, 25, 50, "assumption: free-running InGaAs/InP SPAD unit with two detectors, no cryostat"),
}
OPEX = {
    "maintenance_frac":  (0.08, 0.10, 0.15, "assumption: share of hardware CAPEX per year"),
    "cryostat_kw":       (1.5, 2.5, 3.5, "assumption: compressor power per cryostat"),
    "spad_kw":           (0.03, 0.05, 0.1, "assumption: power per SPAD unit"),
    "electricity_per_kwh": (0.15, 0.20, 0.30, "assumption: $/kWh"),
    "hub_security_yr":   (10, 20, 40, "assumption: k$/yr guarding, audit and access control at the trusted node"),
}
INTEGRATION_FRAC = (0.10, 0.15, 0.25)   # assumption: engineering and commissioning share of equipment

def snspd_cost(channels, k):
    base = PRICES["snspd_4ch"][k]
    return base + max(channels - 4, 0) * PRICES["snspd_extra_ch"][k]

def scenario_cost(scen, n_users=6, level="central", det="snspd"):
    """scen S1 (hub, n_users-1 BB84 links, two detectors per receiver, active basis choice) or S2 (one source,
    one receiver with two detectors per user); det 'snspd' or 'ingaas' (free-running SPADs)."""
    k = {"low": 0, "central": 1, "high": 2}[level]
    items = {}; cryo = 0; spads = 0
    if scen == "S1":
        links = n_users - 1
        items["BB84 transmitters"] = links * PRICES["bb84_tx"][k]
        items["receiver optics at hub"] = links * PRICES["rx_optics"][k]
        if det == "snspd": items["SNSPD at hub (one cryostat)"] = snspd_cost(2 * links, k); cryo = 1
        else: items["SPAD units at hub"] = links * PRICES["spad_2ch"][k]; spads = links
        items["KMS (all nodes)"] = n_users * PRICES["kms_node"][k]
        items["trusted-node protection"] = PRICES["hub_security"][k]
    else:
        items["entangled-pair source"] = PRICES["pair_source"][k]
        items["WDM multiplexing unit"] = PRICES["wdm_mux"][k]
        items["receiver optics (all users)"] = n_users * PRICES["rx_optics"][k]
        if det == "snspd": items["SNSPD per user"] = n_users * snspd_cost(2, k); cryo = n_users
        else: items["SPAD units per user"] = n_users * PRICES["spad_2ch"][k]; spads = n_users
        items["time tagging and sync"] = n_users * PRICES["timetag_sync"][k]
        items["KMS (all nodes)"] = n_users * PRICES["kms_node"][k]
    equip = sum(items.values())
    items["integration and commissioning"] = INTEGRATION_FRAC[k] * equip
    capex = sum(items.values())
    hw = equip - (PRICES["hub_security"][k] if scen == "S1" else 0)
    kw = cryo * OPEX["cryostat_kw"][k] + spads * OPEX["spad_kw"][k]
    opex = OPEX["maintenance_frac"][k] * hw + kw * 8.76 * OPEX["electricity_per_kwh"][k]
    if scen == "S1": opex += OPEX["hub_security_yr"][k]
    return dict(items=items, capex=capex, opex=opex, tco5=capex + 5 * opex, cryostats=cryo)
