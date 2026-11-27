"""Pannello della lezione guidata: scelta della lezione, testo del passo, navigazione."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from pidgeon.scenarios import SCENARIOS

NONE_KEY = "__none__"


class LessonPanel(QWidget):
    """Emette ``stepRequested(scenario_key, index)`` ogni volta che un passo va applicato."""

    stepRequested = Signal(str, int)
    lessonCleared = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.combo = QComboBox()
        self.combo.addItem("Nessuna lezione (uso libero)", NONE_KEY)
        for key, sc in SCENARIOS.items():
            self.combo.addItem(sc.title, key)
        self.progress = QLabel("")
        self.progress.setObjectName("lessonProgress")
        self.btn_prev = QPushButton("◀ Indietro")
        self.btn_reapply = QPushButton("↻ Riapplica")
        self.btn_next = QPushButton("Avanti ▶")
        self.btn_next.setProperty("role", "play")
        self.caption = QLabel("")
        self.caption.setObjectName("lessonCaption")
        self.caption.setWordWrap(True)
        self.caption.setTextFormat(Qt.RichText)
        self.caption.setAlignment(Qt.AlignTop | Qt.AlignLeft)

        top = QHBoxLayout()
        top.addWidget(QLabel("Lezione"))
        top.addWidget(self.combo, 1)
        nav = QHBoxLayout()
        nav.addWidget(self.btn_prev)
        nav.addWidget(self.btn_reapply)
        nav.addWidget(self.progress, 1, Qt.AlignCenter)
        nav.addWidget(self.btn_next)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 6)
        lay.addLayout(top)
        lay.addWidget(self.caption)
        lay.addLayout(nav)

        self.index = 0
        self.combo.currentIndexChanged.connect(self._lesson_changed)
        self.btn_prev.clicked.connect(lambda: self.go_to(self.index - 1))
        self.btn_next.clicked.connect(lambda: self.go_to(self.index + 1))
        self.btn_reapply.clicked.connect(lambda: self.go_to(self.index))
        self._refresh()

    # --- stato ------------------------------------------------------------------
    def current_key(self) -> str:
        return self.combo.currentData()

    def scenario(self):
        return SCENARIOS.get(self.current_key())

    def select(self, key: str) -> None:
        self.combo.setCurrentIndex(self.combo.findData(key))

    def go_to(self, index: int) -> None:
        sc = self.scenario()
        if sc is None:
            return
        self.index = max(0, min(index, len(sc.steps) - 1))
        self._refresh()
        self.stepRequested.emit(sc.key, self.index)

    # --- interni -------------------------------------------------------------------
    def _lesson_changed(self, _i: int) -> None:
        self.index = 0
        if self.scenario() is None:
            self._refresh()
            self.lessonCleared.emit()
        else:
            self.go_to(0)

    def _refresh(self) -> None:
        sc = self.scenario()
        has = sc is not None
        for w in (self.caption, self.progress, self.btn_prev, self.btn_reapply, self.btn_next):
            w.setVisible(has)
        if not has:
            self.caption.setText("")
            return
        step = sc.steps[self.index]
        self.progress.setText(f"Passo {self.index + 1} di {len(sc.steps)}")
        self.caption.setText(f"<b>{step.title}</b><br>{step.text}")
        self.btn_prev.setEnabled(self.index > 0)
        self.btn_next.setEnabled(self.index < len(sc.steps) - 1)
