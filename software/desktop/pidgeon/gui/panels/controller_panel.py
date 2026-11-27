from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QVBoxLayout, QWidget

from pidgeon.core.registry import CONTROLLERS
from pidgeon.gui.widgets import ConfigForm


class ControllerPanel(QWidget):
    controllerChanged = Signal(str)
    paramChanged = Signal(str, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.combo = QComboBox()
        for key, cls in CONTROLLERS.items():
            self.combo.addItem(cls.name, key)
        self.form = ConfigForm()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.combo)
        lay.addWidget(self.form)
        self.combo.currentIndexChanged.connect(lambda i: self.controllerChanged.emit(self.combo.itemData(i)))
        self.form.changed.connect(self.paramChanged)

    def set_controller(self, ctrl) -> None:
        self.form.set_object(ctrl)
        idx = self.combo.findData(ctrl.key)
        if idx >= 0 and idx != self.combo.currentIndex():
            self.combo.blockSignals(True)
            self.combo.setCurrentIndex(idx)
            self.combo.blockSignals(False)

    def current_key(self) -> str:
        return self.combo.currentData()
