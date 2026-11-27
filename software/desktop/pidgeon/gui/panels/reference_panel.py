from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QVBoxLayout, QWidget

from pidgeon.core.registry import REFERENCES
from pidgeon.gui.widgets import ConfigForm


class ReferencePanel(QWidget):
    referenceChanged = Signal(str)
    paramChanged = Signal(str, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.combo = QComboBox()
        for key, cls in REFERENCES.items():
            self.combo.addItem(cls.name, key)
        self.form = ConfigForm()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.combo)
        lay.addWidget(self.form)
        self.combo.currentIndexChanged.connect(lambda i: self.referenceChanged.emit(self.combo.itemData(i)))
        self.form.changed.connect(self.paramChanged)

    def set_reference(self, ref) -> None:
        self.form.set_object(ref)
        idx = self.combo.findData(ref.key)
        if idx >= 0 and idx != self.combo.currentIndex():
            self.combo.blockSignals(True)
            self.combo.setCurrentIndex(idx)
            self.combo.blockSignals(False)

    def set_live(self, live: bool) -> None:
        """Abilita i riferimenti live_only solo in modalità live; se selezionati, torna al gradino."""
        model = self.combo.model()
        for i in range(self.combo.count()):
            key = self.combo.itemData(i)
            if REFERENCES[key].live_only:
                model.item(i).setEnabled(live)
                if not live and self.combo.currentIndex() == i:
                    self.combo.setCurrentIndex(self.combo.findData("step"))

    def current_key(self) -> str:
        return self.combo.currentData()
