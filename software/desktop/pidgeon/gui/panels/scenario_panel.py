from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QGridLayout, QGroupBox, QHBoxLayout,
                               QLabel, QPushButton, QRadioButton, QVBoxLayout, QWidget)

SPEEDS = [("0.25×", 0.25), ("0.5×", 0.5), ("1×", 1.0), ("2×", 2.0), ("4×", 4.0), ("istantaneo", "instant")]


class ScenarioPanel(QWidget):
    modeChanged = Signal(str)
    durationChanged = Signal(float)
    speedChanged = Signal(object)
    eventsChanged = Signal(dict)
    playClicked = Signal()
    pauseClicked = Signal()
    resetClicked = Signal()
    gustClicked = Signal()
    freezeClicked = Signal()
    clearGhostsClicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)

        # modalità
        self.radio_live = QRadioButton("Live")
        self.radio_exp = QRadioButton("Esperimento")
        self.radio_live.setChecked(True)
        row = QHBoxLayout()
        row.addWidget(QLabel("Modalità"))
        row.addWidget(self.radio_live)
        row.addWidget(self.radio_exp)
        row.addStretch(1)
        lay.addLayout(row)

        # durata e velocità
        grid = QGridLayout()
        grid.addWidget(QLabel("Durata [s]"), 0, 0)
        self.duration_spin = QDoubleSpinBox()
        self.duration_spin.setRange(5.0, 60.0)
        self.duration_spin.setValue(15.0)
        self.duration_spin.setDecimals(0)
        self.duration_spin.setEnabled(False)
        grid.addWidget(self.duration_spin, 0, 1)
        grid.addWidget(QLabel("Velocità"), 1, 0)
        self.speed_combo = QComboBox()
        for text, value in SPEEDS:
            self.speed_combo.addItem(text, value)
        self.speed_combo.setCurrentIndex(2)
        grid.addWidget(self.speed_combo, 1, 1)
        lay.addLayout(grid)

        # eventi programmati (solo esperimento)
        self.events_box = QGroupBox("Eventi programmati")
        eg = QGridLayout(self.events_box)
        self.gust_check = QCheckBox("Raffica a t =")
        self.gust_time = QDoubleSpinBox(); self.gust_time.setRange(0.0, 60.0); self.gust_time.setValue(6.0)
        self.carico_check = QCheckBox("Carico attivo da t =")
        self.carico_time = QDoubleSpinBox(); self.carico_time.setRange(0.0, 60.0); self.carico_time.setValue(10.0)
        eg.addWidget(self.gust_check, 0, 0); eg.addWidget(self.gust_time, 0, 1)
        eg.addWidget(self.carico_check, 1, 0); eg.addWidget(self.carico_time, 1, 1)
        self.events_box.setEnabled(False)
        lay.addWidget(self.events_box)

        # pulsanti
        self.btn_play = QPushButton("▶ Play")
        self.btn_pause = QPushButton("❚❚ Pausa")
        self.btn_reset = QPushButton("↺ Reset")
        self.btn_gust = QPushButton("💨 Raffica")
        self.btn_freeze = QPushButton("Congela fantasma")
        self.btn_clear = QPushButton("Pulisci fantasmi")
        # ruolo semantico letto dallo stylesheet del tema (colore del pulsante)
        for btn, role in ((self.btn_play, "play"), (self.btn_pause, "pause"), (self.btn_gust, "gust")):
            btn.setProperty("role", role)
        bg = QGridLayout()
        bg.addWidget(self.btn_play, 0, 0); bg.addWidget(self.btn_pause, 0, 1); bg.addWidget(self.btn_reset, 0, 2)
        bg.addWidget(self.btn_gust, 1, 0); bg.addWidget(self.btn_freeze, 1, 1); bg.addWidget(self.btn_clear, 1, 2)
        lay.addLayout(bg)

        # segnali
        self.radio_live.toggled.connect(self._mode_toggled)
        self.duration_spin.valueChanged.connect(self.durationChanged)
        self.speed_combo.currentIndexChanged.connect(lambda i: self.speedChanged.emit(self.speed_combo.itemData(i)))
        for w in (self.gust_check, self.carico_check):
            w.toggled.connect(self._emit_events)
        for w in (self.gust_time, self.carico_time):
            w.valueChanged.connect(self._emit_events)
        self.btn_play.clicked.connect(self.playClicked)
        self.btn_pause.clicked.connect(self.pauseClicked)
        self.btn_reset.clicked.connect(self.resetClicked)
        self.btn_gust.clicked.connect(self.gustClicked)
        self.btn_freeze.clicked.connect(self.freezeClicked)
        self.btn_clear.clicked.connect(self.clearGhostsClicked)
        self._apply_mode()

    def set_plant(self, plant) -> None:
        """Etichette dei disturbi: ogni sistema ha i suoi (raffica e carico, pezzo freddo e sportello)."""
        self.gust_check.setText(f"{plant.impulse.label} a t =")
        self.btn_gust.setText(f"💨 {plant.impulse.label}")
        has_load = bool(plant.load_key)
        self.carico_check.setText(f"{plant.load_label} da t =" if has_load else "—")
        self.carico_check.setEnabled(has_load)
        self.carico_time.setEnabled(has_load)
        if not has_load:
            self.carico_check.setChecked(False)

    def _mode_toggled(self, _checked) -> None:
        self._apply_mode()
        self.modeChanged.emit(self.mode())

    def _apply_mode(self) -> None:
        live = self.mode() == "live"
        self.duration_spin.setEnabled(not live)
        self.events_box.setEnabled(not live)
        # in esperimento la run è precalcolata: una raffica estemporanea non avrebbe
        # dove inserirsi, si programma dagli «Eventi programmati» qui sopra
        self.btn_gust.setEnabled(live)
        instant = self.speed_combo.findData("instant")
        self.speed_combo.model().item(instant).setEnabled(not live)
        if live and self.speed_combo.currentIndex() == instant:
            self.speed_combo.setCurrentIndex(2)
        if not live:
            self.btn_play.setEnabled(True)

    def _emit_events(self, *_):
        self.eventsChanged.emit(self.events())

    def mode(self) -> str:
        return "live" if self.radio_live.isChecked() else "esperimento"

    def duration(self) -> float:
        return float(self.duration_spin.value())

    def speed(self):
        return self.speed_combo.currentData()

    def events(self) -> dict:
        return {"gust": (self.gust_check.isChecked(), float(self.gust_time.value())),
                "carico": (self.carico_check.isChecked(), float(self.carico_time.value()))}

    def set_running(self, running: bool) -> None:
        # In esperimento Play resta sempre attivo: una nuova run interrompe quella in corso.
        # In live Play serve solo a riprendere dopo Pausa.
        self.btn_play.setEnabled(not running or self.mode() != "live")
        self.btn_pause.setEnabled(running)
