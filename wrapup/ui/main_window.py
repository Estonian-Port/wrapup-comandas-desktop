import socket

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QLineEdit,
    QTextEdit, QPushButton, QComboBox, QApplication, QMessageBox
)
from PyQt6.QtGui import QIcon
from PyQt6.QtCore import Qt

from wrapup.core.parser import parsear_pedido_wpp
from wrapup.core.paths import resource_path
from wrapup.database.repository import WrapUpDB
from wrapup.printer.ticket import generar_bytes_escpos
from .config_dialog import ConfiguracionDialog
from .history_dialog import HistorialDialog
from .styles import ESTILO_GLOBAL, PLATAFORMAS

class WrapUpComandasApp(QWidget):
    def __init__(self):
        super().__init__()
        self.db = WrapUpDB()
        self.setStyleSheet(ESTILO_GLOBAL)
        self.initUI()

    def initUI(self):
        self.setWindowTitle('Wrap Up - Gestor de Comandas')
        self.setWindowIcon(QIcon(resource_path("logo.png")))
        self.resize(560, 720)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(14)

        # --- HEADER CARD ---
        header_card = QFrame()
        header_card.setObjectName("Card")
        h_layout = QHBoxLayout(header_card)
        h_layout.setContentsMargins(18, 14, 18, 14)

        title_col = QVBoxLayout()
        lbl_title = QLabel("Wrap Up Comandas")
        lbl_title.setObjectName("Title")
        self.lbl_encargado_actual = QLabel("")
        self.lbl_encargado_actual.setObjectName("Subtitle")
        title_col.addWidget(lbl_title)
        title_col.addWidget(self.lbl_encargado_actual)
        h_layout.addLayout(title_col)
        h_layout.addStretch()

        btn_config = QPushButton("⚙️ Configuración")
        btn_config.clicked.connect(self.abrir_configuracion)
        h_layout.addWidget(btn_config)

        btn_historial = QPushButton("📊 Historial")
        btn_historial.clicked.connect(self.abrir_historial)
        h_layout.addWidget(btn_historial)
        root.addWidget(header_card)

        self.actualizar_label_encargado()

        # --- CARD DE DATOS DEL PEDIDO (Cliente y Plataforma) ---
        datos_card = QFrame()
        datos_card.setObjectName("Card")
        d_layout = QVBoxLayout(datos_card)
        d_layout.setContentsMargins(18, 16, 18, 16)
        d_layout.setSpacing(10)

        row_cli = QHBoxLayout()
        lbl_cli = QLabel("Cliente")
        lbl_cli.setObjectName("FieldLabel")
        lbl_cli.setFixedWidth(100)
        self.txt_cliente = QLineEdit()
        self.txt_cliente.setPlaceholderText("Opcional: Nombre y/o apellido")
        row_cli.addWidget(lbl_cli)
        row_cli.addWidget(self.txt_cliente)
        d_layout.addLayout(row_cli)

        row_plat = QHBoxLayout()
        lbl_plat = QLabel("Plataforma")
        lbl_plat.setObjectName("FieldLabel")
        lbl_plat.setFixedWidth(100)
        self.cmb_plataforma = QComboBox()
        self.cmb_plataforma.setMaxVisibleItems(8)
        self.cmb_plataforma.addItems(PLATAFORMAS)
        self.cmb_plataforma.setCurrentText("WhatsApp")
        row_plat.addWidget(lbl_plat)
        row_plat.addWidget(self.cmb_plataforma)
        d_layout.addLayout(row_plat)
        self.cmb_plataforma.currentTextChanged.connect(self.actualizar_campo_nro_pedido)

        self.row_nro_pedido = QHBoxLayout()
        self.lbl_nro_pedido = QLabel("Nro. de pedido")
        self.lbl_nro_pedido.setObjectName("FieldLabel")
        self.lbl_nro_pedido.setFixedWidth(100)
        self.txt_nro_pedido = QLineEdit()
        self.txt_nro_pedido.setPlaceholderText("Ej: 14399")
        self.row_nro_pedido.addWidget(self.lbl_nro_pedido)
        self.row_nro_pedido.addWidget(self.txt_nro_pedido)
        d_layout.addLayout(self.row_nro_pedido)
        self.actualizar_campo_nro_pedido(self.cmb_plataforma.currentText())

        root.addWidget(datos_card)

        # --- CARD DEL PEDIDO ---
        pedido_card = QFrame()
        pedido_card.setObjectName("Card")
        p_layout = QVBoxLayout(pedido_card)
        p_layout.setContentsMargins(18, 16, 18, 16)
        p_layout.setSpacing(10)

        p_header = QHBoxLayout()
        lbl_ped = QLabel("Detalle del Pedido")
        lbl_ped.setObjectName("FieldLabel")
        p_header.addWidget(lbl_ped)
        p_header.addStretch()

        btn_pegar = QPushButton("📋 Pegar")
        btn_pegar.clicked.connect(self.pegar_portapapeles)
        p_header.addWidget(btn_pegar)

        btn_limpiar = QPushButton("🗑️ Limpiar")
        btn_limpiar.clicked.connect(self.limpiar_campos)
        p_header.addWidget(btn_limpiar)
        p_layout.addLayout(p_header)

        self.txt_pedido = QTextEdit()
        self.txt_pedido.setPlaceholderText("Pegá acá el texto del pedido o escribí los ítems...")
        p_layout.addWidget(self.txt_pedido)

        root.addWidget(pedido_card, stretch=1)

        # --- BOTÓN PRINCIPAL ---
        self.btn_imprimir = QPushButton("🖨️  IMPRIMIR COMANDA")
        self.btn_imprimir.setObjectName("PrimaryBtn")
        self.btn_imprimir.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_imprimir.clicked.connect(self.imprimir_comanda)
        root.addWidget(self.btn_imprimir)

        self.actualizar_boton_principal()

    def actualizar_label_encargado(self):
        activos = self.db.listar_encargados()
        actual = self.db.get_config("encargado_actual", "")
        if actual not in activos:
            actual = activos[0] if activos else "Sin asignar"
            if activos:
                self.db.set_config("encargado_actual", actual)
        self.lbl_encargado_actual.setText(f"Encargado: {actual}")

    def actualizar_boton_principal(self):
        conectar = self.db.get_config("conectar_impresora", "1") == "1"
        if conectar:
            self.btn_imprimir.setText("🖨️  IMPRIMIR COMANDA")
        else:
            self.btn_imprimir.setText("📝  REGISTRAR COMANDA")

    def abrir_configuracion(self):
        dlg = ConfiguracionDialog(self.db, self)
        if dlg.exec():
            self.actualizar_label_encargado()
            self.actualizar_boton_principal()

    def abrir_historial(self):
        dlg = HistorialDialog(self.db, self)
        dlg.exec()

    def pegar_portapapeles(self):
        clipboard = QApplication.clipboard()
        self.txt_pedido.setText(clipboard.text())

    def limpiar_campos(self):
        self.txt_pedido.clear()
        self.txt_cliente.clear()
        self.txt_nro_pedido.clear()
        self.cmb_plataforma.setCurrentText("WhatsApp")

    def actualizar_campo_nro_pedido(self, plataforma):
        visible = plataforma != "WhatsApp"
        self.lbl_nro_pedido.setVisible(visible)
        self.txt_nro_pedido.setVisible(visible)
        if not visible:
            self.txt_nro_pedido.clear()

    def catalogo_productos_parser(self):
        return [
            (nombre, abreviatura, color)
            for _, nombre, abreviatura, color in self.db.listar_productos()
        ]


    def imprimir_comanda(self):
        texto = self.txt_pedido.toPlainText().strip()
        if not texto:
            QMessageBox.warning(self, "Atención", "El detalle del pedido está vacío.")
            return

        conectar = self.db.get_config("conectar_impresora", "1") == "1"
        encargado = self.db.get_config("encargado_actual", "")
        cliente = self.txt_cliente.text().strip()
        plataforma = self.cmb_plataforma.currentText()

        if not conectar:
            try:
                catalogo = self.catalogo_productos_parser()
                pedido = parsear_pedido_wpp(texto, catalogo)
                nro_pedido = self.txt_nro_pedido.text().strip()
                self.db.guardar_comanda(encargado, cliente, plataforma, pedido, texto, nro_pedido)
                QMessageBox.information(self, "Éxito", "Comanda registrada correctamente (sin impresión).")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo registrar la comanda:\n{e}")
            return

        ip = self.db.get_config("ip_impresora", "192.168.100.126")
        puerto = 9100

        try:
            nro_pedido = self.txt_nro_pedido.text().strip()
            catalogo = self.catalogo_productos_parser()
            payload, pedido = generar_bytes_escpos(
                texto, cliente, plataforma, nro_pedido, catalogo
            )

            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(4)
                s.connect((ip, puerto))
                s.sendall(payload)

            self.db.guardar_comanda(encargado, cliente, plataforma, pedido, texto, nro_pedido)
            QMessageBox.information(self, "Éxito", "Comanda impresa y guardada en el registro.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo enviar la comanda a {ip}:{puerto}\n\nDetalle: {e}")
