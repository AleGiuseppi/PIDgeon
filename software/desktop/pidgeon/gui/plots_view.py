"""Tre grafici pyqtgraph con asse tempo condiviso: uscita/riferimento, comando, contributi.

Stile da proiettore: linee spesse, griglia recessiva, font grandi, legenda sempre
presente (l'identità delle serie non è affidata al solo colore).
"""
from __future__ import annotations

import math

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QVBoxLayout, QWidget

from pidgeon.gui.theme import DEFAULT_THEME, Theme

pg.setConfigOptions(antialias=True)


def _span(values):
    """(min, max) di una serie, ignorando i NaN; ``None`` se non c'è nulla di finito."""
    if values is None or len(values) == 0:
        return None
    lo, hi = np.nanmin(values), np.nanmax(values)
    return None if not (math.isfinite(lo) and math.isfinite(hi)) else (float(lo), float(hi))


LINE_W = 3
AXIS_PT = 12
LEGEND_PT = "12pt"
# Il calcio derivativo vale centinaia di newton per pochi centesimi di secondo: lasciato
# libero, quel singolo campione scala l'asse dei contributi e schiaccia P e I. L'asse si
# ferma quindi a qualche volta l'escursione dell'attuatore e il picco esce dal quadro.
CONTRIB_SPAN = 4.0


class PlotsView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.theme: Theme = DEFAULT_THEME
        self.glw = pg.GraphicsLayoutWidget()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.glw)

        self.p_y = self.glw.addPlot(row=0, col=0)
        self.p_u = self.glw.addPlot(row=1, col=0)
        self.p_s = self.glw.addPlot(row=2, col=0)
        self.plots = (self.p_y, self.p_u, self.p_s)
        for p in self.plots:
            p.showGrid(x=True, y=True, alpha=0.25)
            p.addLegend(offset=(-10, 10), labelTextSize=LEGEND_PT)  # in alto a destra
            p.getAxis("left").setWidth(64)
        self.p_u.setXLink(self.p_y)
        self.p_s.setXLink(self.p_y)
        self.p_s.setLabel("bottom", "Tempo [s]")
        self.p_s.setLabel("left", "Contributi")

        self.c_y = self.p_y.plot(name="uscita")
        self.c_r = self.p_y.plot(name="riferimento")
        self.c_meas = self.p_y.plot(pen=None, symbol="o", symbolSize=4, symbolPen=None, name="misura")
        self.c_u = self.p_u.plot(name="comando")
        # u_nonsat può schizzare (calcio derivativo, windup): non deve dettare la scala dell'asse
        self.c_un = pg.PlotDataItem(name="non saturato")
        self.p_u.addItem(self.c_un, ignoreBounds=True)
        self.c_sat = self.p_u.plot(connect="finite", name="saturo")
        self.l_min = pg.InfiniteLine(angle=0)
        self.l_max = pg.InfiniteLine(angle=0)
        self.p_u.addItem(self.l_min)
        self.p_u.addItem(self.l_max)
        self.l_zero = pg.InfiniteLine(angle=0, pos=0.0)
        self.p_s.addItem(self.l_zero)
        self._u_span = float("inf")   # finché il sistema non è noto, nessun limite
        self._ghost_contrib = None    # estremi dei contributi dei fantasmi, in cache

        self.sig_curves: dict = {}
        self.sig_colors: dict = {}
        self._ghost_items: list = []
        self._overlay_items: list = []
        self.overlay_text = pg.TextItem("", anchor=(0, 0))
        self.overlay_text.setFont(QFont("Sans", 12, QFont.Bold))
        self.apply_theme(self.theme)

    # --- tema -----------------------------------------------------------------
    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        t = theme
        self.glw.setBackground(t.surface)
        axis_font = QFont()
        axis_font.setPointSize(AXIS_PT)
        for p in self.plots:
            for side in ("left", "bottom"):
                ax = p.getAxis(side)
                ax.setPen(pg.mkPen(t.text_muted, width=1))
                ax.setTextPen(pg.mkPen(t.text))
                ax.setStyle(tickFont=axis_font)
                ax.setGrid(60)
            self._restyle_legend(p.legend)
        for p, label in ((self.p_y, self.p_y.getAxis("left").labelText),
                         (self.p_u, self.p_u.getAxis("left").labelText),
                         (self.p_s, "Contributi")):
            p.setLabel("left", label, color=t.text, **{"font-size": f"{AXIS_PT}pt"})
        self.p_s.setLabel("bottom", "Tempo [s]", color=t.text, **{"font-size": f"{AXIS_PT}pt"})

        self.c_y.setPen(pg.mkPen(t.output, width=LINE_W))
        self.c_r.setPen(pg.mkPen(t.reference, width=LINE_W, style=Qt.DashLine))
        self.c_meas.setSymbolBrush(pg.mkBrush(t.qcolor("measurement", 130)))
        self.c_u.setPen(pg.mkPen(t.command, width=LINE_W))
        self.c_un.setPen(pg.mkPen(t.command_unsat, width=1.5, style=Qt.DashLine))
        self.c_sat.setPen(pg.mkPen(t.saturation, width=LINE_W + 3))
        for line in (self.l_min, self.l_max):
            line.setPen(pg.mkPen(t.saturation, width=1.5, style=Qt.DotLine))
        self.l_zero.setPen(pg.mkPen(t.text_muted, width=1))
        for i, key in enumerate(self.sig_curves):
            color = t.categorical[i % len(t.categorical)]
            self.sig_colors[key] = color
            self.sig_curves[key].setPen(pg.mkPen(color, width=LINE_W))

    def _restyle_legend(self, legend) -> None:
        """Colori e dimensioni della legenda dal tema; setLabelTextColor da solo non ridisegna le voci."""
        t = self.theme
        legend.setBrush(pg.mkBrush(t.qcolor("surface", 220)))
        legend.setPen(pg.mkPen(t.border))
        legend.setLabelTextColor(t.text)
        legend.setLabelTextSize(LEGEND_PT)
        for _sample, label in legend.items:
            label.setText(label.text, color=t.text, size=LEGEND_PT)

    # --- configurazione -----------------------------------------------------------
    def configure_plant(self, plant) -> None:
        t = self.theme
        self.p_y.setLabel("left", f"{plant.y_label} [{plant.y_unit}]", color=t.text,
                          **{"font-size": f"{AXIS_PT}pt"})
        self.p_u.setLabel("left", f"{plant.u_label} [{plant.u_unit}]", color=t.text,
                          **{"font-size": f"{AXIS_PT}pt"})
        self.l_min.setPos(plant.u_min)
        self.l_max.setPos(plant.u_max)
        self._u_span = abs(float(plant.u_max) - float(plant.u_min))

    def configure_controller(self, controller) -> None:
        for key, curve in self.sig_curves.items():
            self.p_s.removeItem(curve)
            try:
                self.p_s.legend.removeItem(curve.name())
            except Exception:
                pass
        self.sig_curves, self.sig_colors = {}, {}
        for i, s in enumerate(controller.signals()):
            color = self.theme.categorical[i % len(self.theme.categorical)]
            self.sig_curves[s.key] = self.p_s.plot(pen=pg.mkPen(color, width=LINE_W), name=s.label)
            self.sig_colors[s.key] = color
        self._restyle_legend(self.p_s.legend)

    # --- dati --------------------------------------------------------------------------
    def update_data(self, cols: dict, sigma: float, xrange) -> None:
        t = cols.get("t")
        if t is None or len(t) == 0:
            self.clear()
            return
        self.c_y.setData(t, cols["y"])
        self.c_r.setData(t, cols["r"])
        if sigma > 0:
            self.c_meas.setData(t, cols["y_meas"])
        else:
            self.c_meas.setData([], [])
        self.c_u.setData(t, cols["u"])
        self.c_un.setData(t, cols["u_nonsat"])
        sat = np.asarray(cols["sat"]) > 0.5
        self.c_sat.setData(t, np.where(sat, cols["u"], np.nan))
        for key, curve in self.sig_curves.items():
            if key in cols:
                curve.setData(t, cols[key])
        self._fit_contributions(cols)
        self.p_y.setXRange(xrange[0], xrange[1], padding=0.02)

    def _fit_contributions(self, cols: dict) -> None:
        """Asse dei contributi sui dati, ma senza superare CONTRIB_SPAN volte l'attuatore."""
        bounds = [self._ghost_contrib] if self._ghost_contrib else []
        bounds += [b for b in (_span(cols.get(k)) for k in self.sig_curves) if b]
        if not bounds:
            return
        lo = min(b[0] for b in bounds)
        hi = max(b[1] for b in bounds)
        lim = CONTRIB_SPAN * self._u_span
        lo, hi = max(lo, -lim), min(hi, lim)
        minimo = 0.1 * self._u_span if math.isfinite(self._u_span) else 1.0
        if hi - lo < minimo:
            mezzo = (hi + lo) / 2
            lo, hi = mezzo - minimo / 2, mezzo + minimo / 2
        self.p_s.setYRange(lo, hi, padding=0.05)

    def clear(self) -> None:
        for c in (self.c_y, self.c_r, self.c_meas, self.c_u, self.c_un, self.c_sat, *self.sig_curves.values()):
            c.setData([], [])

    def set_ghosts(self, ghosts) -> None:
        """``ghosts``: (etichetta, colonne, colore). Il colore identifica la run congelata.

        Uscita e comando prendono il colore del fantasma, così le run si distinguono
        fra loro; i contributi restano del colore del proprio segnale, perché lì
        conta riconoscere P da I da D.
        """
        for plot, item in self._ghost_items:
            plot.removeItem(item)
        self._ghost_items = []
        spans = []
        for _label, cols, color in ghosts:
            tt = cols["t"]
            spans += [b for b in (_span(cols.get(k)) for k in self.sig_colors) if b]
            self._ghost_items.append((self.p_y, self.p_y.plot(tt, cols["y"], pen=self._ghost_pen(color))))
            self._ghost_items.append((self.p_u, self.p_u.plot(tt, cols["u"], pen=self._ghost_pen(color))))
            for key, sig_color in self.sig_colors.items():
                if key in cols:
                    self._ghost_items.append((self.p_s, self.p_s.plot(tt, cols[key], pen=self._ghost_pen(sig_color))))
        self._ghost_contrib = (min(b[0] for b in spans), max(b[1] for b in spans)) if spans else None

    # --- sovrapposizioni didattiche ---------------------------------------------------
    def set_overlay(self, kind, analysis) -> None:
        """Disegna sul grafico dell'uscita la costruzione geometrica di una lezione:
        ``"tangente"`` (curva di reazione: tangente, livelli, L e T) oppure ``"periodo"``
        (picchi dell'oscillazione e periodo). ``None`` rimuove tutto."""
        for item in self._overlay_items:
            self.p_y.removeItem(item)
        self._overlay_items = []
        if self.overlay_text.scene() is not None:
            self.overlay_text.scene().removeItem(self.overlay_text)
        self.overlay_text.setParentItem(None)
        if kind is None or not analysis:
            return
        t = self.theme
        pen = pg.mkPen(t.reference, width=2)
        dotted = pg.mkPen(t.text_muted, width=1.5, style=Qt.DotLine)
        if kind == "tangente" and analysis.get("L") is not None:
            a = analysis
            t0, L, T = a["t_step"], a["L"], a["T"]
            ta, tb = t0 + L, t0 + L + T
            self._overlay_items.append(self.p_y.plot([ta, tb], [a["y0"], a["y_inf"]], pen=pen))
            for level in (a["y0"], a["y_inf"]):
                self._overlay_items.append(pg.InfiniteLine(level, angle=0, pen=dotted))
            for x in (ta, tb):
                self._overlay_items.append(pg.InfiniteLine(x, angle=90, pen=dotted))
            text = f"L ≈ {L:.1f} s    T ≈ {T:.1f} s    K ≈ {a['K']:.2f}"
        elif kind == "periodo" and analysis.get("peak_t"):
            a = analysis
            self._overlay_items.append(pg.ScatterPlotItem(a["peak_t"], a["peak_y"], size=14,
                                                          brush=pg.mkBrush(t.reference), pen=pg.mkPen(t.surface)))
            for x in a["peak_t"]:
                self._overlay_items.append(pg.InfiniteLine(x, angle=90, pen=dotted))
            if a.get("period") is not None:
                text = f"Pu ≈ {a['period']:.1f} s"
                if a.get("decay") is not None:
                    text += f"    decadimento ≈ {a['decay']:.2f}"
            else:
                text = "un solo picco: nessun periodo"
        else:
            return
        for item in self._overlay_items:
            if not isinstance(item, pg.PlotDataItem):
                self.p_y.addItem(item)
        # l'etichetta è figlia diretta della ViewBox: coordinate in pixel, fissa in alto a sinistra,
        # e soprattutto fuori dall'autorange (aggiunta con addItem finirebbe in coordinate dati)
        self.overlay_text.setText(text, color=t.text)
        self.overlay_text.setParentItem(self.p_y.getViewBox())
        self.overlay_text.setPos(70, 6)
        self.overlay_text.setZValue(20)

    def _ghost_pen(self, color: str):
        c = QColor(color)
        c.setAlpha(self.theme.ghost_alpha)
        return pg.mkPen(c, width=LINE_W - 1, style=Qt.DashLine)
