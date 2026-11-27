"""Disturbi ed eventi programmati."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Impulse:
    """Disturbo impulsivo dichiarato dal sistema: etichetta per la GUI, durata e intensità."""
    label: str
    duration: float
    force: float

    def at(self, t_start: float) -> "Gust":
        return Gust(t_start, self.duration, self.force)


@dataclass
class Gust:
    """Raffica: forza verticale costante in [t_start, t_start + duration)."""
    t_start: float
    duration: float = 0.5
    force: float = -5.0

    def active_at(self, t: float) -> bool:
        return self.t_start <= t < self.t_start + self.duration

    def force_at(self, t: float) -> float:
        return self.force if self.active_at(t) else 0.0

    def ended(self, t: float) -> bool:
        return t >= self.t_start + self.duration


@dataclass
class ScheduledEvent:
    """All'istante t_at imposta plant.set(key, value); usato per il carico in esperimento.

    ``prev`` è il valore che il parametro aveva prima dell'evento: al reset il simulatore lo
    rimette, così l'evento vale solo dentro la run e non resta appiccicato al sistema."""
    t_at: float
    key: str
    value: object
    done: bool = False
    prev: object = None
