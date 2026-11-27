"""Descrittori dichiarativi dei parametri e mixin Configurable.

Sistemi, controllori e riferimenti dichiarano i propri parametri con questi
oggetti; la GUI costruisce i widget leggendoli, senza conoscere le classi.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Param:
    key: str
    label: str
    unit: str = ""
    min: float = 0.0
    max: float = 1.0
    default: float = 0.0
    step: float = 0.01
    decimals: int = 2
    visible_when: dict | None = None


@dataclass
class Choice:
    key: str
    label: str
    options: list = field(default_factory=list)  # [(valore, etichetta), ...]
    default: object = None
    visible_when: dict | None = None


@dataclass
class Toggle:
    key: str
    label: str
    default: bool = False
    visible_when: dict | None = None


@dataclass
class Signal:
    key: str
    label: str
    color: str = "#888888"


class Configurable:
    """Mixin: conserva i valori dei descrittori restituiti da ``params()``."""

    def params(self) -> list:
        raise NotImplementedError

    def _init_values(self) -> None:
        self._values = {d.key: d.default for d in self.params()}

    def _ensure_values(self) -> None:
        """Aggiunge i default dei descrittori comparsi dopo (es. parametri portati dal sistema)."""
        for d in self.params():
            self._values.setdefault(d.key, d.default)

    def descriptor(self, key: str):
        for d in self.params():
            if d.key == key:
                return d
        raise KeyError(key)

    def get(self, key: str):
        return self._values[key]

    def set(self, key: str, value) -> None:
        if key not in self._values:
            raise KeyError(key)
        d = self.descriptor(key)
        if isinstance(d, Param):
            value = float(min(max(value, d.min), d.max))
        elif isinstance(d, Toggle):
            value = bool(value)
        old = self._values[key]
        self._values[key] = value
        if old != value:
            self.on_param_changed(key, old, value)

    def is_visible(self, d) -> bool:
        if not d.visible_when:
            return True
        return all(self.get(k) in allowed for k, allowed in d.visible_when.items())

    def on_param_changed(self, key: str, old, new) -> None:
        """Hook per le sottoclassi; di default non fa nulla."""
