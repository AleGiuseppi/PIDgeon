"""Disegno del forno: cassa con sportello, interno che si scalda, riscaldatore che si accende,
termometro a colonna con riferimento e tacche, pezzo freddo durante l'impulso.

I fantasmi sono tacche colorate sul termometro: la temperatura della run congelata allo
stesso istante, con la targhetta della taratura.
"""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPen, QPolygonF
from PySide6.QtWidgets import (QGraphicsEllipseItem, QGraphicsPolygonItem, QGraphicsRectItem,
                               QGraphicsSimpleTextItem)

from pidgeon.gui.animations.base import PlantAnimation, register_animation
from pidgeon.gui.theme import Theme

W, H = 430, 600
BOX = (36, 110, 236, 320)          # x, y, larghezza, altezza della cassa
WALL = 14                          # spessore delle pareti
THERMO_X = 356                     # asse del termometro
THERMO_TOP, THERMO_BOTTOM = 130, 470
THERMO_W = 18
GHOST_DX = (-26, -26)
GHOST_LABEL_DY = (-22, 10)


def _no_pen() -> QPen:
    return QPen(Qt.NoPen)


def _lerp(a: QColor, b: QColor, f: float) -> QColor:
    f = min(max(f, 0.0), 1.0)
    return QColor(int(a.red() + (b.red() - a.red()) * f), int(a.green() + (b.green() - a.green()) * f),
                  int(a.blue() + (b.blue() - a.blue()) * f))


def _triangle_right() -> QPolygonF:
    return QPolygonF([QPointF(0, 0), QPointF(-12, -7), QPointF(-12, 7)])


class _GhostMark:
    """Tacca colorata sul termometro: temperatura di una run congelata allo stesso istante."""

    def __init__(self, scene, slot: int):
        self.marker = QGraphicsPolygonItem(_triangle_right())
        self.marker.setPen(_no_pen())
        self.marker.setZValue(2)
        self.label = QGraphicsSimpleTextItem("")
        self.label.setFont(QFont("Sans", 9, QFont.Bold))
        self.label.setZValue(2)
        scene.addItem(self.marker)
        scene.addItem(self.label)
        self.dx = GHOST_DX[slot % len(GHOST_DX)]
        self.label_dy = GHOST_LABEL_DY[slot % len(GHOST_LABEL_DY)]
        self.t = np.empty(0)
        self.y = np.empty(0)
        self.set_run("", None, "#888888")

    def set_run(self, label: str, cols, color: str) -> None:
        self.label.setText(label)
        self.t = np.asarray(cols["t"]) if cols is not None else np.empty(0)
        self.y = np.asarray(cols["y"]) if cols is not None else np.empty(0)
        self.marker.setBrush(QBrush(QColor(color)))
        self.label.setBrush(QBrush(QColor(color)))
        self.set_visible(False)

    def set_visible(self, visible: bool) -> None:
        self.marker.setVisible(visible)
        self.label.setVisible(visible)

    def value_at(self, t: float):
        if len(self.t) == 0 or t > self.t[-1] + 1e-9:
            return None
        return float(np.interp(t, self.t, self.y))


@register_animation("forno")
class FornoAnimation(PlantAnimation):
    def __init__(self, plant, parent=None):
        super().__init__(plant, parent)
        s = self._scene
        s.setSceneRect(0, 0, W, H)
        self.t_min, self.t_max = float(plant.y_range[0]), float(plant.y_range[1])
        self._ghosts: list[_GhostMark] = []
        x, y, w, h = BOX

        # cassa, interno, riscaldatore
        self.box = s.addRect(x, y, w, h, _no_pen())
        self.interior = s.addRect(x + WALL, y + WALL, w - 2 * WALL, h - 2 * WALL, _no_pen())
        self.heater = s.addRect(x + WALL + 16, y + h - WALL - 22, w - 2 * WALL - 32, 12, _no_pen())
        self.heater_base = s.addRect(x + WALL + 12, y + h - WALL - 8, w - 2 * WALL - 24, 6, _no_pen())
        # pezzo freddo: cubetto al centro della camera
        self.cold_piece = s.addRect(x + w / 2 - 20, y + h - WALL - 70, 40, 40, _no_pen())
        self.cold_text = QGraphicsSimpleTextItem("pezzo freddo")
        self.cold_text.setFont(QFont("Sans", 9, QFont.Bold))
        self.cold_text.setPos(x + w / 2 - 38, y + h - WALL - 92)
        s.addItem(self.cold_text)
        # sportello: chiuso = oblò sul fronte; aperto = anta ruotata fuori dalla cassa
        self.door_closed = s.addRect(x + w / 2 - 50, y + 50, 100, 70, _no_pen())
        self.door_open = QGraphicsPolygonItem(QPolygonF([
            QPointF(x + w, y + WALL), QPointF(x + w + 48, y - 24),
            QPointF(x + w + 48, y + h - WALL - 34), QPointF(x + w, y + h - WALL)]))
        self.door_open.setPen(_no_pen())
        s.addItem(self.door_open)
        self.door_text = QGraphicsSimpleTextItem("sportello aperto")
        self.door_text.setFont(QFont("Sans", 10, QFont.Bold))
        self.door_text.setPos(x + w - 60, y + h + 8)
        s.addItem(self.door_text)
        # etichetta
        self.title = QGraphicsSimpleTextItem("forno")
        self.title.setFont(QFont("Sans", 11, QFont.Bold))
        self.title.setPos(x + 4, y + h + 8)
        s.addItem(self.title)

        # termometro: canna, bulbo, mercurio, tacche, riferimento
        self.tube = s.addRect(THERMO_X - THERMO_W / 2, THERMO_TOP - 10, THERMO_W, THERMO_BOTTOM - THERMO_TOP + 20,
                              _no_pen())
        self.bulb = QGraphicsEllipseItem(THERMO_X - 20, THERMO_BOTTOM - 4, 40, 40)
        self.bulb.setPen(_no_pen())
        s.addItem(self.bulb)
        self.mercury = s.addRect(THERMO_X - 6, THERMO_BOTTOM, 12, 0, _no_pen())
        self.mercury.setZValue(1)
        self._ticks: list = []
        self.ref_marker = QGraphicsPolygonItem(QPolygonF([QPointF(0, 0), QPointF(14, -8), QPointF(14, 8)]))
        self.ref_marker.setPen(_no_pen())
        self.ref_marker.setZValue(2)
        s.addItem(self.ref_marker)
        self.ref_text = QGraphicsSimpleTextItem("")
        self.ref_text.setFont(QFont("Sans", 10, QFont.Bold))
        s.addItem(self.ref_text)

        # saturazione e riquadro informativo
        self.sat_badge = QGraphicsSimpleTextItem("SATURO")
        self.sat_badge.setFont(QFont("Sans", 11, QFont.Bold))
        self.sat_badge.setPos(x + w / 2 - 30, y + h - WALL - 50)
        self.sat_badge.setVisible(False)
        s.addItem(self.sat_badge)
        self.info_bg = s.addRect(8, 8, 250, 30, _no_pen())
        self.info = QGraphicsSimpleTextItem("")
        self.info.setFont(QFont("Sans", 12, QFont.Bold))
        self.info.setPos(16, 13)
        s.addItem(self.info)

        for it in (self.cold_piece, self.cold_text, self.door_open, self.door_text):
            it.setVisible(False)
        self.apply_theme(self.theme)

    # --- tema ------------------------------------------------------------------------
    def apply_theme(self, theme: Theme) -> None:
        super().apply_theme(theme)
        t = theme
        self.box.setBrush(QBrush(QColor(t.drone_body)))
        self.box.setPen(QPen(QColor(t.drone_arm), 2))
        self._cold = QColor(t.propeller)
        self._hot = QColor(t.flame)
        self._hottest = QColor(t.flame_core)
        self.interior.setBrush(QBrush(self._cold))
        self.heater_base.setBrush(QBrush(QColor(t.drone_arm)))
        self.heater.setBrush(QBrush(t.qcolor("flame", 40)))
        self.cold_piece.setBrush(QBrush(QColor(t.wind)))
        self.cold_piece.setPen(QPen(QColor(t.drone_arm), 1))
        self.cold_text.setBrush(QBrush(QColor(t.wind)))
        self.door_closed.setBrush(QBrush(t.qcolor("sky_top", 150)))
        self.door_closed.setPen(QPen(QColor(t.drone_arm), 3))
        self.door_open.setBrush(QBrush(QColor(t.payload)))
        self.door_text.setBrush(QBrush(QColor(t.payload)))
        self.title.setBrush(QBrush(QColor(t.tick_text)))
        self.tube.setBrush(QBrush(QColor(t.surface)))
        self.tube.setPen(QPen(QColor(t.border), 2))
        self.bulb.setBrush(QBrush(QColor(t.output)))
        self.mercury.setBrush(QBrush(QColor(t.output)))
        self.ref_marker.setBrush(QBrush(QColor(t.ref_line)))
        self.ref_text.setBrush(QBrush(QColor(t.ref_line)))
        self.sat_badge.setBrush(QBrush(QColor(t.saturation)))
        self._box_pen_normal = QPen(QColor(t.drone_arm), 2)
        self._box_pen_sat = QPen(QColor(t.saturation), 5)
        self.info_bg.setBrush(QBrush(t.qcolor("info_bg", 225)))
        self.info_bg.setPen(QPen(QColor(t.border), 1))
        self.info.setBrush(QBrush(QColor(t.info_text)))
        self._build_ticks()

    # --- geometria -------------------------------------------------------------------
    def _y(self, temp: float) -> float:
        frac = (temp - self.t_min) / (self.t_max - self.t_min)
        frac = min(max(frac, 0.0), 1.0)
        return THERMO_BOTTOM - frac * (THERMO_BOTTOM - THERMO_TOP)

    def _build_ticks(self) -> None:
        for it in self._ticks:
            self._scene.removeItem(it)
        self._ticks = []
        t = self.theme
        temp = self.t_min
        while temp <= self.t_max + 1e-9:
            y = self._y(temp)
            tick = self._scene.addLine(THERMO_X + THERMO_W / 2, y, THERMO_X + THERMO_W / 2 + 8, y,
                                       QPen(QColor(t.tick_text), 1.5))
            label = QGraphicsSimpleTextItem(f"{temp:g} °C")
            label.setFont(QFont("Sans", 9))
            label.setBrush(QBrush(QColor(t.tick_text)))
            label.setPos(THERMO_X + THERMO_W / 2 + 12, y - 7)
            self._scene.addItem(label)
            self._ticks += [tick, label]
            temp += 10.0

    # --- aggiornamento -----------------------------------------------------------------
    def update_state(self, state: dict, ctrl: dict, r: float) -> None:
        T, y, u = float(state["T"]), float(state.get("y", state["T"])), float(state["u"])
        p_eff = float(state.get("P_eff", u))
        u_max = max(self.plant.u_max, 1e-9)

        # interno: dal freddo al caldo con la temperatura della camera
        frac = (T - self.t_min) / (self.t_max - self.t_min)
        color = _lerp(self._cold, self._hot, frac * 1.6) if frac < 0.625 else _lerp(self._hot, self._hottest, (frac - 0.625) / 0.375)
        self.interior.setBrush(QBrush(color))
        # riscaldatore: luminosità con la potenza effettiva
        glow = int(30 + 225 * min(max(p_eff / u_max, 0.0), 1.0))
        self.heater.setBrush(QBrush(self.theme.qcolor("flame", glow)))

        # mercurio: legge la sonda
        top = self._y(y)
        self.mercury.setRect(THERMO_X - 6, top, 12, THERMO_BOTTOM - top)

        # riferimento
        yr = self._y(r)
        self.ref_marker.setPos(THERMO_X - THERMO_W / 2 - 4, yr)
        self.ref_text.setText(f"r = {r:.1f} °C")
        self.ref_text.setPos(THERMO_X - THERMO_W / 2 - 22 - self.ref_text.boundingRect().width(), yr - 9)

        sat = bool(ctrl.get("sat", False))
        self.box.setPen(self._box_pen_sat if sat else self._box_pen_normal)
        self.sat_badge.setVisible(sat)
        aperto = bool(state.get("sportello", False))
        self.door_open.setVisible(aperto)
        self.door_text.setVisible(aperto)
        self.door_closed.setVisible(not aperto)
        f = float(state.get("f_dist", 0.0))
        self.cold_piece.setVisible(f != 0.0)
        self.cold_text.setVisible(f != 0.0)

        self.info.setText(f"T = {y:5.1f} °C    P = {u:4.0f} W")

    # --- fantasmi ------------------------------------------------------------------------
    def set_ghosts(self, ghosts) -> None:
        while len(self._ghosts) < len(ghosts):
            self._ghosts.append(_GhostMark(self._scene, len(self._ghosts)))
        for g, (label, cols, color) in zip(self._ghosts, ghosts):
            g.set_run(label, cols, color)
        for g in self._ghosts[len(ghosts):]:
            g.set_run("", None, "#888888")

    def update_ghosts(self, t: float) -> None:
        for g in self._ghosts:
            v = g.value_at(t)
            if v is None:
                g.set_visible(False)
                continue
            yv = self._y(v)
            g.marker.setPos(THERMO_X + g.dx + 12, yv)
            g.label.setPos(THERMO_X + g.dx - 6 - g.label.boundingRect().width(), yv + g.label_dy)
            g.set_visible(True)
