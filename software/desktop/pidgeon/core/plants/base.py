from __future__ import annotations

from abc import ABC, abstractmethod

from pidgeon.core.disturbances import Impulse
from pidgeon.core.params import Configurable


class Plant(Configurable, ABC):
    """Sistema da controllare: ingresso scalare u, uscita misurata scalare y."""

    key: str = ""
    name: str = ""
    u_min: float = 0.0
    u_max: float = 1.0
    u_label: str = "Comando"
    u_unit: str = ""
    y_label: str = "Uscita"
    y_unit: str = ""
    y_range: tuple[float, float] = (0.0, 1.0)
    # disturbi: impulsivo (pulsante ed evento) e costante (un Toggle del sistema acceso a un istante)
    impulse: Impulse = Impulse("Disturbo", 0.5, -1.0)
    load_key: str | None = None
    load_label: str = ""

    def __init__(self):
        self._init_values()
        self.reset()

    @abstractmethod
    def reset(self, y0: float | None = None) -> None: ...

    @abstractmethod
    def step(self, u: float, dt: float, f_dist: float = 0.0) -> None: ...

    @abstractmethod
    def output(self) -> float: ...

    @abstractmethod
    def state(self) -> dict: ...

    def measurable(self) -> dict:
        """Grandezze note al controllore per il feed-forward (es. carico agganciato)."""
        return {}

    # --- modello nominale per il feed-forward: sta accanto al sistema, il PID lo usa -----
    def ff_modes(self) -> list:
        """[(chiave, etichetta), ...] delle modalità di feed-forward offerte; vuoto = nessuna."""
        return []

    def ff_params(self) -> list:
        """Descrittori dei parametri del modello nominale (compaiono nel pannello del controllore)."""
        return []

    def feedforward(self, values: dict, mode: str, r: float, r_dot: float, r_ddot: float,
                    measurable: dict) -> float:
        return 0.0
