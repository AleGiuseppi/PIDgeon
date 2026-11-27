"""Animazione di un sistema: una QGraphicsView aggiornata a 50 Hz dal RunManager."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QPainter
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView

from pidgeon.gui.theme import DEFAULT_THEME, Theme

ANIMATIONS: dict[str, type] = {}


def register_animation(key: str):
    def deco(cls):
        cls.key = key
        ANIMATIONS[key] = cls
        return cls
    return deco


class PlantAnimation(QGraphicsView):
    key: str = ""

    def __init__(self, plant, parent=None):
        super().__init__(parent)
        self.plant = plant
        self.theme: Theme = DEFAULT_THEME
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setFrameShape(QGraphicsView.NoFrame)
        # scena piccola: ridisegnare tutto a ogni frame costa poco ed evita residui
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self.setMinimumWidth(300)

    def apply_theme(self, theme: Theme) -> None:
        """Ricolora la scena; le sottoclassi estendono per i propri elementi."""
        self.theme = theme
        self._scene.setBackgroundBrush(QBrush(QColor(theme.sky_bottom)))

    def update_state(self, state: dict, ctrl: dict, r: float) -> None:
        raise NotImplementedError

    # --- fantasmi: opzionali, un sistema può ignorarli ------------------------
    def set_ghosts(self, ghosts) -> None:
        """``ghosts``: (etichetta, colonne, colore) delle run congelate da affiancare."""

    def update_ghosts(self, t: float) -> None:
        """Porta i fantasmi all'istante ``t`` della run corrente."""

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fitInView(self._scene.sceneRect(), Qt.KeepAspectRatio)
