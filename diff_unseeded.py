"""Reproduces the non-determinism figures of Section 4.4 from two runs made before full RNG seeding
(runs/run1: containers, full resources; runs/run2_lowres: containers, 1 CPU)."""
import csv, json
a = list(csv.DictReader(open("runs/run1/l1_links.csv"))); b = list(csv.DictReader(open("runs/run2_lowres/l1_links.csv")))
dr = [abs(float(x["sifted_rate"])/float(y["sifted_rate"])-1) for x, y in zip(a, b)]
dq = [abs(float(x["qber"])-float(y["qber"])) for x, y in zip(a, b)]
la = json.load(open("runs/run1/l2_links.json")); lb = json.load(open("runs/run2_lowres/l2_links.json"))
ds = [abs(x["skr"]/y["skr"]-1) for x, y in zip(la, lb)]
print(f"sifted rate: max {max(dr):.4f}, mean {sum(dr)/len(dr):.4f}; QBER max abs {max(dq):.5f}; SKR max {max(ds):.4f}")
