from __future__ import annotations

import math
from abc import ABC, abstractmethod

from pidgeon.core.params import Configurable, Signal


class Controller(Configurable, ABC):
    """Controllore SISO: compute(r, y, dt, ctx) restituisce il comando saturato.

    ``ctx`` è un dizionario opzionale con ciò che il controllore può conoscere oltre a r e y:
    le derivate del riferimento (``r_dot``, ``r_ddot``) e le grandezze misurabili del sistema
    (per il drone ``m_extra``). Serve al feed-forward; i controllori possono ignorarlo.
    """

    key: str = ""
    name: str = ""

    def __init__(self):
        self.u_min, self.u_max = -math.inf, math.inf
        self.plant = None
        self.last: dict = {}
        self._init_values()
        self.reset()

    def bind(self, u_min: float, u_max: float, plant=None) -> None:
        """Comunica i limiti dell'attuatore (saturazione, anti-windup, range dei guadagni) e,
        se dato, il sistema: da lì il controllore può prendere il modello nominale per il
        feed-forward. I parametri comparsi con il sistema ricevono il loro default."""
        self.u_min, self.u_max = float(u_min), float(u_max)
        if plant is not None:
            self.plant = plant
        self._ensure_values()

    def signals(self) -> list[Signal]:
        """Segnali interni da tracciare nel grafico dei contributi."""
        return []

    def label(self) -> str:
        """Etichetta breve per le tracce fantasma."""
        return self.name

    @abstractmethod
    def reset(self) -> None: ...

    @abstractmethod
    def compute(self, r: float, y: float, dt: float, ctx: dict | None = None) -> float: ...
