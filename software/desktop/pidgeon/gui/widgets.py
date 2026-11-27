"""Widget generici costruiti dai descrittori del core."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QHBoxLayout, QLabel, QSizePolicy,
                               QSlider, QToolButton, QVBoxLayout, QWidget)

from pidgeon.core.params import Choice, Param, Toggle

LABEL_WIDTH = 120


class ParamSlider(QWidget):
    """Slider + casella numerica per un Param, sempre sincronizzati."""

    valueChanged = Signal(float)

    def __init__(self, p: Param, parent=None):
        super().__init__(parent)
        self.p = p
        self._span = p.max - p.min
        self._n = max(1, int(round(self._span / p.step))) if self._span > 0 else 1
        self._updating = False

        text = p.label + (f" [{p.unit}]" if p.unit else "")
        self.label = QLabel(text)
        self.label.setMinimumWidth(LABEL_WIDTH)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, self._n)
        self.spin = QDoubleSpinBox()
        self.spin.setDecimals(p.decimals)
        self.spin.setRange(p.min, p.max)
        self.spin.setSingleStep(p.step)
        self.spin.setKeyboardTracking(False)
        self.spin.setMinimumWidth(80)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.label)
        lay.addWidget(self.slider, 1)
        lay.addWidget(self.spin)

        self.slider.valueChanged.connect(self._from_slider)
        self.spin.valueChanged.connect(self._from_spin)
        self.set_value(p.default)

    def value(self) -> float:
        return self.spin.value()

    def set_value(self, v: float) -> None:
        self._updating = True
        self.spin.setValue(v)
        self.slider.setValue(self._to_int(v))
        self._updating = False

    def _to_int(self, v: float) -> int:
        if self._span <= 0:
            return 0
        return int(round((v - self.p.min) / self._span * self._n))

    def _from_slider(self, i: int) -> None:
        if self._updating:
            return
        v = self.p.min + i * self._span / self._n
        self._updating = True
        self.spin.setValue(v)
        self._updating = False
        self.valueChanged.emit(self.spin.value())

    def _from_spin(self, v: float) -> None:
        if self._updating:
            return
        self._updating = True
        self.slider.setValue(self._to_int(v))
        self._updating = False
        self.valueChanged.emit(v)


class ChoiceBox(QWidget):
    valueChanged = Signal(object)

    def __init__(self, c: Choice, parent=None):
        super().__init__(parent)
        self.c = c
        self.label = QLabel(c.label)
        self.label.setMinimumWidth(LABEL_WIDTH)
        self.combo = QComboBox()
        for value, text in c.options:
            self.combo.addItem(text, value)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.label)
        lay.addWidget(self.combo, 1)
        self.set_value(c.default)
        self.combo.currentIndexChanged.connect(lambda i: self.valueChanged.emit(self.combo.itemData(i)))

    def value(self):
        return self.combo.currentData()

    def set_value(self, v) -> None:
        idx = self.combo.findData(v)
        if idx >= 0:
            self.combo.blockSignals(True)
            self.combo.setCurrentIndex(idx)
            self.combo.blockSignals(False)


class ToggleBox(QWidget):
    valueChanged = Signal(bool)

    def __init__(self, t: Toggle, parent=None):
        super().__init__(parent)
        self.t = t
        self.check = QCheckBox(t.label)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.check)
        self.set_value(t.default)
        self.check.toggled.connect(self.valueChanged.emit)

    def value(self) -> bool:
        return self.check.isChecked()

    def set_value(self, v: bool) -> None:
        self.check.blockSignals(True)
        self.check.setChecked(bool(v))
        self.check.blockSignals(False)


class ConfigForm(QWidget):
    """Colonna di widget costruita da obj.params(); scrive su obj.set e gestisce la visibilità."""

    changed = Signal(str, object)

    def __init__(self, obj=None, parent=None):
        super().__init__(parent)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(4)
        self.obj = None
        self.widgets: dict = {}
        self.set_object(obj)

    def set_object(self, obj) -> None:
        while self._layout.count():
            item = self._layout.takeAt(0)
            if item.widget() is not None:
                item.widget().setParent(None)
                item.widget().deleteLater()
        self.widgets = {}
        self.obj = obj
        if obj is None:
            return
        for d in obj.params():
            if isinstance(d, Param):
                w = ParamSlider(d)
            elif isinstance(d, Choice):
                w = ChoiceBox(d)
            else:
                w = ToggleBox(d)
            w.set_value(obj.get(d.key))
            w.valueChanged.connect(lambda v, k=d.key: self._on_changed(k, v))
            self.widgets[d.key] = (d, w)
            self._layout.addWidget(w)
        self.refresh_visibility()

    def _on_changed(self, key, value) -> None:
        self.obj.set(key, value)
        self.refresh_visibility()
        self.changed.emit(key, self.obj.get(key))

    def apply(self, key: str, value) -> None:
        """Imposta un parametro come se l'utente avesse mosso il widget (usato dalle lezioni)."""
        d, w = self.widgets[key]  # KeyError se il parametro non esiste
        w.set_value(value)
        self._on_changed(key, w.value())

    def refresh_visibility(self) -> None:
        for d, w in self.widgets.values():
            w.setVisible(self.obj.is_visible(d))

    def sync_from_object(self) -> None:
        for key, (d, w) in self.widgets.items():
            w.set_value(self.obj.get(key))
        self.refresh_visibility()


class CollapsibleBox(QWidget):
    """Titolo cliccabile che mostra/nasconde il contenuto."""

    def __init__(self, title: str, content: QWidget, parent=None):
        super().__init__(parent)
        self.button = QToolButton()
        self.button.setText(title)
        self.button.setCheckable(True)
        self.button.setChecked(True)
        self.button.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.button.setArrowType(Qt.DownArrow)
        self.button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.button.setStyleSheet("QToolButton { font-weight: bold; text-align: left; }")
        self.content = content
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 6)
        lay.addWidget(self.button)
        lay.addWidget(self.content)
        self.button.toggled.connect(self._toggle)

    def _toggle(self, on: bool) -> None:
        self.content.setVisible(on)
        self.button.setArrowType(Qt.DownArrow if on else Qt.RightArrow)
