import os
import sys
from pathlib import Path


def resource_path(relative_path):
    """Obtiene la ruta real de recursos empaquetados (ej. logo.png)."""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(Path(__file__).resolve().parents[2], relative_path)


def app_data_path(filename):
    """Guarda la base de datos junto al ejecutable (no en la carpeta temporal de PyInstaller)."""
    if getattr(sys, 'frozen', False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = str(Path(__file__).resolve().parents[2])
    return os.path.join(base_dir, filename)
