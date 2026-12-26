import os
import re
import sys
import socket
import unicodedata
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
                             QTextEdit, QPushButton, QLabel, QLineEdit, QMessageBox)
from PyQt6.QtGui import QFont, QIcon
from PIL import Image

def resource_path(relative_path):
    """Obtiene la ruta real del archivo, incluso compilado con PyInstaller."""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)


def limpiar_ascii(texto):
    """Quita tildes y símbolos especiales (¡, ¿, •) para evitar caracteres raros en la Sunmi."""
    texto = texto.replace('•', '').replace('¡', '').replace('¿', '')
    nfkd = unicodedata.normalize('NFKD', texto)
    return nfkd.encode('ascii', 'ignore').decode('ascii')


def image_to_escpos(image_path, max_width=240):
    """Convierte logo.png a bytes ESC/POS en negro fuerte usando transparencia o brillo."""
    img = Image.open(image_path).convert("RGBA")

    # Redimensionar manteniendo proporción
    w, h = img.size
    if w > max_width:
        h = int(h * (max_width / w))
        w = max_width
        img = img.resize((w, h), Image.Resampling.LANCZOS)

    # Detectar si la imagen tiene píxeles transparentes (alpha < 250)
    alpha = img.getchannel("A")
    tiene_transparencia = alpha.getextrema()[0] < 250

    if tiene_transparencia:
        # Todo lo que no sea transparente sale NEGRO PURO (0)
        bw = alpha.point(lambda a: 0 if a > 50 else 255, '1')
    else:
        # Si es fondo sólido blanco, todo lo que no sea blanco casi puro sale negro
        gray = img.convert("L")
        bw = gray.point(lambda g: 0 if g < 230 else 255, '1')

    # Ancho en bytes (múltiplo de 8)
    width_bytes = (w + 7) // 8
    raster = bytearray()
    for y in range(h):
        for x_byte in range(width_bytes):
            byte = 0
            for bit in range(8):
                x = x_byte * 8 + bit
                if x < w and bw.getpixel((x, y)) == 0:
                    byte |= (1 << (7 - bit))
            raster.append(byte)

    xL, xH = width_bytes & 0xFF, (width_bytes >> 8) & 0xFF
    yL, yH = h & 0xFF, (h >> 8) & 0xFF
    return b'\x1d\x76\x30\x00' + bytes([xL, xH, yL, yH]) + bytes(raster)


class WrapUpComandasApp(QWidget):
    def __init__(self):
        super().__init__()
        self.initUI()

    def initUI(self):
        self.setWindowTitle('Wrap Up - Gestor de Comandas')
        icono = QIcon(resource_path("logo.png"))
        self.setWindowIcon(icono)
        self.resize(500, 600)

        layout = QVBoxLayout()

        ip_layout = QHBoxLayout()
        ip_layout.addWidget(QLabel("IP Sunmi V2 Pro:"))
        self.ip_input = QLineEdit("192.168.100.126")
        ip_layout.addWidget(self.ip_input)
        layout.addLayout(ip_layout)

        layout.addWidget(QLabel("Detalle del Pedido (WhatsApp / Notas):"))
        self.txt_pedido = QTextEdit()
        self.txt_pedido.setPlaceholderText("Pega aca el texto del catalogo de WhatsApp o escribi los items...")
        layout.addWidget(self.txt_pedido)

        btn_layout = QHBoxLayout()
        btn_pegar = QPushButton("📋 Pegar del Portapapeles")
        btn_pegar.clicked.connect(self.pegar_portapapeles)
        btn_layout.addWidget(btn_pegar)

        btn_limpiar = QPushButton("🗑️ Limpiar")
        btn_limpiar.clicked.connect(self.txt_pedido.clear)
        btn_layout.addWidget(btn_limpiar)
        layout.addLayout(btn_layout)

        self.btn_imprimir = QPushButton("🖨️ IMPRIMIR COMANDA (Wrap Up)")
        self.btn_imprimir.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        self.btn_imprimir.setStyleSheet("background-color: #4CAF50; color: white; padding: 12px; border-radius: 5px;")
        self.btn_imprimir.clicked.connect(self.imprimir_comanda)
        layout.addWidget(self.btn_imprimir)

        self.setLayout(layout)

    def pegar_portapapeles(self):
        clipboard = QApplication.clipboard()
        self.txt_pedido.setText(clipboard.text())

    def parsear_pedido_wpp(self, texto):
        """Devuelve un dict estructurado si el texto viene de WhatsApp Web, o None si es manual."""
        lineas = [l.strip() for l in texto.split('\n') if l.strip() and l.strip() != '•']
        if not lineas:
            return None

        es_wpp = any(re.search(r'(Cantidad|数量)\s*:', l, re.IGNORECASE) for l in lineas)
        if not es_wpp:
            return None

        fecha = ""
        total_items = ""
        total_monto = ""
        items = []

        i = 0
        while i < len(lineas):
            l = lineas[i]

            m_items = re.match(r'^(\d+)\s*art[íi]culos?$|^項目数\s*(\d+)$', l, re.IGNORECASE)
            if m_items:
                total_items = m_items.group(1) or m_items.group(2)
                i += 1
                continue

            if 'estimado' in l.lower() or '見積もり' in l:
                total_monto = re.sub(r'\s*\(.*?\)\s*', '', l).strip()
                i += 1
                continue

            if re.match(r'^\d{1,2}:\d{2},\s*\d{2,4}/\d{2}/\d{2,4}$', l):
                fecha = l
                i += 1
                continue

            if i + 2 < len(lineas) and re.search(r'^(Cantidad|数量)\s*:\s*(\d+)', lineas[i + 2], re.IGNORECASE):
                nombre = l
                precio = lineas[i + 1].replace('ARS ', '$').strip()
                cant = re.search(r'(\d+)', lineas[i + 2]).group(1)
                items.append((cant, nombre, precio))
                i += 3
                continue

            i += 1

        if not items:
            return None

        return {
            "fecha": fecha,
            "total_items": total_items,
            "total_monto": total_monto,
            "items": items
        }

    def generar_bytes_escpos(self, contenido_texto):
        """Genera el buffer ESC/POS con logo, formato de cocina y sin caracteres rotos."""
        buffer = bytearray()

        # Reset impresora
        buffer.extend(b'\x1b\x40')

        # Centrado
        buffer.extend(b'\x1b\x61\x01')

        # Imprimir logo.png si existe
        logo_path = resource_path("logo.png")
        if os.path.exists(logo_path):
            try:
                buffer.extend(image_to_escpos(logo_path, max_width=280))
                buffer.extend(b'\n')
            except Exception as e:
                print(f"No se pudo procesar el logo: {e}")

        # Izquierda
        buffer.extend(b'\x1b\x61\x00')

        pedido = self.parsear_pedido_wpp(contenido_texto)
        if pedido:
            if pedido["fecha"]:
                buffer.extend(f"Fecha: {limpiar_ascii(pedido['fecha'])}\n".encode('ascii'))
            if pedido["total_items"]:
                buffer.extend(f"Items: {pedido['total_items']}\n".encode('ascii'))
            buffer.extend(b"--------------------------------\n")

            for cant, nombre, precio in pedido["items"]:
                # Cantidad y nombre en negrita
                buffer.extend(b'\x1b\x45\x01')  # Bold ON
                buffer.extend(f"{cant}x {limpiar_ascii(nombre)}\n".encode('ascii'))
                buffer.extend(b'\x1b\x45\x00')  # Bold OFF
                buffer.extend(f"   {limpiar_ascii(precio)}\n".encode('ascii'))

            buffer.extend(b"--------------------------------\n")
            if pedido["total_monto"]:
                buffer.extend(b'\x1b\x45\x01')  # Bold ON
                buffer.extend(b'\x1b\x21\x10')  # Doble alto
                buffer.extend(f"TOTAL: {limpiar_ascii(pedido['total_monto'])}\n".encode('ascii'))
                buffer.extend(b'\x1b\x21\x00')  # Normal
                buffer.extend(b'\x1b\x45\x00')  # Bold OFF
        else:
            # Si es texto libre / nota manual
            for linea in contenido_texto.split('\n'):
                buffer.extend(f"{limpiar_ascii(linea)}\n".encode('ascii'))

        # Pie del ticket y avance
        buffer.extend(b'\x1b\x61\x01')
        buffer.extend(b"\n--------------------------------\n")
        buffer.extend(b"Gracias por elegir Wrap Up!\n\n\n\n")
        buffer.extend(b'\x1b\x64\x01')

        return buffer

    def imprimir_comanda(self):
        texto = self.txt_pedido.toPlainText().strip()
        if not texto:
            QMessageBox.warning(self, "Atencion", "El detalle del pedido esta vacio.")
            return

        ip = self.ip_input.text().strip()
        puerto = 9100

        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(4)
            s.connect((ip, puerto))

            payload = self.generar_bytes_escpos(texto)
            s.sendall(payload)
            s.close()

            QMessageBox.information(self, "Exito", "Comanda enviada a la Sunmi V2 Pro.")
        except Exception as e:
            QMessageBox.critical(self, "Error de Conexion", f"No se pudo conectar con la terminal en {ip}:{puerto}\n\nDetalle: {e}")


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(resource_path("logo.png")))
    ex = WrapUpComandasApp()
    ex.show()
    sys.exit(app.exec())
