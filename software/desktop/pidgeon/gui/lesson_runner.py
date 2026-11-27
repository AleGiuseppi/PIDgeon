"""Esegue i passi di una lezione agendo sui widget della finestra principale.

Passare dai widget (e non dal RunManager) garantisce che pannelli, grafici e
simulazione restino coerenti: è come se il docente avesse cliccato lui.
"""
from __future__ import annotations

from pidgeon.scenarios.base import Action, Step


class LessonRunner:
    def __init__(self, win):
        self.win = win

    def apply_step(self, step: Step) -> None:
        self.win.set_overlay_request(None)  # ogni passo riparte senza costruzioni sul grafico
        for action in step.actions:
            self.apply(action)

    def apply(self, a: Action) -> None:
        win, rm, scen = self.win, self.win.rm, self.win.scen_panel
        if a.kind == "plant":
            self._select(win.plant_panel.combo, a.value)
        elif a.kind == "controller":
            self._select(win.ctrl_panel.combo, a.value)
        elif a.kind == "reference":
            self._select(win.ref_panel.combo, a.value)
        elif a.kind == "param":
            form = {"plant": win.plant_panel.form, "controller": win.ctrl_panel.form,
                    "reference": win.ref_panel.form}[a.target]
            form.apply(a.key, a.value)
        elif a.kind == "mode":
            (scen.radio_live if a.value == "live" else scen.radio_exp).setChecked(True)
        elif a.kind == "speed":
            self._select(scen.speed_combo, a.value)
        elif a.kind == "duration":
            scen.duration_spin.setValue(a.value)
        elif a.kind == "events":
            gust_on, gust_t = a.value["gust"]
            carico_on, carico_t = a.value["carico"]
            scen.gust_time.setValue(gust_t)
            scen.carico_time.setValue(carico_t)
            scen.gust_check.setChecked(bool(gust_on))
            scen.carico_check.setChecked(bool(carico_on))
            rm.set_events(scen.events())  # anche se nessun widget è cambiato
        elif a.kind == "noise":
            win.plant_panel.noise.spin.setValue(a.value)
            rm.set_noise(a.value)
        elif a.kind == "play":
            rm.play()
        elif a.kind == "freeze":
            rm.freeze_ghost()
        elif a.kind == "clear_ghosts":
            rm.clear_ghosts()
        elif a.kind == "reset":
            rm.reset()
        elif a.kind == "gust":
            rm.trigger_gust()
        elif a.kind == "overlay":
            win.set_overlay_request(a.value)
        else:  # pragma: no cover - Action valida già i kind
            raise ValueError(a.kind)

    @staticmethod
    def _select(combo, value) -> None:
        idx = combo.findData(value)
        if idx < 0:
            raise KeyError(f"{value!r} non è tra le opzioni di {combo.objectName() or 'combo'}")
        combo.setCurrentIndex(idx)
