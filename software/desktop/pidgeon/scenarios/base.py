"""Modello dati delle lezioni guidate: scenario -> passi -> azioni dichiarative.

Le azioni descrivono *cosa* impostare; a eseguirle è ``gui/lesson_runner.py``,
passando dagli stessi widget che userebbe il docente. Qui non c'è Qt.
"""
from __future__ import annotations

from dataclasses import dataclass, field

TARGETS = ("plant", "controller", "reference")
KINDS = ("plant", "controller", "reference", "param", "mode", "speed", "duration", "events",
         "noise", "play", "freeze", "clear_ghosts", "reset", "gust", "overlay")
OVERLAYS = ("tangente", "periodo")


@dataclass(frozen=True)
class Action:
    kind: str
    target: str | None = None   # solo per kind == "param"
    key: str | None = None
    value: object = None

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError(f"azione sconosciuta: {self.kind}")
        if self.kind == "param" and self.target not in TARGETS:
            raise ValueError(f"target sconosciuto: {self.target}")


# --- costruttori brevi, per scrivere le lezioni in modo leggibile -----------------
def plant(key: str) -> Action: return Action("plant", value=key)
def controller(key: str) -> Action: return Action("controller", value=key)
def reference(key: str) -> Action: return Action("reference", value=key)
def param(target: str, key: str, value) -> Action: return Action("param", target=target, key=key, value=value)
def mode(value: str) -> Action: return Action("mode", value=value)
def speed(value) -> Action: return Action("speed", value=value)
def duration(seconds: float) -> Action: return Action("duration", value=float(seconds))
def events(gust=(False, 6.0), carico=(False, 10.0)) -> Action:
    return Action("events", value={"gust": tuple(gust), "carico": tuple(carico)})
def noise(sigma: float) -> Action: return Action("noise", value=float(sigma))
def play() -> Action: return Action("play")
def freeze() -> Action: return Action("freeze")
def clear_ghosts() -> Action: return Action("clear_ghosts")
def reset() -> Action: return Action("reset")
def gust() -> Action: return Action("gust")
def overlay(kind: str, du: float | None = None) -> Action:
    """Costruzione geometrica da disegnare a fine run: ``tangente`` (con il gradino Δu di
    ingresso) oppure ``periodo``. Un passo senza questa azione non ne mostra nessuna."""
    if kind not in OVERLAYS:
        raise ValueError(f"overlay sconosciuto: {kind}")
    return Action("overlay", value={"kind": kind, "du": du})


@dataclass(frozen=True)
class Step:
    title: str
    text: str
    actions: tuple = field(default_factory=tuple)


@dataclass(frozen=True)
class Scenario:
    key: str
    title: str
    summary: str
    steps: tuple

    def __post_init__(self):
        if not self.steps:
            raise ValueError(f"scenario {self.key} senza passi")


SCENARIOS: dict[str, Scenario] = {}


def register(scenario: Scenario) -> Scenario:
    SCENARIOS[scenario.key] = scenario
    return scenario
