"""PID in forma parallela con derivata filtrata, derivata su errore/uscita, anti-windup
e feed-forward basato sul modello nominale dichiarato dal sistema (``Plant.ff_*``)."""
from __future__ import annotations

import math

from pidgeon.core.controllers.base import Controller
from pidgeon.core.params import Choice, Param, Signal
from pidgeon.core.registry import register_controller


def _fmt(x: float) -> str:
    return f"{x:g}"


@register_controller("pid")
class PIDController(Controller):
    name = "PID"

    def params(self):
        u_lo = self.u_min if math.isfinite(self.u_min) else 0.0
        u_hi = self.u_max if math.isfinite(self.u_max) else 100.0
        span = max(u_hi - u_lo, 1e-9)  # i guadagni scalano con l'attuatore: 20 N o 100 W
        ff_modes = self.plant.ff_modes() if self.plant is not None else []
        return [
            Choice("tipo", "Tipo", [("P", "P"), ("PI", "PI"), ("PD", "PD"), ("PID", "PID")], "PID"),
            Param("Kp", "Kp", "", 0.0, span, 4.0, span / 200, 2),
            Param("Ki", "Ki", "1/s", 0.0, span / 2, 1.0, span / 400, 2, visible_when={"tipo": ["PI", "PID"]}),
            Param("Kd", "Kd", "s", 0.0, span / 2, 2.0, span / 400, 2, visible_when={"tipo": ["PD", "PID"]}),
            Param("Tf", "Tf (filtro derivata)", "s", 0.0, 0.5, 0.05, 0.01, 2,
                  visible_when={"tipo": ["PD", "PID"]}),
            Param("u0", "u₀ (bias manuale)", "", u_lo, u_hi, 0.0, 0.1, 2),
            Choice("deriv_su", "Derivata su", [("errore", "errore"), ("uscita", "uscita")], "errore",
                   visible_when={"tipo": ["PD", "PID"]}),
            Choice("anti_windup", "Anti-windup",
                   [("nessuno", "nessuno"), ("clamping", "clamping"), ("backcalc", "back-calculation")],
                   "nessuno", visible_when={"tipo": ["PI", "PID"]}),
            Param("Tt", "Tt (tracking)", "s", 0.05, 5.0, 0.5, 0.05, 2,
                  visible_when={"anti_windup": ["backcalc"]}),
            # feed-forward: le modalità e i parametri del modello nominale li dichiara il sistema;
            # senza sistema (o con un sistema che non ne offre) la tendina non compare
            Choice("ff", "Feed-forward", [("nessuno", "nessuno")] + list(ff_modes), "nessuno",
                   visible_when=None if ff_modes else {"tipo": []}),
            *(self.plant.ff_params() if self.plant is not None else []),
        ]

    def signals(self):
        return [Signal("P", "P", "#1f77b4"), Signal("I", "I", "#ff7f0e"), Signal("D", "D", "#2ca02c"),
                Signal("FF", "FF", "#eda100")]

    def bind(self, u_min, u_max, plant=None):
        super().bind(u_min, u_max, plant)
        for key in ("u0", "Kp", "Ki", "Kd"):
            self.set(key, self.get(key))  # riallinea ai nuovi range
        if self.get("ff") not in dict(self.descriptor("ff").options):
            self.set("ff", "nessuno")

    def reset(self):
        self.I = 0.0
        self._reset_derivative()
        self.last = {"e": 0.0, "P": 0.0, "I": 0.0, "D": 0.0, "FF": 0.0,
                     "u_nonsat": 0.0, "u": 0.0, "sat": False}

    def _reset_derivative(self):
        self.d_f = 0.0
        self.s_prev = None

    def on_param_changed(self, key, old, new):
        if key == "tipo":
            if "I" not in new:
                self.I = 0.0
            if "D" not in new:
                self._reset_derivative()
        elif key == "deriv_su":
            self._reset_derivative()

    def feedforward(self, r: float, ctx: dict | None) -> float:
        """Comando anticipato dal modello nominale del sistema (vedi ``Plant.feedforward``)."""
        ff = self.get("ff")
        if ff == "nessuno" or self.plant is None:
            return 0.0
        ctx = ctx or {}
        values = {d.key: self.get(d.key) for d in self.plant.ff_params()}
        measurable = {k: v for k, v in ctx.items() if k not in ("r_dot", "r_ddot")}
        return self.plant.feedforward(values, ff, r, ctx.get("r_dot", 0.0), ctx.get("r_ddot", 0.0),
                                      measurable)

    def compute(self, r, y, dt, ctx=None):
        tipo = self.get("tipo")
        has_i, has_d = "I" in tipo, "D" in tipo
        e = r - y
        P = self.get("Kp") * e

        D = 0.0
        if has_d:
            s = e if self.get("deriv_su") == "errore" else -y
            d_raw = 0.0 if self.s_prev is None else (s - self.s_prev) / dt
            self.s_prev = s
            Tf = self.get("Tf")
            self.d_f += dt / (Tf + dt) * (d_raw - self.d_f)
            D = self.get("Kd") * self.d_f
        else:
            self._reset_derivative()

        I = self.I if has_i else 0.0
        FF = self.feedforward(r, ctx)
        u_nonsat = self.get("u0") + FF + P + I + D
        u = min(max(u_nonsat, self.u_min), self.u_max)
        sat = u != u_nonsat

        if has_i:
            Ki, aw = self.get("Ki"), self.get("anti_windup")
            if aw == "nessuno":
                self.I += Ki * e * dt
            elif aw == "clamping":
                leaving = (u_nonsat > self.u_max and e < 0) or (u_nonsat < self.u_min and e > 0)
                if not sat or leaving:
                    self.I += Ki * e * dt
            else:  # back-calculation
                self.I += (Ki * e + (u - u_nonsat) / self.get("Tt")) * dt
        else:
            self.I = 0.0

        self.last = {"e": e, "P": P, "I": I, "D": D, "FF": FF, "u_nonsat": u_nonsat, "u": u, "sat": sat}
        return u

    def label(self):
        tipo = self.get("tipo")
        parts = [tipo, f"Kp={_fmt(self.get('Kp'))}"]
        if "I" in tipo:
            parts.append(f"Ki={_fmt(self.get('Ki'))}")
        if "D" in tipo:
            parts.append(f"Kd={_fmt(self.get('Kd'))}")
        text = " ".join(parts)
        if "I" in tipo:
            aw = dict(self.descriptor("anti_windup").options)[self.get("anti_windup")]
            text += f", {aw}"
        if self.get("ff") != "nessuno":
            text += " + FF"
        return text
