"""Forno da laboratorio: controllo della temperatura con la potenza del riscaldatore.

Processo autoregolante con ritardo, il caso su cui nascono le tabelle di Ziegler-Nichols:

    τh · dPeff/dt = u − Peff                         inerzia del riscaldatore
    τ  · dT/dt    = −(T − Tamb) + K · (Peff − q + f)  bilancio termico della camera
    y(t) = T(t − L)                                   ritardo della sonda

``q`` è la perdita dello sportello aperto (disturbo costante), ``f`` un flusso di calore
esterno (il «pezzo freddo», disturbo impulsivo). Un forno vero è circa dieci volte più
lento: i tempi sono compressi per stare in una lezione.
"""
from __future__ import annotations

from collections import deque

from pidgeon.core.disturbances import Impulse
from pidgeon.core.params import Param, Toggle
from pidgeon.core.plants.base import Plant
from pidgeon.core.registry import register_plant

T_AMB = 20.0
_DELAY_BUFFER = 400  # campioni: copre il ritardo massimo (3 s a 100 Hz) con margine


@register_plant("forno")
class FornoPlant(Plant):
    name = "Forno (temperatura)"
    u_min = 0.0
    u_label, u_unit = "Potenza", "W"
    y_label, y_unit = "Temperatura", "°C"
    y_range = (20.0, 80.0)
    impulse = Impulse("Pezzo freddo", 1.0, -60.0)
    load_key, load_label = "sportello", "Sportello aperto"

    def params(self):
        return [
            Param("K", "Guadagno statico", "°C/W", 0.2, 1.0, 0.5, 0.05, 2),
            Param("tau", "Costante di tempo", "s", 2.0, 20.0, 8.0, 0.5, 1),
            Param("tau_h", "Costante riscaldatore", "s", 0.5, 5.0, 2.0, 0.1, 1),
            Param("L", "Ritardo sonda", "s", 0.0, 3.0, 1.0, 0.1, 1),
            Param("Pmax", "Potenza massima", "W", 50.0, 200.0, 100.0, 5.0, 0),
            Param("T0", "Temperatura iniziale", "°C", 20.0, 80.0, 20.0, 1.0, 0),
            Param("q_door", "Perdita sportello", "W", 0.0, 60.0, 30.0, 1.0, 0),
            Toggle("sportello", "Sportello aperto", False),
        ]

    @property
    def u_max(self) -> float:
        return self.get("Pmax")

    def reset(self, y0=None):
        self.T = self.get("T0") if y0 is None else float(y0)
        # il forno parte in equilibrio: il riscaldatore eroga già la potenza che tiene T
        self.P_eff = min(max((self.T - T_AMB) / self.get("K"), 0.0), self.u_max)
        self._u = 0.0
        self._f = 0.0
        self._dt = 0.01
        self._hist = deque([self.T], maxlen=_DELAY_BUFFER)

    def _q(self) -> float:
        return self.get("q_door") if self.get("sportello") else 0.0

    def _deriv(self, T, P, u, f):
        dP = (u - P) / self.get("tau_h")
        dT = (-(T - T_AMB) + self.get("K") * (P - self._q() + f)) / self.get("tau")
        return dT, dP

    def step(self, u, dt, f_dist=0.0):
        u = min(max(u, self.u_min), self.u_max)
        self._u, self._f, self._dt = u, f_dist, dt
        T, P = self.T, self.P_eff
        k1 = self._deriv(T, P, u, f_dist)
        k2 = self._deriv(T + dt / 2 * k1[0], P + dt / 2 * k1[1], u, f_dist)
        k3 = self._deriv(T + dt / 2 * k2[0], P + dt / 2 * k2[1], u, f_dist)
        k4 = self._deriv(T + dt * k3[0], P + dt * k3[1], u, f_dist)
        self.T = T + dt / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
        self.P_eff = P + dt / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
        self._hist.append(self.T)

    def output(self) -> float:
        """Lettura della sonda: la temperatura della camera di L secondi fa."""
        n = int(round(self.get("L") / self._dt))
        if n <= 0:
            return self.T
        return self._hist[-1 - n] if len(self._hist) > n else self._hist[0]

    def measurable(self) -> dict:
        return {"q_extra": self._q()}

    def ff_modes(self):
        return [("statico", "statico: (r − T_amb)/K̂"), ("modello", "modello: (r − T_amb + τ̂·ṙ)/K̂")]

    def ff_params(self):
        return [
            Param("K_hat", "K̂ (guadagno stimato)", "°C/W", 0.2, 1.0, 0.5, 0.05, 2,
                  visible_when={"ff": ["statico", "modello"]}),
            Param("tau_hat", "τ̂ (costante stimata)", "s", 2.0, 20.0, 8.0, 0.5, 1,
                  visible_when={"ff": ["modello"]}),
            Toggle("ff_sportello", "Compensa lo sportello aperto", False,
                   visible_when={"ff": ["statico", "modello"]}),
        ]

    def feedforward(self, values, mode, r, r_dot, r_ddot, measurable):
        u_ff = (r - T_AMB) / values["K_hat"]
        if mode == "modello":
            u_ff += values["tau_hat"] * r_dot / values["K_hat"]
        if values["ff_sportello"]:
            u_ff += measurable.get("q_extra", 0.0)
        return u_ff

    def state(self) -> dict:
        return {"T": self.T, "y": self.output(), "P_eff": self.P_eff, "u": self._u, "f_dist": self._f,
                "sportello": self.get("sportello")}
