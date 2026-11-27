"""Disegno del drone: quadricottero visto di lato con gondole, eliche, getti, riferimento,
vento, carico e riquadro informativo. Tutti i colori vengono dal tema.

Accanto al drone vivo volano le *sagome* delle run congelate (i fantasmi): stessa
quota della run precedente allo stesso istante, così il confronto fra due tarature
si legge in verticale invece che solo sui grafici.
"""
from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (QGraphicsEllipseItem, QGraphicsLineItem, QGraphicsPathItem,
                               QGraphicsPolygonItem, QGraphicsRectItem, QGraphicsSimpleTextItem)

from pidgeon.gui.animations.base import PlantAnimation, register_animation
from pidgeon.gui.theme import Theme

W, H = 400, 600
GROUND_H, TOP_MARGIN = 44, 48
FLAME_PX = 70.0        # lunghezza del getto a spinta massima
GONDOLA_X = 78         # distanza delle gondole dal centro
GHOST_W = 2.5          # spessore del contorno delle sagome
GHOST_DX = (-30, 30)         # le sagome volano in formazione: non spariscono dietro al drone vivo
GHOST_LABEL_DY = (-40, 30)   # targhette sfalsate: leggibili anche a pari quota


def _arrow_down() -> QPolygonF:
    return QPolygonF([QPointF(-4, 0), QPointF(4, 0), QPointF(4, 30), QPointF(12, 30),
                      QPointF(0, 45), QPointF(-12, 30), QPointF(-4, 30)])


def _flame(length: float, half_w: float) -> QPolygonF:
    return QPolygonF([QPointF(-half_w, 0), QPointF(half_w, 0), QPointF(0, length)])


def _no_pen() -> QPen:
    return QPen(Qt.NoPen)


class _GhostDrone:
    """Contorno di una run congelata: corpo, braccio, gondole ed eliche, senza getti."""

    def __init__(self, scene, slot: int):
        self.group = QGraphicsRectItem(0, 0, 0, 0)
        self.group.setPen(_no_pen())
        self.group.setZValue(-0.5)  # dietro al drone vivo
        scene.addItem(self.group)
        body = QPainterPath()
        body.addRoundedRect(QRectF(-36, -12, 72, 24), 8, 8)
        self.body = QGraphicsPathItem(body)
        self.arm = QGraphicsLineItem(-GONDOLA_X, -4, GONDOLA_X, -4)
        self.gondola_l = QGraphicsRectItem(-GONDOLA_X - 9, -20, 18, 22)
        self.gondola_r = QGraphicsRectItem(GONDOLA_X - 9, -20, 18, 22)
        self.disc_l = QGraphicsEllipseItem(-GONDOLA_X - 34, -27, 68, 8)
        self.disc_r = QGraphicsEllipseItem(GONDOLA_X - 34, -27, 68, 8)
        self.chip = QGraphicsRectItem(0, 0, 0, 0)
        self.label = QGraphicsSimpleTextItem("")
        self.label.setFont(QFont("Sans", 9, QFont.Bold))
        self.outlines = (self.body, self.gondola_l, self.gondola_r, self.disc_l, self.disc_r)
        self.shapes = (*self.outlines, self.arm)
        for it in (*self.shapes, self.chip, self.label):
            it.setParentItem(self.group)
        self.dx = GHOST_DX[slot % len(GHOST_DX)]
        self.label_dy = GHOST_LABEL_DY[slot % len(GHOST_LABEL_DY)]
        self.t = np.empty(0)
        self.y = np.empty(0)
        self.color = "#888888"
        self.set_run("", None, self.color)

    def set_run(self, label: str, cols, color: str) -> None:
        self.label.setText(label)
        self.t = np.asarray(cols["t"]) if cols is not None else np.empty(0)
        self.y = np.asarray(cols["y"]) if cols is not None else np.empty(0)
        self.set_color(color)
        self._layout_label()
        self.set_visible(False)

    def _layout_label(self) -> None:
        """Targhetta centrata sulla sagoma: così resta dentro la scena anche se lunga."""
        r = self.label.boundingRect()
        x = max(-self.dx - W / 2 + 4, -r.width() / 2)  # mai fuori dal bordo sinistro
        self.label.setPos(x, self.label_dy)
        self.chip.setRect(x - 5, self.label_dy - 2, r.width() + 10, r.height() + 4)
        self.chip.setVisible(bool(self.label.text()))

    def apply_theme(self, theme: Theme) -> None:
        self.group.setOpacity(theme.ghost_alpha / 255.0 + 0.3)  # contorni: più tenui sparirebbero
        self.chip.setBrush(QBrush(theme.qcolor("info_bg", 215)))
        self.chip.setPen(QPen(QColor(theme.border), 1))

    def set_color(self, color: str) -> None:
        self.color = color
        pen = QPen(QColor(color), GHOST_W, Qt.SolidLine, Qt.RoundCap)
        for it in self.outlines:
            it.setPen(pen)
            it.setBrush(QBrush(Qt.NoBrush))  # solo contorno: il drone vivo resta pieno
        self.arm.setPen(QPen(QColor(color), GHOST_W + 1, Qt.SolidLine, Qt.RoundCap))
        self.label.setBrush(QBrush(QColor(color)))

    def set_visible(self, visible: bool) -> None:
        self.group.setVisible(visible)

    def altitude_at(self, t: float):
        """Quota della run congelata all'istante ``t``; ``None`` se la run è finita prima."""
        if len(self.t) < 2 or t > self.t[-1] + 1e-9:
            return None
        return float(np.interp(t, self.t, self.y))


@register_animation("drone")
class DroneAnimation(PlantAnimation):
    def __init__(self, plant, parent=None):
        super().__init__(plant, parent)
        s = self._scene
        s.setSceneRect(0, 0, W, H)
        self.z_max = float(plant.y_range[1])
        self.angle = 0.0
        self._ghosts: list[_GhostDrone] = []
        self._ghost_z: list = []

        # suolo e piazzola
        self.ground = s.addRect(0, H - GROUND_H, W, GROUND_H, _no_pen())
        self.grass = s.addRect(0, H - GROUND_H, W, 7, _no_pen())
        self.pad = s.addRect(W / 2 - 70, H - GROUND_H - 4, 140, 6, _no_pen())
        self.pad_h = QGraphicsSimpleTextItem("H")
        self.pad_h.setFont(QFont("Sans", 9, QFont.Bold))
        self.pad_h.setPos(W / 2 - 5, H - GROUND_H + 10)
        s.addItem(self.pad_h)

        # scala in metri (tick + linea guida recessiva)
        self._ticks: list = []

        # riferimento: linea tratteggiata + bandierina
        self.ref_line = s.addLine(30, 0, W, 0)
        self.ref_flag = s.addRect(0, 0, 92, 22, _no_pen())
        self.ref_text = QGraphicsSimpleTextItem("")
        self.ref_text.setFont(QFont("Sans", 10, QFont.Bold))
        s.addItem(self.ref_text)

        # vento
        self.wind = QGraphicsPolygonItem(_arrow_down())
        self.wind.setPen(_no_pen())
        s.addItem(self.wind)
        self.wind_text = QGraphicsSimpleTextItem("vento")
        self.wind_text.setFont(QFont("Sans", 10, QFont.Bold))
        s.addItem(self.wind_text)

        # drone: un item "vuoto" fa da genitore, l'origine è il centro del corpo
        self.group = QGraphicsRectItem(0, 0, 0, 0)
        self.group.setPen(_no_pen())
        s.addItem(self.group)

        self.flame_l = QGraphicsPolygonItem(_flame(0, 7))
        self.flame_r = QGraphicsPolygonItem(_flame(0, 7))
        self.core_l = QGraphicsPolygonItem(_flame(0, 3))
        self.core_r = QGraphicsPolygonItem(_flame(0, 3))
        for f, x in ((self.flame_l, -GONDOLA_X), (self.flame_r, GONDOLA_X),
                     (self.core_l, -GONDOLA_X), (self.core_r, GONDOLA_X)):
            f.setPen(_no_pen())
            f.setPos(x, 4)
        self.payload_line = QGraphicsLineItem(0, 10, 0, 34)
        self.payload = QGraphicsRectItem(-11, 34, 22, 16)
        self.payload_handle = QGraphicsLineItem(-6, 34, 6, 34)
        self.arm = QGraphicsLineItem(-GONDOLA_X, -4, GONDOLA_X, -4)
        body = QPainterPath()
        body.addRoundedRect(QRectF(-36, -12, 72, 24), 8, 8)
        self.body = QGraphicsPathItem(body)
        self.gondola_l = QGraphicsRectItem(-GONDOLA_X - 9, -20, 18, 22)
        self.gondola_r = QGraphicsRectItem(GONDOLA_X - 9, -20, 18, 22)
        self.disc_l = QGraphicsEllipseItem(-GONDOLA_X - 34, -27, 68, 8)
        self.disc_r = QGraphicsEllipseItem(GONDOLA_X - 34, -27, 68, 8)
        self.blade_l = QGraphicsLineItem(-GONDOLA_X - 32, -23, -GONDOLA_X + 32, -23)
        self.blade_r = QGraphicsLineItem(GONDOLA_X - 32, -23, GONDOLA_X + 32, -23)
        self.led = QGraphicsEllipseItem(-4, -6, 8, 8)
        self.led.setPen(_no_pen())
        for it in (self.flame_l, self.flame_r, self.core_l, self.core_r, self.payload_line,
                   self.payload, self.payload_handle, self.arm, self.body, self.gondola_l,
                   self.gondola_r, self.disc_l, self.disc_r, self.blade_l, self.blade_r, self.led):
            it.setParentItem(self.group)
        self.sat_badge = QGraphicsSimpleTextItem("SATURO")
        self.sat_badge.setFont(QFont("Sans", 11, QFont.Bold))
        self.sat_badge.setParentItem(self.group)
        self.sat_badge.setPos(-self.sat_badge.boundingRect().width() / 2, -58)
        for it in (self.payload, self.payload_line, self.payload_handle, self.sat_badge):
            it.setVisible(False)

        # riquadro informativo
        self.info_bg = s.addRect(8, 8, 230, 30, _no_pen())
        self.info = QGraphicsSimpleTextItem("")
        self.info.setFont(QFont("Sans", 12, QFont.Bold))
        self.info.setPos(16, 13)
        s.addItem(self.info)

        self.apply_theme(self.theme)

    # --- tema -------------------------------------------------------------------
    def apply_theme(self, theme: Theme) -> None:
        super().apply_theme(theme)
        t = theme
        sky = QLinearGradient(0, 0, 0, H)
        sky.setColorAt(0.0, QColor(t.sky_top))
        sky.setColorAt(1.0, QColor(t.sky_bottom))
        self._scene.setBackgroundBrush(QBrush(sky))
        self.ground.setBrush(QBrush(QColor(t.ground)))
        self.grass.setBrush(QBrush(QColor(t.grass)))
        self.pad.setBrush(QBrush(QColor(t.pad)))
        self.pad_h.setBrush(QBrush(QColor(t.text_muted)))
        self.ref_line.setPen(QPen(QColor(t.ref_line), 2.5, Qt.DashLine))
        self.ref_flag.setBrush(QBrush(QColor(t.ref_line)))
        self.ref_text.setBrush(QBrush(QColor("#ffffff")))
        self.wind.setBrush(QBrush(QColor(t.wind)))
        self.wind_text.setBrush(QBrush(QColor(t.wind)))
        for f in (self.flame_l, self.flame_r):
            f.setBrush(QBrush(t.qcolor("flame", 230)))
        for f in (self.core_l, self.core_r):
            f.setBrush(QBrush(QColor(t.flame_core)))
        self.payload.setBrush(QBrush(QColor(t.payload)))
        self.payload.setPen(QPen(QColor(t.drone_body), 1))
        for line in (self.payload_line, self.payload_handle):
            line.setPen(QPen(QColor(t.drone_arm), 2))
        self.arm.setPen(QPen(QColor(t.drone_arm), 6, Qt.SolidLine, Qt.RoundCap))
        self.body.setBrush(QBrush(QColor(t.drone_body)))
        self._body_pen_normal = QPen(QColor(t.drone_arm), 1.5)
        self._body_pen_sat = QPen(QColor(t.saturation), 4)
        self.body.setPen(self._body_pen_normal)
        for g in (self.gondola_l, self.gondola_r):
            g.setBrush(QBrush(QColor(t.drone_arm)))
            g.setPen(_no_pen())
        for d in (self.disc_l, self.disc_r):
            d.setBrush(QBrush(t.qcolor("propeller", 70)))
            d.setPen(_no_pen())
        for b in (self.blade_l, self.blade_r):
            b.setPen(QPen(QColor(t.propeller), 4, Qt.SolidLine, Qt.RoundCap))
        self.led.setBrush(QBrush(QColor(t.flame_core)))
        self.sat_badge.setBrush(QBrush(QColor(t.saturation)))
        self.info_bg.setBrush(QBrush(t.qcolor("info_bg", 225)))
        self.info_bg.setPen(QPen(QColor(t.border), 1))
        self.info.setBrush(QBrush(QColor(t.info_text)))
        for g in self._ghosts:
            g.apply_theme(t)
        self._build_ticks()

    # --- geometria ---------------------------------------------------------------
    def _y(self, z: float) -> float:
        return H - GROUND_H - z / self.z_max * (H - GROUND_H - TOP_MARGIN)

    def _build_ticks(self) -> None:
        for it in self._ticks:
            self._scene.removeItem(it)
        self._ticks = []
        step = 2 if self.z_max <= 30 else 5
        t = self.theme
        z = 0.0
        while z <= self.z_max + 1e-9:
            y = self._y(z)
            guide = self._scene.addLine(0, y, W, y, QPen(t.qcolor("tick_text", 45), 1))
            guide.setZValue(-1)
            tick = self._scene.addLine(0, y, 10, y, QPen(QColor(t.tick_text), 1.5))
            label = QGraphicsSimpleTextItem(f"{z:g} m")
            label.setFont(QFont("Sans", 9))
            label.setBrush(QBrush(QColor(t.tick_text)))
            label.setPos(13, y - 7)
            self._scene.addItem(label)
            self._ticks += [guide, tick, label]
            z += step

    def _fit_scale(self, z: float, r: float) -> None:
        base = float(self.plant.y_range[1])
        quote = [z] + [q for q in self._ghost_z if q is not None]
        needed = max(base, 1.1 * r, 1.1 * max(quote))
        # cresce subito; si restringe solo con margine (evita di ricostruire la scala a ogni frame)
        if needed > self.z_max or (self.z_max > base and needed <= max(base, 0.75 * self.z_max)):
            self.z_max = needed
            self._build_ticks()

    def flame_length(self) -> float:
        return self.flame_l.polygon().boundingRect().height()

    # --- aggiornamento ---------------------------------------------------------------
    def update_state(self, state: dict, ctrl: dict, r: float) -> None:
        z, u = float(state["z"]), float(state["u"])
        u_max = max(self.plant.u_max, 1e-9)
        frac = min(max(u / u_max, 0.0), 1.0)
        self._fit_scale(z, r)

        self.group.setPos(W / 2, self._y(z))
        self._place_ghosts()

        # eliche: pala che ruota (proiezione laterale) e disco che si "riempie" con la velocità
        self.angle += 0.12 + 0.55 * frac
        half = 32 * abs(math.cos(self.angle))
        self.blade_l.setLine(-GONDOLA_X - half, -23, -GONDOLA_X + half, -23)
        self.blade_r.setLine(GONDOLA_X - half, -23, GONDOLA_X + half, -23)
        disc = self.theme.qcolor("propeller", int(40 + 120 * frac))
        for d in (self.disc_l, self.disc_r):
            d.setBrush(QBrush(disc))

        # getti
        length = FLAME_PX * frac
        for f in (self.flame_l, self.flame_r):
            f.setPolygon(_flame(length, 7))
        for c in (self.core_l, self.core_r):
            c.setPolygon(_flame(length * 0.6, 3))

        sat = bool(ctrl.get("sat", False))
        self.body.setPen(self._body_pen_sat if sat else self._body_pen_normal)
        self.sat_badge.setVisible(sat)
        carico = bool(state.get("carico", False))
        for it in (self.payload, self.payload_line, self.payload_handle):
            it.setVisible(carico)

        # riferimento con bandierina a destra
        yr = self._y(r)
        self.ref_line.setLine(30, yr, W, yr)
        self.ref_text.setText(f"r = {r:.1f} m")
        tw = self.ref_text.boundingRect().width()
        self.ref_flag.setRect(W - tw - 18, yr - 24, tw + 14, 22)
        self.ref_text.setPos(W - tw - 11, yr - 21)

        # vento
        f = float(state.get("f_dist", 0.0))
        self.wind.setVisible(f != 0.0)
        self.wind_text.setVisible(f != 0.0)
        if f != 0.0:
            yz = self._y(z)
            self.wind.setPos(W - 40, yz - 24)
            self.wind.setRotation(0 if f < 0 else 180)
            self.wind_text.setPos(W - 62, yz + 28)

        self.info.setText(f"z = {z:5.2f} m    T = {u:5.1f} N")

    # --- fantasmi --------------------------------------------------------------------
    def set_ghosts(self, ghosts) -> None:
        while len(self._ghosts) < len(ghosts):
            g = _GhostDrone(self._scene, len(self._ghosts))
            g.apply_theme(self.theme)
            self._ghosts.append(g)
        for g, (label, cols, color) in zip(self._ghosts, ghosts):
            g.set_run(label, cols, color)
        for g in self._ghosts[len(ghosts):]:
            g.set_run("", None, g.color)
        self._ghost_z = [None] * len(self._ghosts)

    def update_ghosts(self, t: float) -> None:
        self._ghost_z = [g.altitude_at(t) for g in self._ghosts]
        self._place_ghosts()

    def _place_ghosts(self) -> None:
        for g, q in zip(self._ghosts, self._ghost_z):
            g.set_visible(q is not None)
            if q is not None:
                g.group.setPos(W / 2 + g.dx, self._y(q))
