"""Monte Carlo model of a wavelength-multiplexed BBM92 network with one entangled-pair source (scenario S2).

Time is divided into coincidence windows of width tau_c (bin rate f = 1/tau_c). Every user pair (i, j) owns one channel
pair of the source; in each window the channel emits n photon pairs with the thermal two-mode SPDC statistics of
Ma, Fung & Lo (2007), P(n) = (n+1) lambda^n / (1+lambda)^(n+2). Each user has one polarisation analyser with active
basis choice and two threshold detectors that receives the photons of all channels addressed to that user, so accidental
coincidences between channels, dark counts and detector dead time are included. Timing spread (detector jitter and
chromatic dispersion) is represented by a per-pair capture probability: a photon of user j that falls outside the
window of its partner is registered in the next window with a random outcome. A coincidence between users i and j is a
window in which both register an event; windows in which a user's event coincides with more than one partner are
discarded, so that no raw bit is used in two keys.

The simulation is event driven: only non-empty windows and dark counts are generated (geometric gaps), and each user's
basis in a window is a keyed hash of the window index, so that it is the same for every channel and for dark counts."""
import numpy as np
from math import erf, sqrt

H2 = lambda x: 0.0 if x <= 0 or x >= 1 else float(-x*np.log2(x) - (1-x)*np.log2(1-x))
_M1, _M2, _G = np.uint64(0xBF58476D1CE4E5B9), np.uint64(0x94D049BB133111EB), np.uint64(0x9E3779B97F4A7C15)

def _hash_bit(b, key):
    """splitmix64 of window index b with key -> one pseudo-random bit per window (vectorised, deterministic)."""
    with np.errstate(over="ignore"):
        x = b.astype(np.uint64) * _G + np.uint64(key)
        x = (x ^ (x >> np.uint64(30))) * _M1
        x = (x ^ (x >> np.uint64(27))) * _M2
        x = x ^ (x >> np.uint64(31))
    return (x >> np.uint64(63)).astype(np.int8)

def _positions(rng, p, nb):
    """sorted indices of a Bernoulli(p) process on nb windows, by geometric gaps"""
    if p <= 0: return np.zeros(0, np.int64)
    m = int(nb * p * 1.05 + 10 * np.sqrt(nb * p) + 20)
    pos = np.cumsum(rng.geometric(p, m).astype(np.int64)) - 1
    while pos[-1] < nb:
        pos = np.concatenate([pos, pos[-1] + np.cumsum(rng.geometric(p, m).astype(np.int64))])
    return pos[pos < nb]

def sample_nonempty(rng, lam, nb, nmax=12):
    """windows with >= 1 pair and their pair numbers, thermal two-mode statistics (mean 2*lam)"""
    n = np.arange(nmax + 1)
    pn = (n + 1) * lam**n / (1 + lam)**(n + 2); pn[-1] = max(0.0, 1.0 - pn[:-1].sum()); pn = pn / pn.sum()
    b = _positions(rng, 1.0 - pn[0], nb)
    cond = pn[1:] / pn[1:].sum()
    return b, rng.choice(np.arange(1, nmax + 1), size=b.size, p=cond)

def _dead_time(t, dt):
    """non-paralysable dead time on sorted window indices; Python loop only inside clusters of close events"""
    gap = np.diff(t)
    close = np.concatenate([[False], gap < dt])          # event closer than dt to its raw predecessor
    if not close.any(): return t
    keep = np.ones(t.size, bool)
    idx = np.nonzero(close)[0]
    # clusters: runs of consecutive 'close' events, each preceded by an event that is certainly kept or decided
    starts = idx[np.concatenate([[True], np.diff(idx) > 1])]
    ends = idx[np.concatenate([np.diff(idx) > 1, [True]])]
    tl = t.tolist()
    for s0, e0 in zip(starts.tolist(), ends.tolist()):
        last = tl[s0 - 1] if keep[s0 - 1] else None
        if last is None:                                   # predecessor removed: find last kept before cluster
            q = s0 - 1
            while not keep[q]: q -= 1
            last = tl[q]
        for q in range(s0, e0 + 1):
            if tl[q] - last >= dt: last = tl[q]
            else: keep[q] = False
    return t[keep]

def capture_prob(tau_c_s, fwhm_s):
    """share of a Gaussian coincidence peak of the given FWHM that falls inside a window of width tau_c"""
    if fwhm_s <= 0: return 1.0
    sigma = fwhm_s / 2.3548
    return erf(tau_c_s / (2 * sqrt(2) * sigma))

def simulate(arms_db, pairs, lam, p, T, seed, dead_ns=20.0, discard_multi=True, capture=None):
    """arms_db: {user: loss in dB from source to analyser}; pairs: list of (i, j); p: freq (window rate), eta_d,
    dark (cps), pol_err; capture: {(i, j): probability that j's photon falls in i's window} (default 1).
    Returns per-pair coincidence and sifted rate, QBER and asymptotic key rate, and click rates per user."""
    rng = np.random.default_rng(seed)
    f = p["freq"]; nb = int(round(T * f)); eta_d = p["eta_d"]; ed = p["pol_err"]
    pd = p["dark"] / f
    users = sorted(arms_db)
    keys = {u: int(rng.integers(1, 2**62)) for u in users}
    eta = {u: 10**(-arms_db[u]/10) * eta_d for u in users}
    det = {u: [[], []] for u in users}
    for (i, j) in pairs:
        b, n = sample_nonempty(rng, lam, nb)
        k = np.floor(rng.random(b.size) * (n + 1)).astype(np.int64)
        same = _hash_bit(b, keys[i]) == _hash_bit(b, keys[j])
        i0 = rng.binomial(k, eta[i]); i1 = rng.binomial(n - k, eta[i])
        j0src = np.where(same, rng.binomial(k, 1 - ed) + rng.binomial(n - k, ed), rng.binomial(n, 0.5))
        j0 = rng.binomial(j0src, eta[j]); j1 = rng.binomial(n - j0src, eta[j])
        pw = 1.0 if capture is None else capture.get((i, j), 1.0)
        if pw < 1.0:                                    # photons outside the window land in the next one, random outcome
            j0in = rng.binomial(j0, pw); j1in = rng.binomial(j1, pw)
            out = (j0 - j0in) + (j1 - j1in)
            bo = b[out > 0] + 1; ro = rng.integers(0, 2, bo.size)
            det[j][0].append(bo[ro == 0]); det[j][1].append(bo[ro == 1])
            j0, j1 = j0in, j1in
        det[i][0].append(b[i0 > 0]); det[i][1].append(b[i1 > 0])
        det[j][0].append(b[j0 > 0]); det[j][1].append(b[j1 > 0])
    dt = max(int(np.ceil(dead_ns * 1e-9 * f)), 1) if dead_ns > 0 else 0
    events = {}; clicks_per_s = {}
    for u in users:
        acc = []
        for d in range(2):
            t = np.unique(np.concatenate(det[u][d] + [_positions(rng, pd, nb)]))
            t = t[t < nb]
            if dt > 1 and t.size > 1:
                t = _dead_time(t, dt)
            acc.append(t)
        clicks_per_s[u] = (acc[0].size + acc[1].size) / T
        allb = np.union1d(acc[0], acc[1])
        c0 = np.isin(allb, acc[0]); c1 = np.isin(allb, acc[1])
        bit = np.where(c0 & c1, rng.integers(0, 2, allb.size), c1.astype(int))   # double click -> random bit
        events[u] = (allb, _hash_bit(allb, keys[u]), bit)
    commons = {pr: np.intersect1d(events[pr[0]][0], events[pr[1]][0], assume_unique=True) for pr in pairs}
    multi = {}
    for u in users:
        cs = [c for pr, c in commons.items() if u in pr]
        allc = np.concatenate(cs) if cs else np.zeros(0, np.int64)
        v, cnt = np.unique(allc, return_counts=True)
        multi[u] = v[cnt > 1]                                # windows where u coincides with >1 partner
    out = {}
    for (i, j) in pairs:
        ti, bi, xi = events[i]; tj, bj, xj = events[j]
        common, ii, jj = np.intersect1d(ti, tj, assume_unique=True, return_indices=True)
        if discard_multi and common.size:
            ok = ~(np.isin(common, multi[i]) | np.isin(common, multi[j]))
            ii, jj = ii[ok], jj[ok]
        s = bi[ii] == bj[jj]
        n_sift = int(s.sum()); n_err = int((xi[ii][s] != xj[jj][s]).sum())
        E = n_err / n_sift if n_sift else 0.5
        R_sift = n_sift / T
        out[(i, j)] = dict(coinc_per_s=ii.size / T, sifted_rate=R_sift, qber=E, n_sifted=n_sift,
                           skr=max(R_sift * (1 - 1.16 * H2(E) - H2(E)), 0.0) if n_sift else 0.0)
    return out, clicks_per_s

def mfl_analytic(eta_a, eta_b, lam, p, n_det=2, f_ec=1.16):
    """Ma, Fung & Lo (2007) gain and QBER with Y0 = n_det * dark probability per party; key rate per second."""
    Y0a = Y0b = n_det * p["dark"] / p["freq"]; ed = p["pol_err"]
    a = 1 + eta_a*lam; b = 1 + eta_b*lam; c = 1 + eta_a*lam + eta_b*lam - eta_a*eta_b*lam
    Q = 1 - (1-Y0a)/a**2 - (1-Y0b)/b**2 + (1-Y0a)*(1-Y0b)/c**2
    EQ = 0.5*Q - 2*(0.5-ed)*eta_a*eta_b*lam*(1+lam)/(a*b*c)
    E = EQ/Q
    return dict(sifted_rate=0.5*p["freq"]*Q, qber=E, skr=max(0.5*p["freq"]*Q*(1-f_ec*H2(E)-H2(E)), 0.0))
