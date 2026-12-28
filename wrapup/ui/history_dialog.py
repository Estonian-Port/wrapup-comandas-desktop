from datetime import datetime, timedelta

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QFileDialog,
    QMessageBox, QWidget, QGridLayout
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor

from wrapup.core.text import formatear_ars, parsear_monto_float
from .detail_dialog import DetalleComandaDialog
from .styles import ESTILO_GLOBAL, ESTILO_SCROLLBAR_MODERNA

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
        self.offset = 0
        self.filas_actuales = []
        self.setWindowTitle("Historial y Resumen de Comandas")
        self.resize(940, 580)
        self.setStyleSheet(ESTILO_GLOBAL)
        self.initUI()
        self.cambiar_periodo("dia")

    def initUI(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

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

        stats_row = QHBoxLayout()
        stats_row.setSpacing(12)

        self.lbl_stat_cant = self._crear_stat_card(stats_row, "COMANDAS", "0")
        self.lbl_stat_total = self._crear_stat_card(stats_row, "TOTAL FACTURADO", "$0")
        self.lbl_stat_prom = self._crear_stat_card(stats_row, "TICKET PROMEDIO", "$0")

        layout.addLayout(stats_row)

        self.lbl_ventas_productos = QLabel("Productos vendidos")
        self.lbl_ventas_productos.setObjectName("Subtitle")
        self.lbl_ventas_productos.setStyleSheet(
            "background: transparent; color: #555555; padding: 4px 2px;"
        )
        ventas_widget = QWidget()
        ventas_layout = QVBoxLayout(ventas_widget)
        ventas_layout.setContentsMargins(0, 0, 0, 0)
        ventas_layout.setSpacing(4)
        ventas_layout.addWidget(self.lbl_ventas_productos)
        self.ventas_badges_widget = QWidget()
        self.ventas_badges_layout = QGridLayout(self.ventas_badges_widget)
        self.ventas_badges_layout.setContentsMargins(0, 0, 0, 0)
        self.ventas_badges_layout.setHorizontalSpacing(8)
        self.ventas_badges_layout.setVerticalSpacing(6)
        for column in range(4):
            self.ventas_badges_layout.setColumnStretch(column, 1)
        ventas_layout.addWidget(self.ventas_badges_widget)
        layout.addWidget(ventas_widget)

        self.tabla = QTableWidget()
        self.tabla.setColumnCount(8)
        self.tabla.setStyleSheet(ESTILO_SCROLLBAR_MODERNA)
        self.tabla.setHorizontalHeaderLabels(["Fecha / Hora", "Encargado", "Cliente", "Plataforma", "Nro. pedido", "Items", "Detalle", "Total"])
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        self.tabla.horizontalHeader().setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla.cellClicked.connect(self.ver_detalle_fila)
        self.tabla.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(self.tabla)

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
        self.offset = 0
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

        else:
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
        self.btn_next.setEnabled(self.offset < 0)

        self.filas_actuales = self.db.obtener_comandas_rango(desde_str, hasta_str)
        self.tabla.setRowCount(len(self.filas_actuales))

        total_plata = 0.0
        for row_idx, fila in enumerate(self.filas_actuales):
            _, fecha_hora, encargado, cliente, plataforma, nro_pedido, total_items, detalle, total_monto, _ = fila
            total_plata += parsear_monto_float(total_monto)

            valores = [
                fecha_hora,
                encargado or "-",
                cliente or "-",
                plataforma or "-",
                nro_pedido or "-",
                total_items or "-",
                detalle or "-",
                total_monto or "-"
            ]
            for col_idx, val in enumerate(valores):
                item = QTableWidgetItem(str(val))
                if col_idx in (3, 4, 5, 7):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tabla.setItem(row_idx, col_idx, item)

        cant = len(self.filas_actuales)
        promedio = (total_plata / cant) if cant > 0 else 0.0
        self.lbl_stat_cant.setText(str(cant))
        self.lbl_stat_total.setText(formatear_ars(total_plata))
        self.lbl_stat_prom.setText(formatear_ars(promedio))

        ventas = self.db.obtener_ventas_productos(desde_str, hasta_str)
        self._actualizar_badges_ventas(ventas)

    def _actualizar_badges_ventas(self, ventas):
        while self.ventas_badges_layout.count():
            item = self.ventas_badges_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        if not ventas:
            self.ventas_badges_layout.addWidget(QLabel("Sin registros"), 0, 0)
            return

        colores = {}
        for _, nombre, abreviatura, color in self.db.listar_productos(incluir_inactivos=True):
            colores[nombre] = color
            colores[abreviatura] = color
        for index, (nombre, abreviatura, cantidad) in enumerate(ventas):
            color = QColor(colores.get(abreviatura) or colores.get(nombre, "#607D8B"))
            color_texto = "#212121" if color.lightness() > 155 else "#FFFFFF"
            badge = QLabel(f"{cantidad} × {nombre}")
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge.setToolTip(f"{nombre} ({abreviatura or 'sin abreviatura'})")
            badge.setStyleSheet(
                f"background-color: {color.name()}; color: {color_texto};"
                " border-radius: 9px; padding: 6px 8px; font-weight: bold;"
            )
            self.ventas_badges_layout.addWidget(badge, index // 4, index % 4)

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
            dlg = DetalleComandaDialog(self.filas_actuales[row], self.db, self)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                self.cargar_datos()
