import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
plt.rcParams.update({"font.size": 8, "font.family": "DejaVu Sans"})
fig, ax = plt.subplots(figsize=(7.2, 4.6), dpi=300); ax.set_xlim(0, 100); ax.set_ylim(0, 72); ax.axis("off")
def box(x, y, w, h, t, port, lines, fc, ec, fs=6.6):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2", fc=fc, ec=ec, lw=1.2))
    ax.text(x+w/2, y+h-1.2, t, ha="center", va="top", weight="bold", fontsize=7.4)
    ax.text(x+w/2, y+h-4.4, port, ha="center", va="top", fontsize=6.2, family="monospace", color="#333")
    ax.text(x+w/2, y+h-7.6, "\n".join(lines), ha="center", va="top", fontsize=fs, linespacing=1.3)
def arrow(p, q, rad=0.0):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=9, lw=1.1, color="#333", connectionstyle=f"arc3,rad={rad}"))
ax.add_patch(FancyBboxPatch((1, 1), 98, 64, boxstyle="round,pad=0.3,rounding_size=2", fc="#F7F9FC", ec="#1F4E79", lw=1.0, ls="--"))
ax.text(3, 64.3, "Docker host: docker compose up", fontsize=7.5, color="#1F4E79", va="top")
# physical layer: three services
box(3, 43, 17, 12.5, "L1 - SeQUeNCe", "sequence:8000", ["S1: BB84, per link"], "#DEEBF7", "#1F4E79")
box(3, 29, 17, 12.5, "L1S - BBM92 MC", "sequence-s2:8004", ["S2: one pair source,", "WDM, BBM92"], "#D9E7F5", "#2E75B6")
box(3, 15, 17, 12.5, "L1E - SeQUeNCe", "sequence-ent:8003", ["memories, swapping", "at hub (extension)"], "#EAF1F8", "#2E75B6")
box(25, 15, 15, 40.5, "L2 - QuNetSim", "qunetsim:8002", ["decoy-state", "key rate", "", "S1 trusted-node", "OTP key relay", "+ verification"], "#E2F0D9", "#548235")
box(44.5, 25, 13, 30.5, "L3 - SimQN", "simqn:8001", ["topology,", "Dijkstra paths", "for S1 requests"], "#FBE5D6", "#C55A11")
box(62, 15, 15, 40.5, "KMS", "kms:8005", ["one KMS per node", "key buffers,", "relay (S1) or", "direct keys (S2),", "ETSI GS QKD 014", "REST interface"], "#E8F5E9", "#2E7D5B")
box(81.5, 15, 15.5, 40.5, "Analysis", "jupyter:8888", ["notebook", "(nbclient),", "figures,", "validation,", "S1/S2 comparison,", "cost model"], "#EDE7F6", "#5E35B1")
ax.add_patch(FancyBboxPatch((3, 1.8), 94, 7, boxstyle="round,pad=0.3,rounding_size=1.2", fc="#FFF2CC", ec="#BF9000", lw=1.0))
ax.text(50, 6.4, "Shared named volume /data", ha="center", weight="bold", fontsize=7.4)
ax.text(50, 3.2, "topology.json | l1_*.csv | l1s_*.csv | l1e_*.csv | l2_links.json | l3_routes.json | l2_relay.json | kms_*.csv | figures/", ha="center", fontsize=5.8)
def num(x, y, k):
    ax.text(x, y, str(k), ha="center", va="center", fontsize=6.2, color="white", weight="bold",
            bbox=dict(boxstyle="circle,pad=0.25", fc="#333", ec="none"))
arrow((20.6, 49), (24.6, 49)); num(22.6, 51.6, 1)
arrow((40.6, 38), (44.1, 38)); num(42.4, 40.6, 2)
arrow((51, 56.3), (33, 56.3), rad=0.45); num(42, 61.0, 3)
arrow((40.6, 19.5), (61.6, 19.5)); num(46.5, 22.0, 4)
arrow((77.6, 38), (81.1, 38)); num(79.4, 40.6, 5)
for x in (11.5, 32.5, 69.5, 89.2):
    ax.add_patch(FancyArrowPatch((x, 14.5), (x, 9.5), arrowstyle="<|-|>", mutation_scale=8, lw=0.9, color="#BF9000"))
for x, t, c in ((11.5, "physical layer", "#1F4E79"), (32.5, "protocol", "#548235"), (51, "network", "#C55A11"), (69.5, "key management", "#2E7D5B"), (89.2, "analysis", "#5E35B1")):
    ax.text(x, 69, t, ha="center", fontsize=7, color=c)
fig.savefig("fig_architecture.png", bbox_inches="tight"); fig.savefig("fig_architecture.pdf", bbox_inches="tight")
ax.add_patch(FancyArrowPatch((51, 24.5), (51, 9.5), arrowstyle="<|-|>", mutation_scale=8, lw=0.9, color="#BF9000"))
fig.savefig("fig_architecture.png", bbox_inches="tight"); fig.savefig("fig_architecture.pdf", bbox_inches="tight")
