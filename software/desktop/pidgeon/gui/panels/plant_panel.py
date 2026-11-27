from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QVBoxLayout, QWidget

from pidgeon.core.params import Param
from pidgeon.core.registry import PLANTS
from pidgeon.gui.widgets import ConfigForm, ParamSlider


class PlantPanel(QWidget):
    plantChanged = Signal(str)
    paramChanged = Signal(str, object)
    noiseChanged = Signal(float)

    def __init__(self, keys, parent=None):
        super().__init__(parent)
        self.combo = QComboBox()
        for key in keys:
            self.combo.addItem(PLANTS[key].name, key)
        self.form = ConfigForm()
        self.noise = ParamSlider(self._noise_param("m", 20.0))
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.addWidget(self.combo)
        self.lay.addWidget(self.form)
        self.lay.addWidget(self.noise)
        self.combo.currentIndexChanged.connect(lambda i: self.plantChanged.emit(self.combo.itemData(i)))
        self.form.changed.connect(self.paramChanged)
        self.noise.valueChanged.connect(self.noiseChanged)

    @staticmethod
    def _noise_param(unit: str, span: float) -> Param:
        return Param("sigma", "Rumore di misura σ", unit, 0.0, span / 40, 0.0, span / 2000, 2)

    def set_plant(self, plant) -> None:
        self.form.set_object(plant)
        span = float(plant.y_range[1] - plant.y_range[0])
        if (self.noise.p.unit, self.noise.p.max) != (plant.y_unit, span / 40):
            old = self.noise
            self.noise = ParamSlider(self._noise_param(plant.y_unit, span))
            self.lay.replaceWidget(old, self.noise)
            old.deleteLater()
            self.noise.valueChanged.connect(self.noiseChanged)
            self.noiseChanged.emit(0.0)
        idx = self.combo.findData(plant.key)
        if idx >= 0 and idx != self.combo.currentIndex():
            self.combo.blockSignals(True)
            self.combo.setCurrentIndex(idx)
            self.combo.blockSignals(False)

    def current_key(self) -> str:
        return self.combo.currentData()
