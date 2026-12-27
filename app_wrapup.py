import os
import re
import sys
import csv
import socket
import sqlite3
import unicodedata
from datetime import datetime, timedelta
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QPushButton, QLabel, QLineEdit, QMessageBox,
    QComboBox, QInputDialog, QFileDialog, QFrame, QDialog,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView
)
from PyQt6.QtGui import QIcon
from PyQt6.QtCore import Qt
from PIL import Image, ImageDraw, ImageFont


def resource_path(relative_path):
    """Obtiene la ruta real de recursos empaquetados (ej. logo.png)."""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)


def app_data_path(filename):
    """Guarda la base de datos junto al ejecutable (no en la carpeta temporal de PyInstaller)."""
    if getattr(sys, 'frozen', False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, filename)


def limpiar_ascii(texto):
    """Quita tildes y símbolos especiales para evitar caracteres raros."""
    texto = texto.replace('•', '').replace('¡', '').replace('¿', '')
    nfkd = unicodedata.normalize('NFKD', texto)
    return nfkd.encode('ascii', 'ignore').decode('ascii')


def parsear_monto_float(monto_str):
    """Convierte strings tipo 'ARS 60,600.00', '$19.800' o '19800' a float correctamente."""
    if not monto_str:
        return 0.0
    limpio = re.sub(r'[^\d.,]', '', str(monto_str))
    if not limpio:
        return 0.0

    # Si tiene coma y punto, el último separador indica los decimales
    if ',' in limpio and '.' in limpio:
        if limpio.rfind('.') > limpio.rfind(','):
            limpio = limpio.replace(',', '')
        else:
            limpio = limpio.replace('.', '').replace(',', '.')
    elif '.' in limpio:
        # Si termina en 3 dígitos (ej. "19.800" o "1.200.000"), es separador de miles
        partes = limpio.split('.')
        if len(partes) > 2 or (len(partes) == 2 and len(partes[-1]) == 3):
            limpio = limpio.replace('.', '')
    elif ',' in limpio:
        # Si termina en 2 dígitos (ej. "19800,50"), es decimal; si no, es miles
        partes = limpio.split(',')
        if len(partes) == 2 and len(partes[-1]) == 2:
            limpio = limpio.replace(',', '.')
        else:
            limpio = limpio.replace(',', '')

    try:
        return float(limpio)
    except ValueError:
        return 0.0


def formatear_ars(valor):
    """Formatea un número como '$19.800' (sin centavos y con separador de miles)."""
    return f"${round(valor):,}".replace(",", ".")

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
QLineEdit, QComboBox, QTextEdit {
    background-color: #FAFAFB;
    border: 1px solid #D5D9E0;
    border-radius: 8px;
    padding: 7px 10px;
    color: #212121;
}
QLineEdit:focus, QComboBox:focus, QTextEdit:focus {
    border: 1.5px solid #2E7D32;
    background-color: #FFFFFF;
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
QPushButton#IconBtn {
    padding: 6px;
    border-radius: 8px;
    font-size: 14px;
    font-weight: bold;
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
"""


class WrapUpDB:
    """Maneja la base de datos local SQLite (comandas y encargados)."""

    def __init__(self, db_name="wrapup_db.sqlite"):
        self.db_path = app_data_path(db_name)
        self.init_db()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def init_db(self):
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS encargados (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nombre TEXT UNIQUE NOT NULL
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS comandas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    fecha_hora TEXT NOT NULL,
                    encargado TEXT,
                    cliente TEXT,
                    total_items TEXT,
                    detalle_items TEXT,
                    total_monto TEXT,
                    texto_original TEXT
                )
            """)
            cursor.execute("SELECT COUNT(*) FROM encargados")
            if cursor.fetchone()[0] == 0:
                iniciales = ["Facundo", "Leandro", "Lidia", "Ezequiel"]
                cursor.executemany(
                    "INSERT OR IGNORE INTO encargados (nombre) VALUES (?)",
                    [(n,) for n in iniciales]
                )
            conn.commit()

    def listar_encargados(self):
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT nombre FROM encargados ORDER BY nombre ASC")
            return [row[0] for row in cursor.fetchall()]

    def agregar_encargado(self, nombre):
        nombre = nombre.strip()
        if not nombre:
            return False
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT OR IGNORE INTO encargados (nombre) VALUES (?)", (nombre,))
            conn.commit()
            return cursor.rowcount > 0

    def borrar_encargado(self, nombre):
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM encargados WHERE nombre = ?", (nombre,))
            conn.commit()
            return cursor.rowcount > 0

    def guardar_comanda(self, encargado, cliente, pedido, texto_original):
        ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        if pedido:
            total_items = pedido.get("total_items") or ""
            total_monto = pedido.get("total_monto") or ""
            detalle_items = " | ".join(
                f"{cant}x {nombre}" + (f" ({precio})" if precio else "")
                for cant, nombre, precio in pedido.get("items", [])
            )
        else:
            total_items = ""
            total_monto = ""
            detalle_items = " | ".join(l.strip() for l in texto_original.split('\n') if l.strip())

        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO comandas
                (fecha_hora, encargado, cliente, total_items, detalle_items, total_monto, texto_original)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (ahora, encargado, cliente, total_items, detalle_items, total_monto, texto_original))
            conn.commit()

    def obtener_comandas_rango(self, desde_str, hasta_str):
        """Devuelve comandas entre desde_str (incluido) y hasta_str (excluido)."""
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, fecha_hora, encargado, cliente, total_items, detalle_items, total_monto, texto_original
                FROM comandas
                WHERE fecha_hora >= ? AND fecha_hora < ?
                ORDER BY id DESC
            """, (desde_str, hasta_str))
            return cursor.fetchall()

    def exportar_csv(self, ruta_archivo, filas=None):
        if filas is None:
            filas = self.obtener_comandas_rango("1970-01-01 00:00:00", "2999-12-31 23:59:59")
        with open(ruta_archivo, mode="w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["ID", "Fecha y Hora", "Encargado", "Cliente", "Cant. Items", "Detalle Pedido", "Total"])
            for fila in filas:
                writer.writerow(fila[:7])
        return len(filas)

class DetalleComandaDialog(QDialog):
    """Muestra en grande toda la información de una comanda al hacer clic en una fila."""

    def __init__(self, fila, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Detalle de Comanda #{fila[0]}")
        self.resize(520, 480)
        self.setStyleSheet(ESTILO_GLOBAL)

        _, fecha_hora, encargado, cliente, total_items, detalle, total_monto, texto_original = fila

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        # Card de resumen superior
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
            f"<b>Cantidad de ítems:</b> {total_items or '-'}<br>"
            f"<b>Total:</b> {total_monto or '-'}"
        )
        lbl_info.setStyleSheet("font-size: 13px; color: #333333; background: transparent;")
        lbl_info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        c_layout.addWidget(lbl_info)
        layout.addWidget(card)

        # Detalle formateado
        lbl_det = QLabel("Detalle formateado")
        lbl_det.setObjectName("FieldLabel")
        layout.addWidget(lbl_det)

        txt_det = QTextEdit()
        txt_det.setReadOnly(True)
        txt_det.setPlainText((detalle or "-").replace(" | ", "\n"))
        txt_det.setMaximumHeight(130)
        layout.addWidget(txt_det)

        # Texto original completo
        lbl_orig = QLabel("Texto original del pedido")
        lbl_orig.setObjectName("FieldLabel")
        layout.addWidget(lbl_orig)

        txt_orig = QTextEdit()
        txt_orig.setReadOnly(True)
        txt_orig.setPlainText(texto_original or "-")
        layout.addWidget(txt_orig)

        # Botón cerrar
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.clicked.connect(self.close)
        btn_row.addWidget(btn_cerrar)
        layout.addLayout(btn_row)

class HistorialDialog(QDialog):
    """Ventana moderna para visualizar comandas por Día, Semana o Mes con navegación atrás/adelante."""

    MESES_ES = [
        "", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
        "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
    ]

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.periodo_actual = "dia"
        self.offset = 0  # 0 = actual, -1 = anterior, -2 = trasanterior, etc.
        self.filas_actuales = []
        self.setWindowTitle("Historial y Resumen de Comandas")
        self.resize(880, 580)
        self.setStyleSheet(ESTILO_GLOBAL)
        self.initUI()
        self.cambiar_periodo("dia")

    def initUI(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        # Header con título y selector de modo (sin "Todas")
        top_row = QHBoxLayout()
        title_box = QVBoxLayout()
        lbl_t = QLabel("Registro de Comandas")
        lbl_t.setObjectName("Title")
        lbl_s = QLabel("Usá las flechas para recorrer días, semanas o meses anteriores.")
        lbl_s.setObjectName("Subtitle")
        title_box.addWidget(lbl_t)
        title_box.addWidget(lbl_s)
        top_row.addLayout(title_box)
        top_row.addStretch()

        self.botones_filtro = {}
        for clave, texto in [("dia", "Día"), ("semana", "Semana"), ("mes", "Mes")]:
            btn = QPushButton(texto)
            btn.setObjectName("FilterBtn")
            btn.clicked.connect(lambda checked, c=clave: self.cambiar_periodo(c))
            self.botones_filtro[clave] = btn
            top_row.addWidget(btn)

        layout.addLayout(top_row)

        # Barra de navegación Atrás / Etiqueta / Adelante
        nav_card = QFrame()
        nav_card.setObjectName("StatCard")
        nav_layout = QHBoxLayout(nav_card)
        nav_layout.setContentsMargins(12, 8, 12, 8)

        self.btn_prev = QPushButton("◀  Anterior")
        self.btn_prev.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_prev.clicked.connect(lambda: self.mover_offset(-1))
        nav_layout.addWidget(self.btn_prev)

        self.lbl_rango = QLabel("")
        self.lbl_rango.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_rango.setStyleSheet("font-size: 14px; font-weight: bold; color: #1A1A1A; background: transparent;")
        nav_layout.addWidget(self.lbl_rango, stretch=1)

        self.btn_next = QPushButton("Siguiente  ▶")
        self.btn_next.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_next.clicked.connect(lambda: self.mover_offset(1))
        nav_layout.addWidget(self.btn_next)

        layout.addWidget(nav_card)

        # Cards de estadísticas
        stats_row = QHBoxLayout()
        stats_row.setSpacing(12)

        self.lbl_stat_cant = self._crear_stat_card(stats_row, "COMANDAS", "0")
        self.lbl_stat_total = self._crear_stat_card(stats_row, "TOTAL FACTURADO", "$0")
        self.lbl_stat_prom = self._crear_stat_card(stats_row, "TICKET PROMEDIO", "$0")

        layout.addLayout(stats_row)

        # Tabla
        self.tabla = QTableWidget()
        self.tabla.setColumnCount(6)
        self.tabla.setHorizontalHeaderLabels(["Fecha / Hora", "Encargado", "Cliente", "Items", "Detalle", "Total"])
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.tabla.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.cellClicked.connect(self.ver_detalle_fila)
        self.tabla.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self.tabla)

        # Footer con botón de exportar
        bottom_row = QHBoxLayout()
        bottom_row.addStretch()
        btn_csv = QPushButton("📊 Exportar vista a Excel (CSV)")
        btn_csv.clicked.connect(self.exportar_vista)
        bottom_row.addWidget(btn_csv)

        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.clicked.connect(self.close)
        bottom_row.addWidget(btn_cerrar)
        layout.addLayout(bottom_row)

    def _crear_stat_card(self, parent_layout, titulo, valor_inicial):
        card = QFrame()
        card.setObjectName("StatCard")
        l = QVBoxLayout(card)
        l.setContentsMargins(16, 12, 16, 12)
        lbl_titulo = QLabel(titulo)
        lbl_titulo.setObjectName("StatLabel")
        lbl_valor = QLabel(valor_inicial)
        lbl_valor.setObjectName("StatValue")
        l.addWidget(lbl_titulo)
        l.addWidget(lbl_valor)
        parent_layout.addWidget(card)
        return lbl_valor

    def cambiar_periodo(self, periodo):
        self.periodo_actual = periodo
        self.offset = 0  # Volver siempre al período actual al cambiar de modo
        for clave, btn in self.botones_filtro.items():
            btn.setProperty("active", "true" if clave == periodo else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.cargar_datos()

    def mover_offset(self, delta):
        nuevo = self.offset + delta
        if nuevo > 0:
            return
        self.offset = nuevo
        self.cargar_datos()

    def _calcular_rango(self):
        hoy = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

        if self.periodo_actual == "dia":
            inicio = hoy + timedelta(days=self.offset)
            fin = inicio + timedelta(days=1)
            if self.offset == 0:
                etiqueta = f"Hoy — {inicio.strftime('%d/%m/%Y')}"
            elif self.offset == -1:
                etiqueta = f"Ayer — {inicio.strftime('%d/%m/%Y')}"
            elif self.offset == -2:
                etiqueta = f"Anteayer — {inicio.strftime('%d/%m/%Y')}"
            else:
                etiqueta = inicio.strftime("%d/%m/%Y")

        elif self.periodo_actual == "semana":
            # Semana de lunes a domingo
            lunes_actual = hoy - timedelta(days=hoy.weekday())
            inicio = lunes_actual + timedelta(weeks=self.offset)
            fin = inicio + timedelta(days=7)
            domingo = fin - timedelta(days=1)
            rango_txt = f"{inicio.strftime('%d/%m/%Y')} al {domingo.strftime('%d/%m/%Y')}"
            if self.offset == 0:
                etiqueta = f"Esta semana ({rango_txt})"
            elif self.offset == -1:
                etiqueta = f"Semana pasada ({rango_txt})"
            else:
                etiqueta = f"Semana ({rango_txt})"

        else:  # mes
            total_meses = hoy.year * 12 + (hoy.month - 1) + self.offset
            anio = total_meses // 12
            mes = (total_meses % 12) + 1
            inicio = datetime(anio, mes, 1)
            if mes == 12:
                fin = datetime(anio + 1, 1, 1)
            else:
                fin = datetime(anio, mes + 1, 1)
            nombre_mes = f"{self.MESES_ES[mes]} {anio}"
            etiqueta = f"Este mes — {nombre_mes}" if self.offset == 0 else nombre_mes

        return inicio.strftime("%Y-%m-%d %H:%M:%S"), fin.strftime("%Y-%m-%d %H:%M:%S"), etiqueta

    def cargar_datos(self):
        desde_str, hasta_str, etiqueta = self._calcular_rango()
        self.lbl_rango.setText(etiqueta)
        # Deshabilitar "Siguiente" cuando estamos en el día/semana/mes actual
        self.btn_next.setEnabled(self.offset < 0)

        self.filas_actuales = self.db.obtener_comandas_rango(desde_str, hasta_str)
        self.tabla.setRowCount(len(self.filas_actuales))

        total_plata = 0.0
        for row_idx, fila in enumerate(self.filas_actuales):
            _, fecha_hora, encargado, cliente, total_items, detalle, total_monto, _ = fila
            total_plata += parsear_monto_float(total_monto)

            valores = [
                fecha_hora,
                encargado or "-",
                cliente or "-",
                total_items or "-",
                detalle or "-",
                total_monto or "-"
            ]
            for col_idx, val in enumerate(valores):
                item = QTableWidgetItem(str(val))
                if col_idx in (3, 5):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tabla.setItem(row_idx, col_idx, item)

        cant = len(self.filas_actuales)
        promedio = (total_plata / cant) if cant > 0 else 0.0
        self.lbl_stat_cant.setText(str(cant))
        self.lbl_stat_total.setText(formatear_ars(total_plata))
        self.lbl_stat_prom.setText(formatear_ars(promedio))

    def exportar_vista(self):
        nombre_sugerido = f"comandas_{self.periodo_actual}_{datetime.now().strftime('%Y-%m-%d')}.csv"
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Guardar vista como CSV (Excel)", nombre_sugerido, "Archivos CSV (*.csv)"
        )
        if not ruta:
            return
        try:
            cant = self.db.exportar_csv(ruta, self.filas_actuales)
            QMessageBox.information(self, "Exportado", f"Se exportaron {cant} comandas a:\n{ruta}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo exportar:\n{e}")

    def ver_detalle_fila(self, row, col):
        if 0 <= row < len(self.filas_actuales):
            dlg = DetalleComandaDialog(self.filas_actuales[row], self)
            dlg.exec()


class WrapUpComandasApp(QWidget):
    def __init__(self):
        super().__init__()
        self.db = WrapUpDB()
        self.setStyleSheet(ESTILO_GLOBAL)
        self.initUI()

    def initUI(self):
        self.setWindowTitle('Wrap Up - Gestor de Comandas')
        self.setWindowIcon(QIcon(resource_path("logo.png")))
        self.resize(560, 740)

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
        lbl_sub = QLabel("Servidor TCP 9100 • Impresión térmica Sunmi V2 Pro")
        lbl_sub.setObjectName("Subtitle")
        title_col.addWidget(lbl_title)
        title_col.addWidget(lbl_sub)
        h_layout.addLayout(title_col)
        h_layout.addStretch()

        btn_historial = QPushButton("📊 Historial")
        btn_historial.clicked.connect(self.abrir_historial)
        h_layout.addWidget(btn_historial)
        root.addWidget(header_card)

        # --- CARD DE CONFIGURACIÓN (IP, Encargado, Cliente) ---
        config_card = QFrame()
        config_card.setObjectName("Card")
        c_layout = QVBoxLayout(config_card)
        c_layout.setContentsMargins(18, 16, 18, 16)
        c_layout.setSpacing(10)

        # IP Sunmi
        row_ip = QHBoxLayout()
        lbl_ip = QLabel("IP Terminal")
        lbl_ip.setObjectName("FieldLabel")
        lbl_ip.setFixedWidth(100)
        self.ip_input = QLineEdit("192.168.100.126")
        row_ip.addWidget(lbl_ip)
        row_ip.addWidget(self.ip_input)
        c_layout.addLayout(row_ip)

        # Encargado
        row_enc = QHBoxLayout()
        lbl_enc = QLabel("Encargado")
        lbl_enc.setObjectName("FieldLabel")
        lbl_enc.setFixedWidth(100)
        self.cmb_encargado = QComboBox()
        self.cargar_encargados_ui()
        btn_add_enc = QPushButton("+")
        btn_add_enc.setObjectName("IconBtn")
        btn_add_enc.setFixedWidth(36)
        btn_add_enc.setToolTip("Agregar encargado")
        btn_add_enc.clicked.connect(self.agregar_encargado_ui)
        btn_del_enc = QPushButton("−")
        btn_del_enc.setObjectName("IconBtn")
        btn_del_enc.setFixedWidth(36)
        btn_del_enc.setToolTip("Borrar encargado seleccionado")
        btn_del_enc.clicked.connect(self.borrar_encargado_ui)
        row_enc.addWidget(lbl_enc)
        row_enc.addWidget(self.cmb_encargado, stretch=1)
        row_enc.addWidget(btn_add_enc)
        row_enc.addWidget(btn_del_enc)
        c_layout.addLayout(row_enc)

        # Cliente
        row_cli = QHBoxLayout()
        lbl_cli = QLabel("Cliente")
        lbl_cli.setObjectName("FieldLabel")
        lbl_cli.setFixedWidth(100)
        self.txt_cliente = QLineEdit()
        self.txt_cliente.setPlaceholderText("Opcional: Nombre y/o apellido...")
        row_cli.addWidget(lbl_cli)
        row_cli.addWidget(self.txt_cliente)
        c_layout.addLayout(row_cli)

        root.addWidget(config_card)

        # --- CARD DEL PEDIDO ---
        pedido_card = QFrame()
        pedido_card.setObjectName("Card")
        p_layout = QVBoxLayout(pedido_card)
        p_layout.setContentsMargins(18, 16, 18, 16)
        p_layout.setSpacing(10)

        p_header = QHBoxLayout()
        lbl_ped = QLabel("Detalle del Pedido (WhatsApp / Notas)")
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
        self.txt_pedido.setPlaceholderText("Pegá acá el texto del catálogo de WhatsApp o escribí los ítems...")
        p_layout.addWidget(self.txt_pedido)

        root.addWidget(pedido_card, stretch=1)

        # --- BOTÓN PRINCIPAL ---
        self.btn_imprimir = QPushButton("🖨️  IMPRIMIR COMANDA")
        self.btn_imprimir.setObjectName("PrimaryBtn")
        self.btn_imprimir.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_imprimir.clicked.connect(self.imprimir_comanda)
        root.addWidget(self.btn_imprimir)

    def abrir_historial(self):
        dlg = HistorialDialog(self.db, self)
        dlg.exec()

    def cargar_encargados_ui(self):
        actual = self.cmb_encargado.currentText()
        self.cmb_encargado.clear()
        lista = self.db.listar_encargados()
        self.cmb_encargado.addItems(lista)
        if actual in lista:
            self.cmb_encargado.setCurrentText(actual)

    def agregar_encargado_ui(self):
        nombre, ok = QInputDialog.getText(self, "Nuevo Encargado", "Nombre del encargado:")
        if ok and nombre.strip():
            if self.db.agregar_encargado(nombre.strip()):
                self.cargar_encargados_ui()
                self.cmb_encargado.setCurrentText(nombre.strip())
            else:
                QMessageBox.information(self, "Aviso", "Ese encargado ya existe.")

    def borrar_encargado_ui(self):
        nombre = self.cmb_encargado.currentText()
        if not nombre:
            return
        resp = QMessageBox.question(
            self, "Borrar Encargado",
            f"¿Seguro que querés borrar a '{nombre}' de la lista?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if resp == QMessageBox.StandardButton.Yes:
            self.db.borrar_encargado(nombre)
            self.cargar_encargados_ui()

    def pegar_portapapeles(self):
        clipboard = QApplication.clipboard()
        self.txt_pedido.setText(clipboard.text())

    def limpiar_campos(self):
        self.txt_pedido.clear()
        self.txt_cliente.clear()

    def parsear_pedido_wpp(self, texto):
        lineas = [l.strip().lstrip('•-*').strip() for l in texto.split('\n')]
        lineas = [l for l in lineas if l]
        if not lineas:
            return None

        fecha = ""
        total_items = ""
        total_monto = ""
        items = []

        es_wpp = any(re.search(r'(Cantidad|数量)\s*:', l, re.IGNORECASE) for l in lineas)

        i = 0
        while i < len(lineas):
            l = lineas[i]

            m_items = re.match(r'^(\d+)\s*(art[íi]culos?|items?)$|^項目数\s*(\d+)$', l, re.IGNORECASE)
            if m_items:
                total_items = m_items.group(1) or m_items.group(3)
                i += 1
                continue

            if re.search(r'^(total(\s+estimado)?\s*:|.*見積もり)', l, re.IGNORECASE):
                total_monto = re.sub(r'^(total(\s+estimado)?\s*:\s*)', '', l, flags=re.IGNORECASE)
                total_monto = re.sub(r'\s*\(.*?\)\s*', '', total_monto).strip()
                i += 1
                continue

            if re.match(r'^\d{1,2}:\d{2},\s*\d{2,4}/\d{2}/\d{2,4}$', l):
                fecha = l
                i += 1
                continue

            if es_wpp and i + 2 < len(lineas) and re.search(r'^(Cantidad|数量)\s*:\s*(\d+)', lineas[i + 2], re.IGNORECASE):
                nombre = l
                p_val = parsear_monto_float(lineas[i + 1])
                precio = formatear_ars(p_val) if p_val > 0 else lineas[i + 1].replace('ARS ', '$').strip()
                cant = re.search(r'(\d+)', lineas[i + 2]).group(1)
                items.append((cant, nombre, precio))
                i += 3
                continue

            if not es_wpp:
                m_manual = re.match(r'^(\d+)\s*[xX]\s+(.+)$', l)
                if m_manual:
                    cant = m_manual.group(1)
                    nombre = m_manual.group(2).strip()
                    precio = ""
                    if i + 1 < len(lineas) and re.match(r'^(\$|ARS\s*)?[\d.,]+$', lineas[i + 1], re.IGNORECASE):
                        p_val = parsear_monto_float(lineas[i + 1])
                        precio = formatear_ars(p_val) if p_val > 0 else lineas[i + 1].strip()
                        i += 1
                    items.append((cant, nombre, precio))
                    i += 1
                    continue

            i += 1

        if not items:
            return None

        if total_monto:
            t_val = parsear_monto_float(total_monto)
            if t_val > 0:
                total_monto = formatear_ars(t_val)

        # Si el pedido no trajo total, pero los ítems tienen precios, lo calculamos
        if not total_monto:
            suma = 0.0
            algun_precio = False
            for cant, _, precio in items:
                p_val = parsear_monto_float(precio)
                if p_val > 0:
                    suma += int(cant) * p_val
                    algun_precio = True
            if algun_precio:
                total_monto = formatear_ars(suma)

        # Si el pedido no trajo la cantidad total de ítems, la calculamos sumando cada línea
        if not total_items:
            total_items = str(sum(int(cant) for cant, _, _ in items))

        # Si el pedido no trajo fecha/hora, usamos la actual
        if not fecha:
            fecha = datetime.now().strftime("%H:%M, %d/%m/%Y")

        return {
            "fecha": fecha,
            "total_items": total_items,
            "total_monto": total_monto,
            "items": items
        }

    def cargar_fuente(self, size, bold=False):
        rutas = (
            [
                "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
            ]
            if bold
            else [
                "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
            ]
        )
        for ruta in rutas:
            if os.path.exists(ruta):
                return ImageFont.truetype(ruta, size)
        return ImageFont.load_default()

    def generar_bytes_escpos(self, contenido_texto, cliente=""):
        ANCHO_TICKET = 384
        MARGEN_X = 12

        font_normal = self.cargar_fuente(22, bold=False)
        font_bold = self.cargar_fuente(22, bold=True)
        font_pie = self.cargar_fuente(20, bold=False)

        lineas_dibujo = []
        pedido = self.parsear_pedido_wpp(contenido_texto)

        if cliente:
            lineas_dibujo.append(("txt", f"Cliente: {limpiar_ascii(cliente)}", font_bold, "L", 1.25))

        if pedido:
            if pedido["fecha"]:
                lineas_dibujo.append(("txt", f"Fecha: {limpiar_ascii(pedido['fecha'])}", font_normal, "L", 1.25))
            if pedido["total_items"]:
                lineas_dibujo.append(("txt", f"Items: {pedido['total_items']}", font_normal, "L", 1.25))
            lineas_dibujo.append(("sep", "", font_normal, "L", 1.0))

            for cant, nombre, precio in pedido["items"]:
                lineas_dibujo.append(("txt", f"{cant}x {limpiar_ascii(nombre)}", font_bold, "L", 1.25))
                if precio:
                    lineas_dibujo.append(("txt", f"   {limpiar_ascii(precio)}", font_normal, "L", 1.25))

            lineas_dibujo.append(("sep", "", font_normal, "L", 1.0))
            if pedido["total_monto"]:
                lineas_dibujo.append(("txt", f"TOTAL: {limpiar_ascii(pedido['total_monto'])}", font_normal, "L", 2.0))
            lineas_dibujo.append(("sep", "", font_normal, "L", 1.0))
        else:
            for linea in contenido_texto.split('\n'):
                lineas_dibujo.append(("txt", limpiar_ascii(linea), font_normal, "L", 1.25))
            lineas_dibujo.append(("sep", "", font_normal, "L", 1.0))

        lineas_dibujo.append(("txt", "Gracias por elegirnos! :)", font_pie, "C", 1.25))

        logo_img = None
        logo_path = resource_path("logo.png")
        if os.path.exists(logo_path):
            try:
                tmp = Image.open(logo_path).convert("RGBA")
                max_w = 240
                w, h = tmp.size
                if w > max_w:
                    h = int(h * (max_w / w))
                    w = max_w
                    tmp = tmp.resize((w, h), Image.Resampling.LANCZOS)
                fondo = Image.new("RGBA", tmp.size, (255, 255, 255, 255))
                logo_img = Image.alpha_composite(fondo, tmp).convert("L")
            except Exception as e:
                print(f"No se pudo procesar el logo: {e}")

        alto_total = 16
        if logo_img:
            alto_total += logo_img.height + 16
        for tipo, _, font, _, escala_y in lineas_dibujo:
            if tipo == "sep":
                alto_total += 24
            else:
                alto_total += int((font.size + 6) * escala_y) + 4
        alto_total += 20

        canvas = Image.new("L", (ANCHO_TICKET, alto_total), 255)
        draw = ImageDraw.Draw(canvas)
        y = 10

        if logo_img:
            x_logo = (ANCHO_TICKET - logo_img.width) // 2
            canvas.paste(logo_img, (x_logo, y))
            y += logo_img.height + 16

        for tipo, texto, font, align, escala_y in lineas_dibujo:
            if tipo == "sep":
                y_mid = y + 10
                for x in range(MARGEN_X, ANCHO_TICKET - MARGEN_X, 10):
                    draw.rectangle([x, y_mid, x + 3, y_mid + 2], fill=0)
                y += 24
            else:
                h_linea = font.size + 6
                tmp = Image.new("L", (ANCHO_TICKET, h_linea), 255)
                d_tmp = ImageDraw.Draw(tmp)
                if align == "C":
                    bbox = d_tmp.textbbox((0, 0), texto, font=font)
                    tw = bbox[2] - bbox[0]
                    x_txt = (ANCHO_TICKET - tw) // 2
                else:
                    x_txt = MARGEN_X
                d_tmp.text((x_txt, 0), texto, font=font, fill=0)

                if escala_y != 1.0:
                    nuevo_alto = int(h_linea * escala_y)
                    tmp = tmp.resize((ANCHO_TICKET, nuevo_alto), Image.Resampling.BILINEAR)
                else:
                    nuevo_alto = h_linea

                canvas.paste(tmp, (0, y))
                y += nuevo_alto + 4

        bw = canvas.point(lambda g: 0 if g < 180 else 255, '1')
        width_bytes = (ANCHO_TICKET + 7) // 8
        raster = bytearray()
        for py in range(bw.height):
            for x_byte in range(width_bytes):
                byte = 0
                for bit in range(8):
                    px = x_byte * 8 + bit
                    if px < ANCHO_TICKET and bw.getpixel((px, py)) == 0:
                        byte |= (1 << (7 - bit))
                raster.append(byte)

        xL, xH = width_bytes & 0xFF, (width_bytes >> 8) & 0xFF
        yL, yH = bw.height & 0xFF, (bw.height >> 8) & 0xFF

        buffer = bytearray()
        buffer.extend(b'\x1b\x40')
        buffer.extend(b'\x1b\x61\x01')
        buffer.extend(b'\x1d\x76\x30\x00' + bytes([xL, xH, yL, yH]) + bytes(raster))
        buffer.extend(b'\n\n\n\x1b\x64\x01')
        return buffer, pedido

    def imprimir_comanda(self):
        texto = self.txt_pedido.toPlainText().strip()
        if not texto:
            QMessageBox.warning(self, "Atención", "El detalle del pedido está vacío.")
            return

        ip = self.ip_input.text().strip()
        puerto = 9100
        encargado = self.cmb_encargado.currentText().strip()
        cliente = self.txt_cliente.text().strip()

        try:
            payload, pedido = self.generar_bytes_escpos(texto, cliente=cliente)

            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(4)
                s.connect((ip, puerto))
                s.sendall(payload)

            self.db.guardar_comanda(encargado, cliente, pedido, texto)
            QMessageBox.information(self, "Éxito", "Comanda impresa y guardada en el registro.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo enviar la comanda a {ip}:{puerto}\n\nDetalle: {e}")


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(resource_path("logo.png")))
    ex = WrapUpComandasApp()
    ex.show()
    sys.exit(app.exec())
