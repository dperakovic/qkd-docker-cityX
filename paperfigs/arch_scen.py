import math
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Circle
plt.rcParams.update({'font.size': 8, 'axes.titlesize': 9, 'axes.labelsize': 9, 'legend.fontsize': 7, 'savefig.dpi': 400, 'savefig.bbox': 'tight', 'pdf.fonttype': 42})
def panel_letter(ax, l, dx=-0.02, dy=1.0):
    ax.text(dx, dy, l, transform=ax.transAxes, fontweight='bold', fontsize=10, va='bottom')

QC = "#1F4E79"; TRUST = "#B4462B"; KMSC = "#2E7D5B"; GREY = "#6B6B6B"
arms = {"A": 0.0, "B": 0.6, "C": 1.065, "D": 8.823, "E": 8.946, "F": 13.61}
pos = {"A": (-2.7, 1.05), "B": (0.2, 1.75), "C": (-3.2, -0.85), "D": (3.15, 0.9), "E": (2.6, -1.45), "F": (-0.6, -1.95)}
P = (0.0, 0.0)

LAYER_FC = ["#CFE0F3", "#BFE3CC", "#E6E6E6"]     # quantum, KMS, application: different hue and lightness
def node(ax, n, lines, trusted=False):
    x, y = pos[n]; w, h = 2.3, 0.96; lw_ = 0.55
    ax.add_patch(FancyBboxPatch((x - w/2, y - h/2), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc="#FBEAE5" if trusted else "white", ec=TRUST if trusted else "#333333",
                                lw=1.8 if trusted else 0.8, zorder=3))
    ax.text(x - w/2 + 0.12, y, n, ha="left", va="center", fontsize=9, weight="bold", zorder=4)
    bw = w - 0.55; bx = x - w/2 + 0.45
    for k, (t, fc) in enumerate(zip(lines, LAYER_FC)):
        by = y + h/2 - 0.06 - (k + 1) * 0.28
        ax.add_patch(plt.Rectangle((bx, by), bw, 0.26, fc=fc, ec="#555555", lw=lw_, zorder=4))
        ax.text(bx + bw/2, by + 0.13, t, ha="center", va="center", fontsize=7, color="black", zorder=5)

def fibre(ax, n, style="-", color="#999999", label=True):
    x, y = pos[n]
    ax.plot([P[0], x], [P[1], y], style, color=color, lw=1.4, zorder=1)
    if label and arms[n] > 0:
        mx, my = 0.45*x, 0.45*y
        ax.text(mx, my, (f"{arms[n]:g} km" if arms[n] > 0 else "0 km (co-located)"), fontsize=7, color=GREY, ha="center", va="center",
                bbox=dict(fc="white", ec="none", pad=0.4), zorder=2)

fig, axs = plt.subplots(2, 1, figsize=(7.2, 6.6))
for ax in axs:
    ax.set_xlim(-4.6, 4.6); ax.set_ylim(-2.6, 2.75); ax.set_aspect("equal"); ax.axis("off")

# (a) S1: trusted-node BB84 hub at A
ax = axs[0]
for n in pos: fibre(ax, n)
ax.add_patch(Circle(P, 0.13, fc="white", ec="#333333", lw=0.9, zorder=3))
ax.text(P[0] - 0.22, P[1] + 0.05, "P", fontsize=9, weight="bold", color=GREY, ha="right", va="bottom")
node(ax, "A", ["5 × BB84 Rx", "KMS + key relay", "encryptor"], trusted=True)
for n in "BCDEF": node(ax, n, ["BB84 Tx", "KMS", "encryptor"])
ax.text(-4.1, 2.72, "S1: decoy-state BB84 from hub A; keys between B–F are relayed through trusted node A",
        fontsize=8, ha="left", va="top")
panel_letter(ax, "a", dx=-0.02, dy=1.0)

# (b) S2: one entangled-pair source at P, wavelength-multiplexed
ax = axs[1]
for n in pos: fibre(ax, n)
ax.add_patch(FancyBboxPatch((P[0] - 1.25, P[1] - 0.32), 2.5, 0.64, boxstyle="round,pad=0.02,rounding_size=0.08",
                            fc="#EAF1F8", ec=QC, lw=1.2, zorder=3))
ax.text(P[0], P[1] + 0.08, "P: pair source + WDM", fontsize=7, ha="center", va="center", color=QC, zorder=4)
ax.text(P[0], P[1] - 0.14, "untrusted, holds no key", fontsize=7, ha="center", va="center", color=GREY, zorder=4)
for n in "ABCDEF": node(ax, n, ["BBM92 Rx", "KMS", "encryptor"])
ax.text(-4.1, 2.72, "S2: one entangled-pair source at P shared by all users; every pair keys directly",
        fontsize=8, ha="left", va="top")
panel_letter(ax, "b", dx=-0.02, dy=1.0)

# shared legend
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
h = [Line2D([], [], color="#999999", lw=1.4, label="dark fibre (arm from P)"),
     Patch(fc="#FBEAE5", ec=TRUST, lw=1.6, label="trusted node (holds relayed keys)"),
     Patch(fc=LAYER_FC[0], ec="#555555", lw=0.55, label="quantum layer (QKD device)"),
     Patch(fc=LAYER_FC[1], ec="#555555", lw=0.55, label="key management system (KMS)"),
     Patch(fc=LAYER_FC[2], ec="#555555", lw=0.55, label="application: encryptor (ETSI 014 client)"),
     Line2D([], [], color=KMSC, ls="--", lw=1, label="KMS–KMS: authenticated classical link (not drawn)")]
fig.legend(handles=h, loc="lower center", ncols=3, frameon=False, fontsize=7, bbox_to_anchor=(0.5, -0.01))
fig.subplots_adjust(hspace=0.02, bottom=0.1)
fig.savefig("fig_scenarios.png")
fig.savefig("fig_scenarios.pdf")
