"""Indicatori di prestazione calcolati sulla storia di una run."""
from __future__ import annotations

import numpy as np

METRIC_LABELS = {
    "overshoot": "Sovraelong. [%]",
    "rise_time": "T salita [s]",
    "settling_time": "T assest. [s]",
    "ss_error": "Err. regime",
    "osc_period": "Periodo osc. [s]",
    "rmse": "RMSE inseg.",
}


def _last_step(t, r):
    """Indice del primo campione dell'ultimo tratto costante di r (None se r è costante)."""
    changes = np.flatnonzero(np.diff(r) != 0)
    if len(changes) == 0:
        return None
    return int(changes[-1]) + 1


def step_metrics(t, r, y) -> dict:
    t, r, y = np.asarray(t, float), np.asarray(r, float), np.asarray(y, float)
    out = {"overshoot": None, "rise_time": None, "settling_time": None, "ss_error": None, "osc_period": None}
    if len(t) < 2:
        return out
    r_fin = r[-1]
    n_tail = max(1, len(y) // 10)
    out["ss_error"] = float(r_fin - y[-n_tail:].mean())

    i0 = _last_step(t, r)
    if i0 is None:
        return out
    ts, ys = t[i0:] - t[i0], y[i0:]
    y0 = y[i0 - 1] if i0 > 0 else ys[0]  # valore prima del gradino
    A = r_fin - y0
    if abs(A) < 1e-9:
        return out
    sign = 1.0 if A > 0 else -1.0
    peak = (ys.max() - r_fin) if sign > 0 else (r_fin - ys.min())
    out["overshoot"] = float(max(0.0, peak / abs(A) * 100.0))

    frac = (ys - y0) / A  # 0 -> 1 lungo il gradino
    i10 = np.flatnonzero(frac >= 0.1)
    i90 = np.flatnonzero(frac >= 0.9)
    if len(i10) and len(i90):
        out["rise_time"] = float(ts[i90[0]] - ts[i10[0]])

    outside = np.flatnonzero(np.abs(ys - r_fin) > 0.02 * abs(A))
    if len(outside) == 0:
        out["settling_time"] = 0.0
    elif outside[-1] + 1 < len(ys):
        out["settling_time"] = float(ts[outside[-1] + 1])
    out["osc_period"] = oscillation(t, r, y)["period"]
    return out


def oscillation(t, r, y) -> dict:
    """Picchi dell'uscita sopra il riferimento dopo l'ultimo gradino: periodo medio fra
    picchi consecutivi e rapporto di decadimento fra i primi due (Ziegler-Nichols chiuso).
    Con meno di due picchi il periodo è ``None``.

    Un picco per «collina», cioè per tratto contiguo sopra il riferimento, e solo se la
    collina esce dalla fascia del 2 % del gradino (la stessa dell'assestamento): le
    increspature del rumore attorno al riferimento non sono un'oscillazione."""
    t, r, y = np.asarray(t, float), np.asarray(r, float), np.asarray(y, float)
    empty = {"period": None, "decay": None, "peak_t": [], "peak_y": []}
    if len(t) < 3:
        return empty
    i0 = _last_step(t, r)
    i0 = 1 if i0 is None else max(i0, 1)
    r_fin = r[-1]
    band = 0.02 * abs(r_fin - y[i0 - 1])
    e = y[i0:] - r_fin
    above = e > 0
    cuts = np.flatnonzero(np.diff(above.astype(np.int8))) + 1
    starts = np.concatenate([[0], cuts])
    ends = np.concatenate([cuts, [len(e)]])
    peaks = []
    for a, b in zip(starts, ends):
        if not above[a]:
            continue
        i = int(a + np.argmax(e[a:b]))
        # una collina ancora in salita a fine run non ha ancora il suo picco
        if e[i] > band and 0 < i < len(e) - 1:
            peaks.append(i)
    if not peaks:
        return empty
    peak_t = [float(t[i0 + i]) for i in peaks]
    peak_y = [float(y[i0 + i]) for i in peaks]
    period = float(np.mean(np.diff(peak_t))) if len(peak_t) >= 2 else None
    decay = None
    if len(peaks) >= 2 and e[peaks[0]] > 0:
        decay = float(e[peaks[1]] / e[peaks[0]])
    return {"period": period, "decay": decay, "peak_t": peak_t, "peak_y": peak_y}


def reaction_curve(t, y, du, t_step=0.0, smooth_seconds=0.2) -> dict:
    """Metodo della tangente sulla curva di reazione (ingresso a gradino Δu applicato a
    ``t_step``): tangente nel punto di massima pendenza, ritardo apparente L (intercetta con
    il valore iniziale), costante di tempo T (tempo che la tangente impiega da y0 a y_inf),
    guadagno statico K = Δy/Δu e pendenza per unità di ingresso R (processi integranti)."""
    t, y = np.asarray(t, float), np.asarray(y, float)
    out = {"L": None, "T": None, "K": None, "R": None, "slope": None, "t_i": None, "y_i": None,
           "y0": None, "y_inf": None, "t_step": float(t_step)}
    if len(t) < 3 or du == 0:
        return out
    dt = float(np.median(np.diff(t)))
    i_step = int(np.searchsorted(t, t_step))
    y0 = float(y[min(i_step, len(y) - 1)])
    n_tail = max(1, len(y) // 10)
    y_inf = float(y[-n_tail:].mean())
    out.update(y0=y0, y_inf=y_inf, K=(y_inf - y0) / du)
    slope = np.gradient(y, t)
    win = max(1, int(round(smooth_seconds / dt)))
    if win > 1:
        slope = np.convolve(slope, np.ones(win) / win, mode="same")
    slope[:i_step] = -np.inf
    i = int(np.argmax(slope))
    s = float(slope[i])
    if not np.isfinite(s) or s <= 1e-9 * max(1.0, abs(y_inf - y0)) or abs(y_inf - y0) < 1e-9:
        return out
    t_i, y_i = float(t[i]), float(y[i])
    L = (t_i - (y_i - y0) / s) - t_step
    out.update(slope=s, R=s / du, t_i=t_i, y_i=y_i, L=float(L), T=float((y_inf - y0) / s))
    return out


def tracking_metrics(t, r, y, skip_seconds=1.0) -> dict:
    t, r, y = np.asarray(t, float), np.asarray(r, float), np.asarray(y, float)
    mask = t >= t[0] + skip_seconds if len(t) else np.zeros(0, bool)
    if mask.sum() == 0:
        return {"rmse": None}
    return {"rmse": float(np.sqrt(np.mean((r[mask] - y[mask]) ** 2)))}
