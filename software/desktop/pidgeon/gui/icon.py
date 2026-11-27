"""Icona dell'applicazione: il piccione in volo lungo la rampa (``assets/pidgeon.svg``).

I PNG a più dimensioni evitano di dipendere dal plugin SVG di Qt a runtime; il file .ico
serve al collegamento su Windows e alla barra delle applicazioni.
"""
from __future__ import annotations

import pathlib
import sys

from PySide6.QtGui import QIcon

ASSETS = pathlib.Path(__file__).resolve().parent / "assets"
SIZES = (16, 32, 64, 128, 256)
APP_ID = "DIAG.PIDgeon"


def app_icon() -> QIcon:
    icon = QIcon()
    for size in SIZES:
        icon.addFile(str(ASSETS / f"pidgeon_{size}.png"))
    return icon


def register_windows_app_id() -> None:
    """Senza un AppUserModelID Windows raggruppa la finestra sotto l'icona di python.exe."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except (AttributeError, OSError):  # pragma: no cover - dipende dalla piattaforma
        pass
