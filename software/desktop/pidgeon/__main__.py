"""Avvio: python -m pidgeon"""
import sys


def main() -> None:
    try:
        from PySide6.QtWidgets import QApplication
        import pyqtgraph  # noqa: F401
    except ImportError as err:
        print(f"Dipendenze mancanti ({err}). Esegui:")
        print(f"    {sys.executable} -m pip install -r requirements.txt")
        sys.exit(1)
    from pidgeon.gui.icon import register_windows_app_id
    from pidgeon.gui.main_window import MainWindow

    register_windows_app_id()  # prima di creare la finestra: la barra applicazioni mostra il piccione
    app = QApplication(sys.argv)
    app.setApplicationName("PIDgeon")
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
