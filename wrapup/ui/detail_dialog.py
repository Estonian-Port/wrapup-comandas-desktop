from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QTextEdit, QPushButton,
    QWidget, QGridLayout, QMessageBox
)
from PyQt6.QtCore import Qt
import re

from .styles import ESTILO_GLOBAL, ESTILO_SCROLLBAR_MODERNA
from wrapup.core.catalog import PRODUCTOS

class DetalleComandaDialog(QDialog):
    """Muestra en grande toda la información de una comanda al hacer clic en una fila."""

    def __init__(self, fila, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.comanda_id = fila[0]
        self.setWindowTitle(f"Detalle de Comanda #{fila[0]}")
        self.resize(520, 500)
        self.setStyleSheet(ESTILO_GLOBAL)

        _, fecha_hora, encargado, cliente, plataforma, nro_pedido, total_items, detalle, total_monto, texto_original = fila

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        card = QFrame()
        card.setObjectName("Card")
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(16, 14, 16, 14)
        c_layout.setSpacing(6)

        lbl_title = QLabel(f"Comanda #{fila[0]}")
        lbl_title.setObjectName("Title")
        c_layout.addWidget(lbl_title)

        lbl_info = QLabel(
            f"<b>Fecha:</b> {fecha_hora}<br>"
            f"<b>Encargado:</b> {encargado or '-'}<br>"
            f"<b>Cliente:</b> {cliente or '-'}<br>"
            f"<b>Plataforma:</b> {plataforma or '-'}<br>"
            f"<b>Nro. de pedido:</b> {nro_pedido or '-'}<br>"
            f"<b>Cantidad de ítems:</b> {total_items or '-'}<br>"
            f"<b>Total:</b> {total_monto or '-'}"
        )
        lbl_info.setStyleSheet("font-size: 13px; color: #333333; background: transparent;")
        lbl_info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        c_layout.addWidget(lbl_info)
        layout.addWidget(card)

        lbl_det = QLabel("Detalle formateado")
        lbl_det.setObjectName("FieldLabel")
        layout.addWidget(lbl_det)

        badges = QWidget()
        badges_layout = QGridLayout(badges)
        badges_layout.setContentsMargins(0, 0, 0, 0)
        badges_layout.setSpacing(8)

        partes = [parte.strip() for parte in (detalle or "").split(" | ") if parte.strip()]
        agrupados = {}
        for parte in partes:
            m = re.match(r'^(\d+)x\s+(.+)$', parte)
            cantidad = m.group(1) if m else "1"
            nombre = m.group(2).strip() if m else parte
            nombre = re.sub(r'\s*\([^)]*\)\s*$', '', nombre).strip()
            agrupados[nombre] = agrupados.get(nombre, 0) + int(cantidad)

        if agrupados:
            for index, (nombre, cantidad) in enumerate(agrupados.items()):
                color = "#607D8B"
                for nombre_catalogo, abreviatura, color_catalogo in PRODUCTOS:
                    if nombre.startswith(nombre_catalogo) or nombre.upper().startswith(abreviatura):
                        color = color_catalogo
                        break

                badge = QLabel(f"{cantidad} × {nombre}")
                badge.setStyleSheet(
                    f"background-color: {color}; color: {'#FFFFFF' if color != '#FBC02D' and color != '#F9A825' else '#212121'};"
                    " border-radius: 10px; padding: 7px 10px; font-weight: bold;"
                )
                badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
                badges_layout.addWidget(badge, index // 3, index % 3)
        else:
            badges_layout.addWidget(QLabel("-"), 0, 0)
        layout.addWidget(badges)

        lbl_orig = QLabel("Texto original del pedido")
        lbl_orig.setObjectName("FieldLabel")
        layout.addWidget(lbl_orig)

        txt_orig = QTextEdit()
        txt_orig.setReadOnly(True)
        txt_orig.setStyleSheet(ESTILO_SCROLLBAR_MODERNA)
        txt_orig.setPlainText(texto_original or "-")
        layout.addWidget(txt_orig)

        btn_row = QHBoxLayout()
        btn_eliminar = QPushButton("Eliminar")
        btn_eliminar.setObjectName("DangerBtn")
        btn_eliminar.clicked.connect(self.eliminar_comanda)
        btn_row.addWidget(btn_eliminar)
        btn_row.addStretch()
        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.clicked.connect(self.close)
        btn_row.addWidget(btn_cerrar)
        layout.addLayout(btn_row)

    def eliminar_comanda(self):
        respuesta = QMessageBox.question(
            self,
            "Confirmar eliminación",
            f"¿Querés eliminar la comanda #{self.comanda_id}?\n\n"
            "Esta acción no se puede deshacer. También se eliminarán sus productos "
            "registrados y dejará de contar en las estadísticas.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if respuesta != QMessageBox.StandardButton.Yes:
            return

        try:
            eliminada = self.db.eliminar_comanda(self.comanda_id)
        except Exception as error:
            QMessageBox.critical(self, "Error", f"No se pudo eliminar la comanda:\n{error}")
            return

        if not eliminada:
            QMessageBox.warning(self, "Aviso", "La comanda ya no existe en el historial.")
            return

        self.accept()
