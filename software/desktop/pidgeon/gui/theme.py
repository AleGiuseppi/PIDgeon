"""Temi (chiaro / scuro) pensati per il proiettore: token di colore, palette Qt e stylesheet.

Tutti i colori dell'interfaccia, dei grafici e dell'animazione vengono da qui.
La palette delle serie è validata (contrasto, daltonismo) con la skill dataviz:
i contributi del controllore usano gli slot categoriali in ordine fisso.

``ghosts`` sono i colori delle run congelate. Sono due perché quello è il massimo
che supera i controlli su *tutte* le coppie insieme a uscita e riferimento nei due
temi: oliva e porpora danno ΔE CVD 8.8 / normale 19.6 nel chiaro e 8.9 / 15.9 nello
scuro. Una terza tinta cromatica non esiste che li superi entrambi.
"""
from __future__ import annotations

from dataclasses import dataclass, fields

from PySide6.QtGui import QColor, QPalette


@dataclass(frozen=True)
class Theme:
    key: str
    name: str
    # superfici e testo
    window: str          # sfondo finestra e pannelli
    surface: str         # sfondo grafici, tabella, campi
    surface_alt: str     # pulsanti neutri, intestazioni
    border: str
    text: str
    text_muted: str
    accent: str          # titoli pannelli, slider
    accent_text: str
    grid: str
    # serie dei grafici
    output: str
    reference: str
    measurement: str
    command: str
    command_unsat: str
    saturation: str
    categorical: tuple   # slot in ordine fisso per i segnali del controllore
    ghosts: tuple        # un colore per run congelata: grafici, tabella e sagoma nell'animazione
    ghost_alpha: int
    # animazione
    sky_top: str
    sky_bottom: str
    ground: str
    grass: str
    pad: str
    drone_body: str
    drone_arm: str
    propeller: str
    flame: str
    flame_core: str
    wind: str
    payload: str
    ref_line: str
    tick_text: str
    info_bg: str
    info_text: str
    # pulsanti semantici
    btn_play: str
    btn_pause: str
    btn_gust: str

    def qcolor(self, key: str, alpha: int | None = None) -> QColor:
        c = QColor(getattr(self, key))
        if alpha is not None:
            c.setAlpha(alpha)
        return c

    def palette(self) -> QPalette:
        p = QPalette()
        window, surface, text = QColor(self.window), QColor(self.surface), QColor(self.text)
        for group in (QPalette.Active, QPalette.Inactive, QPalette.Disabled):
            p.setColor(group, QPalette.Window, window)
            p.setColor(group, QPalette.Base, surface)
            p.setColor(group, QPalette.AlternateBase, QColor(self.surface_alt))
            p.setColor(group, QPalette.Button, QColor(self.surface_alt))
            p.setColor(group, QPalette.ToolTipBase, surface)
            p.setColor(group, QPalette.ToolTipText, text)
            p.setColor(group, QPalette.Highlight, QColor(self.accent))
            p.setColor(group, QPalette.HighlightedText, QColor(self.accent_text))
            p.setColor(group, QPalette.PlaceholderText, QColor(self.text_muted))
            ink = text if group != QPalette.Disabled else QColor(self.text_muted)
            for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
                p.setColor(group, role, ink)
        return p

    def stylesheet(self) -> str:
        t = self
        return f"""
        QToolButton {{
            background: {t.accent}; color: {t.accent_text}; border: none; border-radius: 6px;
            padding: 6px 10px; font-weight: bold;
        }}
        QToolButton:!checked {{ background: {t.surface_alt}; color: {t.text}; }}
        QSlider::groove:horizontal {{ height: 8px; background: {t.border}; border-radius: 4px; }}
        QSlider::sub-page:horizontal {{ background: {t.accent}; border-radius: 4px; }}
        QSlider::handle:horizontal {{
            width: 22px; height: 22px; margin: -8px 0; border-radius: 11px;
            background: {t.accent}; border: 2px solid {t.surface};
        }}
        QDoubleSpinBox, QComboBox {{
            background: {t.surface}; color: {t.text}; border: 1px solid {t.border};
            border-radius: 4px; padding: 3px 6px; min-height: 26px;
        }}
        QComboBox QAbstractItemView {{
            background: {t.surface}; color: {t.text};
            selection-background-color: {t.accent}; selection-color: {t.accent_text};
        }}
        QPushButton {{
            background: {t.surface_alt}; color: {t.text}; border: 1px solid {t.border};
            border-radius: 6px; padding: 8px 10px; font-weight: bold; min-height: 30px;
        }}
        QPushButton[role="play"] {{ background: {t.btn_play}; color: #ffffff; border: none; }}
        QPushButton[role="pause"] {{ background: {t.btn_pause}; color: #1a1a19; border: none; }}
        QPushButton[role="gust"] {{ background: {t.btn_gust}; color: #ffffff; border: none; }}
        QPushButton:disabled {{
            background: {t.window}; color: {t.text_muted}; border: 1px dashed {t.border};
        }}
        QGroupBox {{ border: 1px solid {t.border}; border-radius: 6px; margin-top: 12px; padding: 6px; }}
        QGroupBox::title {{ subcontrol-origin: margin; left: 8px; padding: 0 4px; color: {t.text_muted}; }}
        QCheckBox::indicator, QRadioButton::indicator {{ width: 18px; height: 18px; }}
        QTableWidget {{ background: {t.surface}; gridline-color: {t.border}; border: 1px solid {t.border}; }}
        QHeaderView::section {{
            background: {t.surface_alt}; color: {t.text}; padding: 4px; border: none; font-weight: bold;
        }}
        QMenuBar {{ background: {t.window}; color: {t.text}; }}
        QMenuBar::item {{ background: transparent; color: {t.text}; padding: 4px 10px; }}
        QMenuBar::item:selected {{ background: {t.surface_alt}; }}
        QStatusBar {{ background: {t.window}; color: {t.text_muted}; }}
        QMenu {{ background: {t.surface}; color: {t.text}; border: 1px solid {t.border}; }}
        QMenu::item:selected {{ background: {t.accent}; color: {t.accent_text}; }}
        QSplitter::handle {{ background: {t.border}; }}
        QLabel#lessonCaption {{
            background: {t.surface}; color: {t.text}; border: 1px solid {t.border};
            border-left: 8px solid {t.accent}; border-radius: 6px; padding: 10px 14px; font-size: 14pt;
        }}
        QLabel#lessonProgress {{ color: {t.text_muted}; font-weight: bold; }}
        QScrollBar:vertical {{ background: {t.window}; width: 12px; }}
        QScrollBar::handle:vertical {{ background: {t.border}; border-radius: 6px; min-height: 30px; }}
        """


LIGHT = Theme(
    key="light", name="Tema chiaro",
    window="#f4f4f2", surface="#fcfcfb", surface_alt="#e6e6e2", border="#c9c9c3",
    text="#0b0b0b", text_muted="#52514e", accent="#1f5fb0", accent_text="#ffffff", grid="#d9d9d4",
    output="#2a78d6", reference="#e34948", measurement="#8a8a85", command="#1a1a19",
    command_unsat="#8a8a85", saturation="#e34948",
    categorical=("#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#4a3aa7", "#e34948"),
    ghosts=("#415c0a", "#8f3d81"),
    ghost_alpha=120,
    sky_top="#cfe6ff", sky_bottom="#f3f9ff", ground="#8d6e63", grass="#5aa85a", pad="#b9bcc2",
    drone_body="#263238", drone_arm="#37474f", propeller="#607d8b", flame="#eb6834", flame_core="#ffd54f",
    wind="#2a78d6", payload="#795548", ref_line="#e34948", tick_text="#52514e",
    info_bg="#ffffff", info_text="#0b0b0b",
    btn_play="#008300", btn_pause="#eda100", btn_gust="#2a78d6",
)

DARK = Theme(
    key="dark", name="Tema scuro",
    window="#121212", surface="#1a1a19", surface_alt="#2a2a28", border="#3d3d3a",
    text="#f2f2ef", text_muted="#b5b5ad", accent="#3987e5", accent_text="#0b0b0b", grid="#33333a",
    output="#3987e5", reference="#e66767", measurement="#9a9a94", command="#f2f2ef",
    command_unsat="#9a9a94", saturation="#e66767",
    categorical=("#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#008300", "#9085e9", "#e66767"),
    ghosts=("#658b18", "#d24bbc"),
    ghost_alpha=130,
    sky_top="#0f1b2d", sky_bottom="#1e2f4a", ground="#4e342e", grass="#3f7d3f", pad="#55595f",
    drone_body="#cfd8dc", drone_arm="#90a4ae", propeller="#b0bec5", flame="#ff8a50", flame_core="#ffe082",
    wind="#5aa2f0", payload="#a1887f", ref_line="#e66767", tick_text="#b5b5ad",
    info_bg="#2a2a28", info_text="#f2f2ef",
    btn_play="#1f8f1f", btn_pause="#c98500", btn_gust="#3987e5",
)

THEMES = {LIGHT.key: LIGHT, DARK.key: DARK}
DEFAULT_THEME = LIGHT


def theme_keys() -> list[str]:
    return [f.name for f in fields(Theme)]
