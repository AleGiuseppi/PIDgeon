"""Generatori di riferimento r(t)."""
from __future__ import annotations

import math
from abc import ABC, abstractmethod

from pidgeon.core.params import Configurable, Param
from pidgeon.core.registry import register_reference


class Reference(Configurable, ABC):
    key: str = ""
    name: str = ""
    is_step: bool = False     # le metriche a gradino hanno senso
    live_only: bool = False   # disponibile solo in modalità live

    def __init__(self, y_range=(0.0, 1.0)):
        self.y_range = (float(y_range[0]), float(y_range[1]))
        self._init_values()

    def _yparam(self, key, label, frac):
        """Parametro in unità dell'uscita; il default è una frazione dello span, così ha senso
        su qualunque sistema (drone 0-20 m come forno 20-80 °C)."""
        lo, hi = self.y_range
        return Param(key, label, "", lo, hi, lo + frac * (hi - lo), (hi - lo) / 200, 2)

    @abstractmethod
    def value(self, t: float) -> float: ...

    def derivatives(self, t: float) -> tuple[float, float]:
        """(ṙ, r̈) analitiche, per il feed-forward. Zero dove r è costante o discontinuo."""
        return 0.0, 0.0


@register_reference("step")
class Step(Reference):
    name = "Gradino"
    is_step = True

    def params(self):
        return [Param("t0", "Istante", "s", 0.0, 20.0, 1.0, 0.1, 1),
                self._yparam("y_ini", "Valore iniziale", 0.0),
                self._yparam("y_fin", "Valore finale", 0.5)]

    def value(self, t):
        return self.get("y_ini") if t < self.get("t0") else self.get("y_fin")


@register_reference("steps")
class StepSequence(Reference):
    name = "Sequenza di gradini"
    is_step = True

    def params(self):
        return [self._yparam("y_ini", "Valore iniziale", 0.0),
                Param("t1", "Istante 1", "s", 0.0, 60.0, 1.0, 0.5, 1), self._yparam("y1", "Valore 1", 0.5),
                Param("t2", "Istante 2", "s", 0.0, 60.0, 8.0, 0.5, 1), self._yparam("y2", "Valore 2", 0.25),
                Param("t3", "Istante 3", "s", 0.0, 60.0, 14.0, 0.5, 1), self._yparam("y3", "Valore 3", 0.75)]

    def value(self, t):
        y = self.get("y_ini")
        for i in (1, 2, 3):
            if t >= self.get(f"t{i}"):
                y = self.get(f"y{i}")
        return y


@register_reference("ramp")
class Ramp(Reference):
    name = "Rampa"

    def params(self):
        return [Param("t0", "Istante", "s", 0.0, 20.0, 1.0, 0.1, 1),
                self._yparam("y_ini", "Valore iniziale", 0.0),
                Param("slope", "Pendenza", "unità/s", 0.1, 10.0, 1.0, 0.1, 2),
                self._yparam("y_fin", "Valore finale", 0.5)]

    def value(self, t):
        y0, y1, t0 = self.get("y_ini"), self.get("y_fin"), self.get("t0")
        if t < t0:
            return y0
        direction = 1.0 if y1 >= y0 else -1.0
        y = y0 + direction * self.get("slope") * (t - t0)
        return min(y, y1) if direction > 0 else max(y, y1)

    def derivatives(self, t):
        y0, y1, t0 = self.get("y_ini"), self.get("y_fin"), self.get("t0")
        if t < t0 or y0 == y1:
            return 0.0, 0.0
        direction = 1.0 if y1 >= y0 else -1.0
        still_ramping = direction * (y1 - (y0 + direction * self.get("slope") * (t - t0))) > 0
        return (direction * self.get("slope"), 0.0) if still_ramping else (0.0, 0.0)


@register_reference("sine")
class Sine(Reference):
    name = "Sinusoide"

    def params(self):
        span = self.y_range[1] - self.y_range[0]
        return [self._yparam("mean", "Valore medio", 0.5),
                Param("amp", "Ampiezza", "", 0.0, span / 2, 0.15 * span, span / 200, 2),
                Param("period", "Periodo", "s", 0.5, 30.0, 6.0, 0.5, 1)]

    def value(self, t):
        return self.get("mean") + self.get("amp") * math.sin(2 * math.pi * t / self.get("period"))

    def derivatives(self, t):
        w, a = 2 * math.pi / self.get("period"), self.get("amp")
        return a * w * math.cos(w * t), -a * w ** 2 * math.sin(w * t)


@register_reference("manual")
class Manual(Reference):
    name = "Manuale (slider)"
    live_only = True

    def params(self):
        return [self._yparam("valore", "Riferimento", 0.25)]

    def value(self, t):
        return self.get("valore")
