"""Drone in hovering: controllo della quota con la spinta verticale."""
from __future__ import annotations

from pidgeon.core.disturbances import Impulse
from pidgeon.core.params import Param, Toggle
from pidgeon.core.plants.base import Plant
from pidgeon.core.registry import register_plant

G = 9.81


@register_plant("drone")
class DronePlant(Plant):
    name = "Drone (quota)"
    u_min = 0.0
    u_label, u_unit = "Spinta", "N"
    y_label, y_unit = "Quota", "m"
    y_range = (0.0, 20.0)
    impulse = Impulse("Raffica", 0.5, -5.0)
    load_key, load_label = "carico", "Carico"

    def params(self):
        return [
            Param("m", "Massa", "kg", 0.5, 3.0, 1.0, 0.1, 2),
            Param("c", "Attrito viscoso", "N·s/m", 0.0, 3.0, 0.5, 0.1, 2),
            Param("Tmax", "Spinta massima", "N", 10.0, 40.0, 20.0, 1.0, 1),
            Param("dm", "Carico aggiunto", "kg", 0.0, 2.0, 0.5, 0.1, 2),
            Toggle("carico", "Carico attivo", False),
        ]

    @property
    def u_max(self) -> float:
        return self.get("Tmax")

    @property
    def m_eff(self) -> float:
        return self.get("m") + (self.get("dm") if self.get("carico") else 0.0)

    def reset(self, y0=None):
        self.z = 0.0 if y0 is None else float(y0)
        self.vz = 0.0
        self._u = 0.0
        self._f = 0.0

    def _deriv(self, z, vz, u, f):
        m = self.m_eff
        return vz, (u - m * G - self.get("c") * vz + f) / m

    def step(self, u, dt, f_dist=0.0):
        u = min(max(u, self.u_min), self.u_max)
        self._u, self._f = u, f_dist
        z, v = self.z, self.vz
        k1 = self._deriv(z, v, u, f_dist)
        k2 = self._deriv(z + dt / 2 * k1[0], v + dt / 2 * k1[1], u, f_dist)
        k3 = self._deriv(z + dt / 2 * k2[0], v + dt / 2 * k2[1], u, f_dist)
        k4 = self._deriv(z + dt * k3[0], v + dt * k3[1], u, f_dist)
        self.z = z + dt / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
        self.vz = v + dt / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
        if self.z < 0.0:  # suolo
            self.z = 0.0
            self.vz = max(self.vz, 0.0)

    def output(self) -> float:
        return self.z

    def measurable(self) -> dict:
        return {"m_extra": self.get("dm") if self.get("carico") else 0.0}

    def ff_modes(self):
        return [("gravita", "gravità: m̂·g"), ("modello", "modello: m̂·r̈ + ĉ·ṙ + m̂·g")]

    def ff_params(self):
        return [
            Param("m_hat", "m̂ (massa stimata)", "kg", 0.5, 3.0, 1.0, 0.1, 2,
                  visible_when={"ff": ["gravita", "modello"]}),
            Param("c_hat", "ĉ (attrito stimato)", "N·s/m", 0.0, 3.0, 0.5, 0.1, 2,
                  visible_when={"ff": ["modello"]}),
            Toggle("ff_carico", "Compensa il carico agganciato", False,
                   visible_when={"ff": ["gravita", "modello"]}),
        ]

    def feedforward(self, values, mode, r, r_dot, r_ddot, measurable):
        m = values["m_hat"] + (measurable.get("m_extra", 0.0) if values["ff_carico"] else 0.0)
        u_ff = m * G
        if mode == "modello":
            u_ff += values["c_hat"] * r_dot + m * r_ddot
        return u_ff

    def state(self) -> dict:
        return {"z": self.z, "vz": self.vz, "m_eff": self.m_eff,
                "u": self._u, "f_dist": self._f, "carico": self.get("carico")}
