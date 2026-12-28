from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QComboBox,
    QPushButton, QLineEdit, QInputDialog, QMessageBox, QColorDialog,
    QGridLayout, QScrollArea, QWidget, QMenu, QSizePolicy
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor

from .styles import ESTILO_GLOBAL, ESTILO_SCROLLBAR_MODERNA

class ConfiguracionDialog(QDialog):
    """Modal de configuración: Encargado (con baja lógica), IP persistente y toggle de impresora."""

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("Configuración")
        self.resize(520, 720)
        self.setStyleSheet(ESTILO_GLOBAL)
        self.initUI()

    def initUI(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        lbl_title = QLabel("Configuración")
        lbl_title.setObjectName("Title")
        layout.addWidget(lbl_title)

        # --- SECCIÓN 1: MODIFICAR ENCARGADO ---
        enc_card = QFrame()
        enc_card.setObjectName("Card")
        e_layout = QVBoxLayout(enc_card)
        e_layout.setContentsMargins(16, 14, 16, 14)
        e_layout.setSpacing(10)

        lbl_enc_t = QLabel("Modificar encargado")
        lbl_enc_t.setObjectName("SectionTitle")
        e_layout.addWidget(lbl_enc_t)

        self.cmb_encargado = QComboBox()
        self.cmb_encargado.setMaxVisibleItems(8)
        self.cargar_encargados_ui()
        e_layout.addWidget(self.cmb_encargado)

        btns_enc = QHBoxLayout()
        btns_enc.setSpacing(10)

        btn_agregar = QPushButton("Agregar encargado")
        btn_agregar.clicked.connect(self.agregar_encargado_modal)
        btns_enc.addWidget(btn_agregar)

        btn_eliminar = QPushButton("Eliminar encargado")
        btn_eliminar.setObjectName("DangerBtn")
        btn_eliminar.clicked.connect(self.eliminar_encargado_modal)
        btns_enc.addWidget(btn_eliminar)

        e_layout.addLayout(btns_enc)
        layout.addWidget(enc_card)

        # --- SECCIÓN 2: CONFIGURACIÓN DE RED ---
        red_card = QFrame()
        red_card.setObjectName("Card")
        r_layout = QVBoxLayout(red_card)
        r_layout.setContentsMargins(16, 14, 16, 14)
        r_layout.setSpacing(8)

        lbl_red_t = QLabel("Configuración de red")
        lbl_red_t.setObjectName("SectionTitle")
        r_layout.addWidget(lbl_red_t)

        lbl_red_sub = QLabel("Servidor TCP 9100 • Impresión térmica Sunmi V2 Pro")
        lbl_red_sub.setObjectName("Subtitle")
        r_layout.addWidget(lbl_red_sub)

        lbl_ip = QLabel("IP de la impresora")
        lbl_ip.setObjectName("FieldLabel")
        r_layout.addWidget(lbl_ip)

        self.txt_ip = QLineEdit(self.db.get_config("ip_impresora", "192.168.100.126"))
        self.txt_ip.setPlaceholderText("Ej: 192.168.100.126")
        r_layout.addWidget(self.txt_ip)

        # Toggle Switch "Conectar con impresora"
        toggle_row = QHBoxLayout()
        toggle_row.setContentsMargins(0, 6, 0, 0)
        lbl_toggle = QLabel("Conectar con impresora")
        lbl_toggle.setObjectName("FieldLabel")
        toggle_row.addWidget(lbl_toggle)
        toggle_row.addStretch()

        self.btn_toggle_impresora = QPushButton()
        self.btn_toggle_impresora.setCheckable(True)
        self.btn_toggle_impresora.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_impresora.setFixedSize(64, 30)
        activo = self.db.get_config("conectar_impresora", "1") == "1"
        self.btn_toggle_impresora.setChecked(activo)
        self.btn_toggle_impresora.toggled.connect(self._actualizar_estilo_toggle)
        self._actualizar_estilo_toggle(activo)
        toggle_row.addWidget(self.btn_toggle_impresora)

        r_layout.addLayout(toggle_row)
        layout.addWidget(red_card)

        producto_card = QFrame()
        producto_card.setObjectName("Card")
        p_layout = QVBoxLayout(producto_card)
        p_layout.setContentsMargins(16, 14, 16, 14)
        p_layout.setSpacing(8)

        lbl_producto_t = QLabel("Catálogo de productos")
        lbl_producto_t.setObjectName("SectionTitle")
        p_layout.addWidget(lbl_producto_t)

        self.catalogo_widget = QWidget()
        self.catalogo_layout = QGridLayout(self.catalogo_widget)
        self.catalogo_layout.setContentsMargins(0, 0, 0, 0)
        self.catalogo_layout.setHorizontalSpacing(8)
        self.catalogo_layout.setVerticalSpacing(8)
        for column in range(3):
            self.catalogo_layout.setColumnStretch(column, 1)

        catalogo_scroll = QScrollArea()
        catalogo_scroll.setWidgetResizable(True)
        catalogo_scroll.setFrameShape(QFrame.Shape.NoFrame)
        catalogo_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        catalogo_scroll.setMinimumHeight(140)
        catalogo_scroll.setMaximumHeight(190)
        catalogo_scroll.setStyleSheet("""
            QScrollArea {
                background: transparent;
                border: none;
            }
        """ + ESTILO_SCROLLBAR_MODERNA)
        catalogo_scroll.setWidget(self.catalogo_widget)
        p_layout.addWidget(catalogo_scroll)

        btn_agregar_producto = QPushButton("Agregar producto")
        btn_agregar_producto.clicked.connect(self.agregar_producto_modal)
        p_layout.addWidget(btn_agregar_producto)
        layout.addWidget(producto_card)
        self.actualizar_catalogo_ui()

        layout.addStretch()

        # Botones Guardar / Cancelar
        footer = QHBoxLayout()
        footer.addStretch()
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.clicked.connect(self.reject)
        footer.addWidget(btn_cancelar)

        btn_guardar = QPushButton("Guardar cambios")
        btn_guardar.setObjectName("PrimaryBtn")
        btn_guardar.setStyleSheet("padding: 10px 20px; font-size: 13px;")
        btn_guardar.clicked.connect(self.guardar_cambios)
        footer.addWidget(btn_guardar)

        layout.addLayout(footer)

    def _actualizar_estilo_toggle(self, checked):
        if checked:
            self.btn_toggle_impresora.setText("ON")
            self.btn_toggle_impresora.setStyleSheet("""
                QPushButton {
                    background-color: #2E7D32;
                    color: #FFFFFF;
                    border: none;
                    border-radius: 15px;
                    font-size: 11px;
                    font-weight: bold;
                }
            """)
        else:
            self.btn_toggle_impresora.setText("OFF")
            self.btn_toggle_impresora.setStyleSheet("""
                QPushButton {
                    background-color: #9E9E9E;
                    color: #FFFFFF;
                    border: none;
                    border-radius: 15px;
                    font-size: 11px;
                    font-weight: bold;
                }
            """)

    def cargar_encargados_ui(self, seleccionar=None):
        actual = seleccionar or self.db.get_config("encargado_actual", "")
        self.cmb_encargado.clear()
        lista = self.db.listar_encargados()
        self.cmb_encargado.addItems(lista)
        if actual in lista:
            self.cmb_encargado.setCurrentText(actual)

    def agregar_encargado_modal(self):
        nombre, ok = QInputDialog.getText(self, "Agregar encargado", "Nombre del nuevo encargado:")
        if ok and nombre.strip():
            exito, msg = self.db.agregar_encargado(nombre.strip())
            if exito:
                self.cargar_encargados_ui(seleccionar=nombre.strip())
                QMessageBox.information(self, "Listo", msg)
            else:
                QMessageBox.information(self, "Aviso", msg)

    def eliminar_encargado_modal(self):
        nombre = self.cmb_encargado.currentText()
        if not nombre:
            QMessageBox.information(self, "Aviso", "No hay ningún encargado seleccionado.")
            return

        resp = QMessageBox.question(
            self,
            "Eliminar encargado",
            f"¿Seguro que querés dar de baja a '{nombre}'?\n\n"
            "No aparecerá más en la lista, pero sus comandas históricas se conservarán.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if resp == QMessageBox.StandardButton.Yes:
            self.db.dar_de_baja_encargado(nombre)
            self.cargar_encargados_ui()
            QMessageBox.information(self, "Listo", f"'{nombre}' fue dado de baja correctamente.")

    def actualizar_catalogo_ui(self):
        productos = self.db.listar_productos()
        while self.catalogo_layout.count():
            item = self.catalogo_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        for index, (producto_id, nombre, abreviatura, color) in enumerate(productos):
            fondo = QColor(color)
            color_texto = "#212121" if fondo.lightness() > 155 else "#FFFFFF"
            badge = QPushButton()
            badge.setObjectName("ProductBadge")
            badge.setCursor(Qt.CursorShape.PointingHandCursor)
            badge.setToolTip("Clic para editar o eliminar")
            badge.setMinimumHeight(42)
            badge.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Fixed
            )
            badge_layout = QVBoxLayout(badge)
            badge_layout.setContentsMargins(4, 3, 4, 3)
            badge_layout.setSpacing(0)
            label_abreviatura = QLabel(abreviatura)
            label_abreviatura.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label_abreviatura.setStyleSheet(
                f"background: transparent; color: {color_texto}; font-weight: bold;"
            )
            label_nombre = QLabel(nombre)
            label_nombre.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label_nombre.setWordWrap(True)
            label_nombre.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Preferred
            )
            label_nombre.setStyleSheet(
                f"background: transparent; color: {color_texto}; font-size: 10px;"
            )
            for label in (label_abreviatura, label_nombre):
                label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
                badge_layout.addWidget(label)
            badge.setStyleSheet(
                "QPushButton#ProductBadge {"
                f"background-color: {color}; color: {color_texto};"
                " border: 1px solid transparent; border-radius: 9px;"
                " padding: 2px;"
                "}"
                "QPushButton#ProductBadge:hover {"
                " border: 1px solid #263238;"
                "}"
            )
            badge.clicked.connect(
                lambda checked=False, pid=producto_id, n=nombre, a=abreviatura, c=color, b=badge:
                    self.mostrar_acciones_producto(pid, n, a, c, b)
            )
            self.catalogo_layout.addWidget(badge, index // 3, index % 3)

    def mostrar_acciones_producto(self, producto_id, nombre, abreviatura, color, badge):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #FFFFFF;
                border: 1px solid #D5D9E0;
                border-radius: 8px;
                padding: 4px;
            }
            QMenu::item {
                border-radius: 5px;
                padding: 7px 22px;
            }
            QMenu::item:selected {
                background-color: #E8F5E9;
                color: #212121;
            }
        """)
        editar = menu.addAction("Editar producto")
        eliminar = menu.addAction("Eliminar del catálogo")
        accion = menu.exec(badge.mapToGlobal(badge.rect().bottomLeft()))

        if accion == editar:
            self.editar_producto_modal(producto_id, nombre, abreviatura, color)
        elif accion == eliminar:
            self.eliminar_producto_modal(producto_id, nombre)

    def editar_producto_modal(self, producto_id, nombre, abreviatura, color):
        nuevo_nombre, ok = QInputDialog.getText(
            self, "Editar producto", "Nombre completo:", text=nombre
        )
        if not ok or not nuevo_nombre.strip():
            return

        nueva_abreviatura, ok = QInputDialog.getText(
            self, "Editar producto", "Abreviatura:", text=abreviatura
        )
        if not ok or not nueva_abreviatura.strip():
            return

        nuevo_color = QColorDialog.getColor(QColor(color), self, "Color del producto")
        if not nuevo_color.isValid():
            return

        try:
            exito, mensaje = self.db.editar_producto(
                producto_id, nuevo_nombre, nueva_abreviatura, nuevo_color.name()
            )
            QMessageBox.information(self, "Producto", mensaje)
            if exito:
                self.actualizar_catalogo_ui()
        except Exception as error:
            QMessageBox.critical(self, "Error", f"No se pudo editar el producto:\n{error}")

    def eliminar_producto_modal(self, producto_id, nombre):
        respuesta = QMessageBox.question(
            self,
            "Eliminar producto",
            f"¿Querés quitar '{nombre}' del catálogo?\n\n"
            "Las comandas históricas y sus estadísticas se conservarán.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if respuesta != QMessageBox.StandardButton.Yes:
            return

        try:
            eliminado = self.db.eliminar_producto(producto_id)
            if eliminado:
                self.actualizar_catalogo_ui()
                QMessageBox.information(self, "Producto", f"'{nombre}' se quitó del catálogo.")
            else:
                QMessageBox.warning(self, "Aviso", "El producto ya no está en el catálogo.")
        except Exception as error:
            QMessageBox.critical(self, "Error", f"No se pudo quitar el producto:\n{error}")

    def agregar_producto_modal(self):
        nombre, ok = QInputDialog.getText(self, "Agregar producto", "Nombre completo:")
        if not ok or not nombre.strip():
            return
        abreviatura, ok = QInputDialog.getText(self, "Agregar producto", "Abreviatura:")
        if not ok or not abreviatura.strip():
            return

        color = QColorDialog.getColor(parent=self)
        if not color.isValid():
            color_hex = "#607D8B"
        else:
            color_hex = color.name()

        try:
            exito, mensaje = self.db.agregar_producto(nombre, abreviatura, color_hex)
            QMessageBox.information(self, "Producto", mensaje)
            if exito:
                self.actualizar_catalogo_ui()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo registrar el producto:\n{e}")

    def guardar_cambios(self):
        ip = self.txt_ip.text().strip()
        if self.btn_toggle_impresora.isChecked() and not ip:
            QMessageBox.warning(self, "Atención", "La IP de la impresora no puede estar vacía.")
            return

        encargado = self.cmb_encargado.currentText().strip()
        if ip:
            self.db.set_config("ip_impresora", ip)
        if encargado:
            self.db.set_config("encargado_actual", encargado)
        self.db.set_config("conectar_impresora", "1" if self.btn_toggle_impresora.isChecked() else "0")
        self.accept()
