"""Gestore delle run: fa avanzare il Simulator con un QTimer, nelle modalità live ed esperimento.

In esperimento la run viene *precalcolata* per intero al Play (32 ms per 15 s, 138 ms
nel caso peggiore di 60 s con rumore) e poi riprodotta a velocità reale. Costa un niente
e dà due cose: un fantasma congelato a metà riproduzione contiene comunque la run intera,
e una run che diverge la si vede divergere invece di sparire.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Signal

import pidgeon.core.controllers  # noqa: F401  (registra i controllori)
import pidgeon.core.plants  # noqa: F401  (registra i sistemi)
import pidgeon.core.references  # noqa: F401  (registra i riferimenti)
from pidgeon.core.disturbances import ScheduledEvent
from pidgeon.core.metrics import step_metrics, tracking_metrics
from pidgeon.core.registry import CONTROLLERS, PLANTS, REFERENCES
from pidgeon.core.simulator import SimulationDiverged, Simulator

TICK_MS = 20
LIVE_WINDOW = 20.0
MAX_GHOSTS = 2  # oltre due, i colori dei fantasmi non si distinguono più (vedi theme.ghosts)


class _Replay:
    """Una run già calcolata, riprodotta un fotogramma alla volta."""

    def __init__(self, frames, cols, dt, diverged):
        self.frames = frames
        self.cols = cols
        self.dt = float(dt)
        self.diverged = diverged
        self.i = 0

    def __len__(self) -> int:
        return len(self.frames)

    def at_end(self) -> bool:
        return self.i >= len(self.frames) - 1

    def advance(self, n: int) -> None:
        self.i = min(self.i + max(0, n), len(self.frames) - 1)

    def seek_end(self) -> None:
        self.i = len(self.frames) - 1

    def payload(self) -> dict:
        """Stato del fotogramma corrente e storia *troncata* lì: i grafici crescono."""
        state, ctrl, r = self.frames[self.i]
        return {"cols": {k: v[:self.i + 1] for k, v in self.cols.items()},
                "state": state, "ctrl": ctrl, "r": r, "t": (self.i + 1) * self.dt}


class RunManager(QObject):
    frame = Signal(dict)
    finished = Signal()
    diverged = Signal()
    ghostsChanged = Signal(list)
    runningChanged = Signal(bool)

    def __init__(self, plant_key="drone", controller_key="pid", reference_key="step", parent=None):
        super().__init__(parent)
        self.plant = PLANTS[plant_key]()
        self.controller = CONTROLLERS[controller_key]()
        self.reference = REFERENCES[reference_key](self.plant.y_range)
        self.sim = Simulator(self.plant, self.controller, self.reference,
                             history_seconds=LIVE_WINDOW, rolling=True)
        self.mode = "live"
        self.speed = 1.0
        self.duration = 15.0
        self.events = {"gust": (False, 6.0), "carico": (False, 10.0)}
        self.ghosts: list = []
        self._replay: _Replay | None = None
        self._step_acc = 0.0  # passi di simulazione maturati ma non ancora fatti (velocità < 1×)
        self.timer = QTimer(self)
        self.timer.setInterval(TICK_MS)
        self.timer.timeout.connect(self._tick)

    # --- stato ------------------------------------------------------------
    def running(self) -> bool:
        return self.timer.isActive()

    def start(self) -> None:
        self._step_acc = 0.0
        self.timer.start()
        self.runningChanged.emit(True)

    def pause(self) -> None:
        self.timer.stop()
        self.runningChanged.emit(False)

    def play(self) -> None:
        if self.mode == "live":
            self.start()
        else:
            self._start_experiment()

    def reset(self) -> None:
        self.timer.stop()
        self._replay = None
        self.sim.reset()
        self._emit_frame()
        if self.mode == "live":
            self.start()
        else:
            self.runningChanged.emit(False)

    # --- configurazione ---------------------------------------------------
    def set_mode(self, mode: str) -> None:
        self.timer.stop()
        self._replay = None
        self.sim.set_events([])  # gli eventi programmati valgono solo nella run che li ha armati
        self.mode = mode
        if mode == "live":
            if self.speed == "instant":
                self.speed = 1.0
            self.sim.set_history(rolling=True, seconds=LIVE_WINDOW)
            self.start()
        else:
            self.sim.set_history(rolling=False, seconds=self.duration)
            self.runningChanged.emit(False)
        self._emit_frame()

    def set_speed(self, speed) -> None:
        self.speed = speed

    def set_duration(self, seconds: float) -> None:
        self.duration = float(seconds)
        if self.mode != "live":
            self.timer.stop()
            self._replay = None
            self.sim.set_history(rolling=False, seconds=self.duration)
            self._emit_frame()
            self.runningChanged.emit(False)

    def set_events(self, events: dict) -> None:
        self.events = dict(events)

    def set_noise(self, sigma: float) -> None:
        self.sim.noise_sigma = float(sigma)

    def trigger_gust(self) -> None:
        """Disturbo impulsivo del sistema (raffica per il drone), adesso."""
        self.sim.add_gust(self.plant.impulse.at(self.sim.t))

    def set_plant(self, key: str) -> None:
        self.timer.stop()
        self._replay = None
        self.plant = PLANTS[key]()
        self.reference = REFERENCES[self.reference.key](self.plant.y_range)
        self.sim.set_reference(self.reference)
        self.sim.set_plant(self.plant)  # azzera tutto e riallinea il controllore
        self.clear_ghosts()  # le run di un altro sistema non sono confrontabili (altre unità)
        self._emit_frame()
        if self.mode == "live":
            self.start()
        else:
            self.runningChanged.emit(False)

    def set_controller(self, key: str) -> None:
        self.controller = CONTROLLERS[key]()
        self.sim.set_controller(self.controller)
        self._emit_frame()

    def set_reference(self, key: str) -> None:
        self.reference = REFERENCES[key](self.plant.y_range)
        self.sim.set_reference(self.reference)

    # --- esperimento -------------------------------------------------------
    def _arm_events(self) -> None:
        gust_on, gust_t = self.events["gust"]
        carico_on, carico_t = self.events["carico"]
        events = []
        if carico_on and self.plant.load_key:
            # il carico parte staccato e si aggancia a carico_t; al reset torna com'era
            events = [ScheduledEvent(0.0, self.plant.load_key, False),
                      ScheduledEvent(carico_t, self.plant.load_key, True)]
        self.sim.set_events(events)
        self.sim.reset()  # svuota storia e disturbi, riarma gli eventi
        if gust_on:
            self.sim.add_gust(self.plant.impulse.at(gust_t))

    def _start_experiment(self) -> None:
        self.timer.stop()
        self.sim.set_history(rolling=False, seconds=self.duration)
        self._arm_events()
        frames, diverged = [], False
        try:
            while self.sim.t < self.duration - 1e-9:
                self.sim.step()
                frames.append((self.plant.state(), dict(self.controller.last), self.sim.last_r))
        except SimulationDiverged:
            diverged = True  # si riproduce lo stesso: la divergenza si guarda
        if not frames:
            self._replay = None
            self._emit_frame()
            (self.diverged if diverged else self.finished).emit()
            return
        self._replay = _Replay(frames, self.sim.history.copy(), self.sim.dt, diverged)
        if self.speed == "instant":
            self._finish_replay()
        else:
            self._emit_replay()
            self.start()

    def _finish_replay(self) -> None:
        self._replay.seek_end()
        self._emit_replay()
        self.pause()
        (self.diverged if self._replay.diverged else self.finished).emit()

    # --- ciclo -------------------------------------------------------------
    def _steps_this_tick(self, dt: float) -> int:
        """Passi da fare in questo tick. La parte frazionaria si accumula: a 0.25× si fa
        mezzo passo per tick, cioè un passo ogni due tick (arrotondando sarebbe 0.5×)."""
        speed = self.speed if isinstance(self.speed, (int, float)) else 1.0
        self._step_acc += TICK_MS / 1000.0 * speed / dt
        n = int(self._step_acc + 1e-9)
        self._step_acc -= n
        return n

    def _tick(self) -> None:
        """In esperimento scorre la run precalcolata; in live simula davvero."""
        if self._replay is not None:
            n = self._steps_this_tick(self._replay.dt)
            if n == 0:
                return
            self._replay.advance(n)
            if self._replay.at_end():
                self._finish_replay()
            else:
                self._emit_replay()
            return
        n = self._steps_this_tick(self.sim.dt)
        if n == 0:
            return
        try:
            for _ in range(n):
                self.sim.step()
            self._emit_frame()
        except SimulationDiverged:
            self.pause()
            self.diverged.emit()

    def _emit_replay(self) -> None:
        f = self._replay.payload()
        f["xrange"] = (0.0, self.duration)
        self.frame.emit(f)

    def _emit_frame(self) -> None:
        t = self.sim.t
        if self.mode == "live":
            xrange = (max(0.0, t - LIVE_WINDOW), max(t, LIVE_WINDOW))
        else:
            xrange = (0.0, self.duration)
        self.frame.emit({
            "cols": self.sim.history.columns(),
            "state": self.plant.state(),
            "ctrl": dict(self.controller.last),
            "r": self.sim.last_r,
            "xrange": xrange,
            "t": t,
        })

    # --- metriche e fantasmi --------------------------------------------------
    def current_metrics(self) -> dict:
        cols = self.sim.history.columns()
        if len(cols["t"]) < 2:
            return {}
        if self.reference.is_step:
            return step_metrics(cols["t"], cols["r"], cols["y"])
        return tracking_metrics(cols["t"], cols["r"], cols["y"])

    def freeze_ghost(self) -> None:
        if len(self.sim.history) == 0:
            return
        self.ghosts.append((self.controller.label(), self.sim.history.copy(), self.current_metrics()))
        if len(self.ghosts) > MAX_GHOSTS:
            self.ghosts.pop(0)
        self.ghostsChanged.emit(list(self.ghosts))

    def clear_ghosts(self) -> None:
        self.ghosts = []
        self.ghostsChanged.emit([])
