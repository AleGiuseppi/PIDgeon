"""Tabella delle metriche: una riga per la run corrente e una per ogni fantasma."""
from __future__ import annotations

from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableWidget, QTableWidgetItem

from pidgeon.core.metrics import METRIC_LABELS

SWATCH = 14


def _swatch(color: str) -> QIcon:
    """Quadratino del colore della run: lega la riga alla traccia e alla sagoma."""
    pm = QPixmap(SWATCH, SWATCH)
    pm.fill(QColor(color))
    return QIcon(pm)


class MetricsView(QTableWidget):
    def __init__(self, parent=None):
        headers = ["Run"] + list(METRIC_LABELS.values())
        super().__init__(0, len(headers), parent)
        self.setHorizontalHeaderLabels(headers)
        self.verticalHeader().hide()
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.setMaximumHeight(170)

    def update_rows(self, rows) -> None:
        """``rows``: (etichetta, metriche, colore) — il colore è quello della traccia."""
        self.setRowCount(len(rows))
        for i, (label, metrics, color) in enumerate(rows):
            item = QTableWidgetItem(label)
            item.setIcon(_swatch(color))
            self.setItem(i, 0, item)
            for j, key in enumerate(METRIC_LABELS, start=1):
                v = metrics.get(key)
                self.setItem(i, j, QTableWidgetItem("–" if v is None else f"{v:.2f}"))
