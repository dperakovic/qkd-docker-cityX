"""Shared physical model: link length, transmittance and analytical BB84 references."""
import math
import numpy as np
def haversine_km(a, b):
    R = 6371.0
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*R*math.asin(math.sqrt(h))
def H2(x):
    if x <= 0 or x >= 1: return 0.0
    return -x*math.log2(x) - (1-x)*math.log2(1-x)
def transmittance(L_km, alpha_db_km, extra_db=0.0):
    return 10**(-(alpha_db_km*L_km + extra_db)/10)
def analytic_bb84(L_km, p):
    """Expected sifted rate and QBER for the SeQUeNCe BB84 model (weak coherent source, no decoy).
    p: dict with freq, mu, eta_d, dark (cps), gate (s), pol_err, alpha, extra_db."""
    eta = transmittance(L_km, p['alpha'], p.get('extra_db',0.0)) * p['eta_d']
    pdark = p['dark'] * p['gate']
    q_sig = 1 - math.exp(-p['mu']*eta)
    Q = q_sig + 2*pdark*(1-q_sig)
    E = (p['pol_err']*q_sig + 0.5*2*pdark*(1-q_sig)) / Q
    return {'sifted_rate': 0.5*p['freq']*Q*dead_time_factor(p['freq']*Q, p.get('dead_s', 0.0)), 'qber': E, 'eta': eta}
def dead_time_factor(click_rate, dead_s, n_det=2):
    """non-paralysable dead time per detector; clicks shared equally by n_det detectors"""
    r = click_rate / n_det
    return 1.0 / (1.0 + r * dead_s)
def skr_decoy_dt(L_km, freq, mu, eta_d, dark, pol_err=0.015, alpha=0.2, extra_db=1.0, dead_s=20e-9, f_ec=1.16):
    """Asymptotic decoy-state BB84 key rate (ideal decoy estimate) with dark counts per pulse window 1/freq and
    non-paralysable detector dead time (two detectors, active basis choice). Returns (key rate, sifted rate, QBER)."""
    eta = 10**(-(alpha*L_km + extra_db)/10) * eta_d
    Y0 = 2*dark/freq
    Q = Y0 + 1 - math.exp(-eta*mu)
    E = (0.5*Y0 + pol_err*(1-math.exp(-eta*mu))) / Q
    Y1 = Y0 + eta; e1 = (0.5*Y0 + pol_err*eta) / Y1; Q1 = Y1*mu*math.exp(-mu)
    g = dead_time_factor(freq*Q, dead_s)
    r = 0.5*freq*(Q1*(1-H2(e1)) - f_ec*Q*H2(E))
    return max(r, 0.0)*g, 0.5*freq*Q*g, E
def best_mu(L_km, **kw):
    """signal intensity that maximises skr_decoy_dt"""
    return max((skr_decoy_dt(L_km, mu=m/100, **kw)[0], m/100) for m in range(2, 101))[1]
def skr_decoy(L_km, p, f_ec=1.16, mu=0.5):
    """Asymptotic decoy-state BB84 secret key rate (GLLP + infinite decoy), same hardware."""
    eta = transmittance(L_km, p['alpha'], p.get('extra_db',0.0)) * p['eta_d']
    Y0 = 2*p['dark']*p['gate']
    Qmu = Y0 + 1 - math.exp(-eta*mu)
    Emu = (0.5*Y0 + p['pol_err']*(1-math.exp(-eta*mu))) / Qmu
    Y1 = Y0 + eta
    e1 = (0.5*Y0 + p['pol_err']*eta) / Y1
    Q1 = Y1*mu*math.exp(-mu)
    r = 0.5*(Q1*(1-H2(e1)) - f_ec*Qmu*H2(Emu))
    return max(r, 0.0)*p['freq']
def skr_from_sifted(sifted_rate, qber, f_ec=1.16):
    """Asymptotic BB84 key fraction applied to simulated sifted rate (single-photon assumption)."""
    return max(sifted_rate*(1 - f_ec*H2(qber) - H2(qber)), 0.0)


def bbm92_spdc(L, p, f_ec=1.16, ed=None, lam_grid=None):
    """Asymptotic BBM92 key rate per second for a memory-less entangled-pair (SPDC) source in the
    middle of a link of length L (km), using the same clock, detectors and losses as L1.
    Ma, Fung & Lo, Phys. Rev. A 76, 012307 (2007): Q_lambda and E_lambda*Q_lambda, sifting q = 1/2;
    lambda is half the mean number of pairs per pulse. Returns (rate, lambda_opt, Q, E)."""
    f = p["freq"]; ed = p["pol_err"] if ed is None else ed
    arm_db = p["alpha"] * L / 2 + p["extra_db"] / 2
    eta = p["eta_d"] * 10 ** (-arm_db / 10)
    Y0 = 2 * p["dark"] * p["gate"]
    best = (0.0, None, None, None)
    for lam in (lam_grid if lam_grid is not None else np.logspace(-4, -0.3, 400)):
        a = 1 + eta * lam; c = 1 + 2 * eta * lam - eta * eta * lam
        Q = 1 - 2 * (1 - Y0) / a ** 2 + (1 - Y0) ** 2 / c ** 2
        EQ = 0.5 * Q - 2 * (0.5 - ed) * eta * eta * lam * (1 + lam) / (a * a * c)
        E = EQ / Q
        r = f * 0.5 * Q * (1 - f_ec * H2(E) - H2(E))
        if r > best[0]: best = (r, lam, Q, E)
    return best
