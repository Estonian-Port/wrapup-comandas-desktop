from pathlib import Path

from wrapup.core.paths import resource_path


PLATAFORMAS = ["WhatsApp", "PedidosYa", "Rappi", "Uber Eats", "Mercado Libre"]

ESTILO_GLOBAL = """
QWidget {
    background-color: #F5F6F8;
    color: #212121;
    font-family: "DejaVu Sans", "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}
QFrame#Card {
    background-color: #FFFFFF;
    border: 1px solid #E0E3E8;
    border-radius: 14px;
}
QFrame#StatCard {
    background-color: #FFFFFF;
    border: 1px solid #E0E3E8;
    border-radius: 12px;
}
QLabel#Title {
    font-size: 18px;
    font-weight: bold;
    color: #1A1A1A;
    background: transparent;
}
QLabel#SectionTitle {
    font-size: 14px;
    font-weight: bold;
    color: #1A1A1A;
    background: transparent;
}
QLabel#Subtitle {
    font-size: 12px;
    color: #666666;
    background: transparent;
}
QLabel#FieldLabel {
    font-size: 12px;
    font-weight: bold;
    color: #555555;
    background: transparent;
}
QLabel#StatValue {
    font-size: 20px;
    font-weight: bold;
    color: #1A1A1A;
    background: transparent;
}
QLabel#StatLabel {
    font-size: 11px;
    color: #777777;
    background: transparent;
}
QLineEdit, QTextEdit {
    background-color: #FAFAFB;
    border: 1px solid #D5D9E0;
    border-radius: 8px;
    padding: 7px 10px;
    color: #212121;
}
QLineEdit:focus, QTextEdit:focus {
    border: 1.5px solid #2E7D32;
    background-color: #FFFFFF;
}
QComboBox {
    background-color: #FAFAFB;
    border: 1px solid #D5D9E0;
    border-radius: 8px;
    padding: 7px 12px;
    padding-right: 32px;
    color: #212121;
    min-height: 20px;
}
QComboBox:hover {
    border: 1px solid #AEB6C2;
    background-color: #FFFFFF;
}
QComboBox:focus {
    border: 1.5px solid #2E7D32;
    background-color: #FFFFFF;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: center right;
    width: 28px;
    border: none;
    background: transparent;
}
QComboBox::down-arrow {
    image: url("__ARROW_DOWN_PATH__");
    width: 14px;
    height: 14px;
}
QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    border: 1px solid #D5D9E0;
    border-radius: 8px;
    selection-background-color: #E8F5E9;
    selection-color: #1A1A1A;
    padding: 4px;
    outline: 0;
}
QPushButton {
    background-color: #FFFFFF;
    border: 1px solid #D5D9E0;
    border-radius: 8px;
    padding: 8px 14px;
    font-weight: bold;
    color: #333333;
}
QPushButton:hover {
    background-color: #EEF0F3;
}
QPushButton#PrimaryBtn {
    background-color: #2E7D32;
    border: none;
    border-radius: 10px;
    color: #FFFFFF;
    font-size: 15px;
    font-weight: bold;
    padding: 14px;
}
QPushButton#PrimaryBtn:hover {
    background-color: #256628;
}
QPushButton#DangerBtn {
    background-color: #FFFFFF;
    border: 1px solid #E57373;
    border-radius: 8px;
    color: #C62828;
    font-weight: bold;
    padding: 8px 14px;
}
QPushButton#DangerBtn:hover {
    background-color: #FFEBEE;
}
QPushButton#FilterBtn {
    background-color: #FFFFFF;
    border: 1px solid #D5D9E0;
    border-radius: 16px;
    padding: 6px 16px;
    color: #444444;
    font-weight: bold;
}
QPushButton#FilterBtn[active="true"] {
    background-color: #2E7D32;
    border: 1px solid #2E7D32;
    color: #FFFFFF;
}
QTableWidget {
    background-color: #FFFFFF;
    border: 1px solid #E0E3E8;
    border-radius: 10px;
    gridline-color: #F0F2F5;
    selection-background-color: #E8F5E9;
    selection-color: #1A1A1A;
}
QHeaderView::section {
    background-color: #F5F6F8;
    color: #555555;
    font-weight: bold;
    padding: 8px;
    border: none;
    border-bottom: 1px solid #E0E3E8;
}
""".replace(
    "__ARROW_DOWN_PATH__",
    Path(resource_path("arrow_down.svg")).as_posix(),
)

ESTILO_SCROLLBAR_MODERNA = """
QScrollBar:vertical {
    background: transparent;
    border: none;
    margin: 4px 1px;
    width: 8px;
}
QScrollBar::handle:vertical {
    background: #C7D2CE;
    border-radius: 4px;
    min-height: 28px;
}
QScrollBar::handle:vertical:hover {
    background: #2E7D32;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    background: transparent;
    border: none;
    height: 0;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}
QScrollBar:horizontal {
    background: transparent;
    border: none;
    margin: 1px 4px;
    height: 8px;
}
QScrollBar::handle:horizontal {
    background: #C7D2CE;
    border-radius: 4px;
    min-width: 28px;
}
QScrollBar::handle:horizontal:hover {
    background: #2E7D32;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    background: transparent;
    border: none;
    width: 0;
}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: transparent;
}
"""
