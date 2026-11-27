"""Ciclo di simulazione: riferimento -> misura -> controllore -> disturbi -> sistema -> storia."""
from __future__ import annotations

import math

import numpy as np

from pidgeon.core.disturbances import Gust

BASE_COLUMNS = ["t", "r", "y", "y_meas", "u", "u_nonsat", "sat", "f_dist"]
DIVERGENCE_LIMIT = 1e3


class SimulationDiverged(RuntimeError):
    pass


class History:
    """Array numpy per colonna; a finestra mobile (buffer circolare) o completa."""

    def __init__(self, columns, capacity: int, rolling: bool):
        self.names = list(columns)
        self.capacity = int(capacity)
        self.rolling = rolling
        self._data = np.full((len(self.names), self.capacity), np.nan)
        self._n = 0       # campioni validi
        self._head = 0    # prossima posizione di scrittura (solo rolling)

    def __len__(self):
        return self._n

    def append(self, row: dict) -> None:
        if self.rolling:
            pos = self._head
            self._head = (self._head + 1) % self.capacity
            self._n = min(self._n + 1, self.capacity)
        else:
            if self._n >= self.capacity:  # cresci se la durata è stata superata
                extra = np.full((len(self.names), self.capacity), np.nan)
                self._data = np.concatenate([self._data, extra], axis=1)
                self.capacity *= 2
            pos = self._n
            self._n += 1
        for i, name in enumerate(self.names):
            self._data[i, pos] = float(row.get(name, np.nan))

    def columns(self) -> dict:
        if self.rolling and self._n == self.capacity:
            idx = np.concatenate([np.arange(self._head, self.capacity), np.arange(0, self._head)])
        else:
            idx = np.arange(0, self._n)
        return {name: self._data[i, idx] for i, name in enumerate(self.names)}

    def copy(self) -> dict:
        return {k: v.copy() for k, v in self.columns().items()}


class Simulator:
    def __init__(self, plant, controller, reference, dt=0.01, noise_sigma=0.0, seed=0,
                 history_seconds=20.0, rolling=True):
        self.plant, self.controller, self.reference = plant, controller, reference
        self.dt = float(dt)
        self.noise_sigma = float(noise_sigma)
        self.seed = seed
        self.disturbances: list[Gust] = []
        self.events: list = []
        self.last_r = 0.0
        self._rolling, self._seconds = rolling, float(history_seconds)
        self.reset()

    # --- configurazione -------------------------------------------------
    def _columns(self):
        return BASE_COLUMNS + [s.key for s in self.controller.signals()]

    def _new_history(self):
        n = int(round(self._seconds / self.dt)) + 1
        return History(self._columns(), n, self._rolling)

    def set_history(self, rolling: bool, seconds: float) -> None:
        self._rolling, self._seconds = rolling, float(seconds)
        self.reset()

    def set_plant(self, plant) -> None:
        self.set_events([])  # gli eventi nominano parametri del sistema vecchio
        self.plant = plant
        self.reset()

    def set_controller(self, controller) -> None:
        self.controller = controller
        self.controller.bind(self.plant.u_min, self.plant.u_max, self.plant)
        self.controller.reset()
        self.history = self._new_history()  # le colonne dei segnali cambiano

    def set_reference(self, reference) -> None:
        self.reference = reference

    def add_gust(self, gust: Gust) -> None:
        self.disturbances.append(gust)

    def set_events(self, events) -> None:
        """Sostituisce gli eventi programmati, annullando prima quelli già scattati."""
        self._revert_events()
        self.events = list(events)

    def _revert_events(self) -> None:
        """Rimette i parametri toccati dagli eventi scattati (in ordine inverso) e li riarma."""
        for ev in reversed(self.events):
            if ev.done:
                self.plant.set(ev.key, ev.prev)
            ev.done = False

    # --- esecuzione -----------------------------------------------------
    def reset(self, y0=None) -> None:
        self.t = 0.0
        self._revert_events()
        self.plant.reset(y0)
        self.controller.bind(self.plant.u_min, self.plant.u_max, self.plant)
        self.controller.reset()
        self.rng = np.random.default_rng(self.seed)
        self.disturbances = []
        self.history = self._new_history()
        self.last_r = self.reference.value(0.0)

    def step(self) -> None:
        t, dt = self.t, self.dt
        self.controller.bind(self.plant.u_min, self.plant.u_max, self.plant)
        # gli eventi scattano a inizio passo: misura e feed-forward vedono già il sistema cambiato
        for ev in self.events:
            if not ev.done and t >= ev.t_at - 1e-9:
                ev.prev = self.plant.get(ev.key)
                self.plant.set(ev.key, ev.value)
                ev.done = True
        r = self.reference.value(t)
        y = self.plant.output()
        y_meas = y + (self.rng.normal(0.0, self.noise_sigma) if self.noise_sigma > 0 else 0.0)
        r_dot, r_ddot = self.reference.derivatives(t)
        ctx = {"r_dot": r_dot, "r_ddot": r_ddot, **self.plant.measurable()}
        u = self.controller.compute(r, y_meas, dt, ctx)
        f = sum(d.force_at(t) for d in self.disturbances)
        self.plant.step(u, dt, f)
        self.t = t + dt
        self.disturbances = [d for d in self.disturbances if not d.ended(self.t)]
        self.last_r = r

        y_new = self.plant.output()
        if not math.isfinite(y_new) or abs(y_new) > DIVERGENCE_LIMIT:
            raise SimulationDiverged("Sistema instabile")

        row = {"t": t, "r": r, "y": y, "y_meas": y_meas, "f_dist": f}
        row.update(self.controller.last)  # u, u_nonsat, sat e i segnali dichiarati
        self.history.append(row)

    def run(self, seconds: float) -> None:
        for _ in range(int(round(seconds / self.dt))):
            self.step()
