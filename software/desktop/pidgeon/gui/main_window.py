"""Finestra principale: pannelli a sinistra, animazione al centro, grafici e metriche a destra."""
from __future__ import annotations

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QApplication, QMainWindow, QScrollArea, QSplitter, QVBoxLayout, QWidget

from pidgeon.core.metrics import oscillation, reaction_curve
from pidgeon.core.registry import PLANTS
from pidgeon.gui.animations import ANIMATIONS
from pidgeon.gui.icon import app_icon
from pidgeon.gui.lesson_runner import LessonRunner
from pidgeon.gui.metrics_view import MetricsView
from pidgeon.gui.panels.lesson_panel import LessonPanel
from pidgeon.gui.panels.controller_panel import ControllerPanel
from pidgeon.gui.panels.plant_panel import PlantPanel
from pidgeon.gui.panels.reference_panel import ReferencePanel
from pidgeon.gui.panels.scenario_panel import ScenarioPanel
from pidgeon.gui.plots_view import PlotsView
from pidgeon.gui.run_manager import RunManager
from pidgeon.gui.theme import DEFAULT_THEME, THEMES, Theme
from pidgeon.gui.widgets import CollapsibleBox

FONT_MIN, FONT_MAX, FONT_DEFAULT = 10, 20, 12


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PIDgeon — Dimostratore PID")
        icon = app_icon()
        self.setWindowIcon(icon)
        QApplication.instance().setWindowIcon(icon)
        self.resize(1600, 900)
        # formato esplicito: il costruttore (org, app) ignora setDefaultFormat e va sempre nel registro
        self.settings = QSettings(QSettings.defaultFormat(), QSettings.UserScope, "DIAG", "PIDgeon")
        self.rm = RunManager()

        # colonna sinistra
        plant_keys = [k for k in PLANTS if k in ANIMATIONS]
        self.plant_panel = PlantPanel(plant_keys)
        self.ctrl_panel = ControllerPanel()
        self.ref_panel = ReferencePanel()
        self.scen_panel = ScenarioPanel()
        left = QWidget()
        vl = QVBoxLayout(left)
        for title, panel in (("Sistema", self.plant_panel), ("Controllore", self.ctrl_panel),
                             ("Riferimento", self.ref_panel), ("Scenario", self.scen_panel)):
            vl.addWidget(CollapsibleBox(title, panel))
        vl.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidget(left)
        scroll.setWidgetResizable(True)
        scroll.setFixedWidth(400)

        # colonna centrale: lezione guidata sopra, animazione sotto
        self.anim_container = QWidget()
        self.anim_layout = QVBoxLayout(self.anim_container)
        self.anim_layout.setContentsMargins(0, 0, 0, 0)
        self.lesson_panel = LessonPanel()
        self.anim_layout.addWidget(self.lesson_panel)
        self.animation = None
        self._swap_animation()
        self.lesson_runner = LessonRunner(self)

        # colonna destra
        self.plots = PlotsView()
        self.metrics = MetricsView()
        right = QWidget()
        vr = QVBoxLayout(right)
        vr.setContentsMargins(0, 0, 0, 0)
        vr.addWidget(self.plots, 1)
        vr.addWidget(self.metrics)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(scroll)
        splitter.addWidget(self.anim_container)
        splitter.addWidget(right)
        splitter.setStretchFactor(1, 2)
        splitter.setStretchFactor(2, 3)
        self.setCentralWidget(splitter)
        self.statusBar().showMessage("Pronto")

        self._build_menu()
        self.apply_font_size(int(self.settings.value("font_size", FONT_DEFAULT)))
        self.apply_theme(THEMES.get(str(self.settings.value("theme", DEFAULT_THEME.key)), DEFAULT_THEME))

        # stato iniziale dei pannelli e dei grafici
        self.plant_panel.set_plant(self.rm.plant)
        self.scen_panel.set_plant(self.rm.plant)
        self.ctrl_panel.set_controller(self.rm.controller)
        self.ref_panel.set_reference(self.rm.reference)
        self.plots.configure_plant(self.rm.plant)
        self.plots.configure_controller(self.rm.controller)
        self._u_range = (self.rm.plant.u_min, self.rm.plant.u_max)

        # collegamenti pannelli -> run manager
        self.plant_panel.plantChanged.connect(self._on_plant_changed)
        self.plant_panel.paramChanged.connect(self._on_plant_param)
        self.plant_panel.noiseChanged.connect(self.rm.set_noise)
        self.ctrl_panel.controllerChanged.connect(self._on_controller_changed)
        self.ref_panel.referenceChanged.connect(self._on_reference_changed)
        self.scen_panel.modeChanged.connect(self._on_mode_changed)
        self.scen_panel.durationChanged.connect(self.rm.set_duration)
        self.scen_panel.speedChanged.connect(self.rm.set_speed)
        self.scen_panel.eventsChanged.connect(self.rm.set_events)
        self.scen_panel.playClicked.connect(self.rm.play)
        self.scen_panel.pauseClicked.connect(self.rm.pause)
        self.scen_panel.resetClicked.connect(self.rm.reset)
        self.scen_panel.gustClicked.connect(self.rm.trigger_gust)
        self.scen_panel.freezeClicked.connect(self.rm.freeze_ghost)
        self.scen_panel.clearGhostsClicked.connect(self.rm.clear_ghosts)

        # collegamenti run manager -> viste
        self.rm.frame.connect(self._on_frame)
        self.rm.finished.connect(self._refresh_metrics)
        self.rm.finished.connect(self._apply_overlay)
        self.lesson_panel.lessonCleared.connect(lambda: self.set_overlay_request(None))
        self._overlay_request = None
        self.rm.diverged.connect(self._on_diverged)
        self.rm.ghostsChanged.connect(self._on_ghosts)
        self.rm.runningChanged.connect(self.scen_panel.set_running)

        self.lesson_panel.stepRequested.connect(self._on_lesson_step)

        self.rm.set_events(self.scen_panel.events())
        self.rm.start()

    # --- menu -----------------------------------------------------------------
    def _build_menu(self):
        vista = self.menuBar().addMenu("Vista")
        bigger = QAction("Aumenta carattere", self)
        bigger.setShortcut(QKeySequence("Ctrl++"))
        bigger.triggered.connect(lambda: self.apply_font_size(self._font_size + 1))
        smaller = QAction("Riduci carattere", self)
        smaller.setShortcut(QKeySequence("Ctrl+-"))
        smaller.triggered.connect(lambda: self.apply_font_size(self._font_size - 1))
        vista.addAction(bigger)
        vista.addAction(smaller)
        vista.addSeparator()
        self.theme_actions = {}
        for key, theme in THEMES.items():
            act = QAction(theme.name, self)
            act.setCheckable(True)
            act.triggered.connect(lambda _checked=False, k=key: self.apply_theme(THEMES[k]))
            vista.addAction(act)
            self.theme_actions[key] = act

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        app = QApplication.instance()
        app.setPalette(theme.palette())
        app.setStyleSheet(theme.stylesheet())
        self.plots.apply_theme(theme)
        if self.animation is not None:
            self.animation.apply_theme(theme)
        self._push_ghosts()
        for key, act in self.theme_actions.items():
            act.setChecked(key == theme.key)
        self.settings.setValue("theme", theme.key)

    def apply_font_size(self, size: int) -> None:
        self._font_size = max(FONT_MIN, min(FONT_MAX, int(size)))
        font = QApplication.instance().font()
        font.setPointSize(self._font_size)
        QApplication.instance().setFont(font)
        self.settings.setValue("font_size", self._font_size)

    # --- gestori -------------------------------------------------------------------
    def _swap_animation(self):
        if self.animation is not None:
            self.anim_layout.removeWidget(self.animation)
            self.animation.hide()          # deleteLater agisce solo al ritorno all'event loop:
            self.animation.setParent(None)  # nel frattempo la vecchia scena non deve restare visibile
            self.animation.deleteLater()
        self.animation = ANIMATIONS[self.rm.plant.key](self.rm.plant)
        if getattr(self, "theme", None) is not None:
            self.animation.apply_theme(self.theme)
        self.anim_layout.addWidget(self.animation, 1)
        self._push_ghosts()

    def _on_lesson_step(self, key: str, index: int):
        from pidgeon.scenarios import SCENARIOS
        step = SCENARIOS[key].steps[index]
        self.lesson_runner.apply_step(step)
        self._refresh_metrics()
        self.statusBar().showMessage(f"Lezione: {SCENARIOS[key].title} — {step.title}")

    def _on_plant_changed(self, key: str):
        self.rm.set_plant(key)
        self.plant_panel.set_plant(self.rm.plant)
        self.scen_panel.set_plant(self.rm.plant)
        self.rm.set_events(self.scen_panel.events())
        self._u_range = (self.rm.plant.u_min, self.rm.plant.u_max)
        self.ctrl_panel.set_controller(self.rm.controller)
        self.ref_panel.set_reference(self.rm.reference)
        self.plots.configure_plant(self.rm.plant)
        self._swap_animation()

    def _on_plant_param(self, key: str, _value):
        self.plots.configure_plant(self.rm.plant)
        u_range = (self.rm.plant.u_min, self.rm.plant.u_max)
        if u_range != self._u_range:  # cambiano i range di u0 e dei guadagni: ricostruisci il pannello
            self._u_range = u_range
            self.rm.controller.bind(*u_range, self.rm.plant)
            self.ctrl_panel.set_controller(self.rm.controller)

    def _on_controller_changed(self, key: str):
        self.rm.set_controller(key)
        self.ctrl_panel.set_controller(self.rm.controller)
        self.plots.configure_controller(self.rm.controller)
        self._on_ghosts(self.rm.ghosts)

    def _on_reference_changed(self, key: str):
        self.rm.set_reference(key)
        self.ref_panel.set_reference(self.rm.reference)

    def _on_mode_changed(self, mode: str):
        self.ref_panel.set_live(mode == "live")
        self.rm.set_mode(mode)
        self._push_ghosts()
        self._refresh_metrics()

    def _on_frame(self, f: dict):
        if self.animation.key == self.rm.plant.key:  # durante il cambio di sistema l'animazione è ancora quella vecchia
            self.animation.update_ghosts(f["t"])
            self.animation.update_state(f["state"], f["ctrl"], f["r"])
        self.plots.update_data(f["cols"], self.rm.sim.noise_sigma, f["xrange"])

    def ghost_color(self, i: int) -> str:
        return self.theme.ghosts[i % len(self.theme.ghosts)]

    def _refresh_metrics(self):
        rows = [("Run corrente", self.rm.current_metrics(), self.theme.output)]
        rows += [(label, m, self.ghost_color(i)) for i, (label, _cols, m) in enumerate(self.rm.ghosts)]
        self.metrics.update_rows(rows)

    def _push_ghosts(self) -> None:
        """Manda i fantasmi a grafici e animazione; nell'animazione solo in esperimento,
        dove tutte le run condividono l'asse dei tempi."""
        if getattr(self, "plots", None) is None:
            return  # chiamata da _swap_animation durante la costruzione: niente da mostrare
        ghosts = [(label, cols, self.ghost_color(i)) for i, (label, cols, _m) in enumerate(self.rm.ghosts)]
        self.plots.set_ghosts(ghosts)
        self.animation.set_ghosts(ghosts if self.rm.mode != "live" else [])
        self.animation.update_ghosts(self.rm.sim.t)

    def _on_ghosts(self, ghosts):
        self._push_ghosts()
        self._refresh_metrics()

    # --- costruzioni geometriche delle lezioni (tangente, picchi) ----------------------------
    def set_overlay_request(self, request) -> None:
        """``request``: {"kind": "tangente"|"periodo", "du": Δu} oppure None. Si disegna a fine run."""
        self._overlay_request = request
        if request is None:
            self.plots.set_overlay(None, None)

    def _apply_overlay(self) -> None:
        req = self._overlay_request
        if not req:
            return
        cols = self.rm.sim.history.columns()
        if len(cols["t"]) < 3:
            return
        if req["kind"] == "tangente":
            du = req.get("du")
            if du is None:
                du = float(cols["u"][-1] - cols["u"][0]) or None
            analysis = reaction_curve(cols["t"], cols["y"], du) if du else None
        else:
            analysis = oscillation(cols["t"], cols["r"], cols["y"])
        self.plots.set_overlay(req["kind"], analysis)

    def _on_diverged(self):
        self.statusBar().showMessage("Sistema instabile: riduci i guadagni e premi Reset")
