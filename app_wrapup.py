import os
import re
import sys
import socket
import unicodedata
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
                             QTextEdit, QPushButton, QLabel, QLineEdit, QMessageBox)
from PyQt6.QtGui import QFont, QIcon
from PIL import Image, ImageDraw, ImageFont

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
        """Devuelve un dict estructurado si el texto viene de WhatsApp Web o tiene formato manual (Nx Producto), o None si es texto libre."""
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

            # Cantidad de artículos (ej: "3 artículos" o "3 items")
            m_items = re.match(r'^(\d+)\s*(art[íi]culos?|items?)$|^項目数\s*(\d+)$', l, re.IGNORECASE)
            if m_items:
                total_items = m_items.group(1) or m_items.group(3)
                i += 1
                continue

            # Total estimado / Total
            if re.search(r'^(total(\s+estimado)?\s*:|.*見積もり)', l, re.IGNORECASE):
                total_monto = re.sub(r'^(total(\s+estimado)?\s*:\s*)', '', l, flags=re.IGNORECASE)
                total_monto = re.sub(r'\s*\(.*?\)\s*', '', total_monto).strip()
                i += 1
                continue

            # Fecha y hora (ej: "15:25, 26/12/2026")
            if re.match(r'^\d{1,2}:\d{2},\s*\d{2,4}/\d{2}/\d{2,4}$', l):
                fecha = l
                i += 1
                continue

            # Caso 1: Formato crudo de WhatsApp Web (Nombre / Precio / Cantidad: X)
            if es_wpp and i + 2 < len(lineas) and re.search(r'^(Cantidad|数量)\s*:\s*(\d+)', lineas[i + 2], re.IGNORECASE):
                nombre = l
                precio = lineas[i + 1].replace('ARS ', '$').strip()
                cant = re.search(r'(\d+)', lineas[i + 2]).group(1)
                items.append((cant, nombre, precio))
                i += 3
                continue

            # Caso 2: Formato manual (ej: "1x All fresh" + precio opcional en la línea siguiente)
            if not es_wpp:
                m_manual = re.match(r'^(\d+)\s*[xX]\s+(.+)$', l)
                if m_manual:
                    cant = m_manual.group(1)
                    nombre = m_manual.group(2).strip()
                    precio = ""
                    if i + 1 < len(lineas) and re.match(r'^(\$|ARS\s*)?[\d.,]+$', lineas[i + 1], re.IGNORECASE):
                        precio = lineas[i + 1].replace('ARS ', '$').strip()
                        i += 1
                    items.append((cant, nombre, precio))
                    i += 1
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

    def generar_bytes_escpos(self, contenido_texto):
        """Renderiza todo el ticket (logo + texto) como imagen con Pillow, con estirado vertical para imitar la fuente térmica."""
        ANCHO_TICKET = 384
        MARGEN_X = 12

        font_normal = self.cargar_fuente(22, bold=False)
        font_bold = self.cargar_fuente(22, bold=True)
        font_pie = self.cargar_fuente(20, bold=False)

        # Tuplas: (tipo, texto, fuente, alineacion, escala_y)
        lineas_dibujo = []
        pedido = self.parsear_pedido_wpp(contenido_texto)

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
                # Doble alto puro en el TOTAL (escala_y = 2.0)
                lineas_dibujo.append(("txt", f"TOTAL: {limpiar_ascii(pedido['total_monto'])}", font_normal, "L", 2.0))
            lineas_dibujo.append(("sep", "", font_normal, "L", 1.0))
        else:
            for linea in contenido_texto.split('\n'):
                lineas_dibujo.append(("txt", limpiar_ascii(linea), font_normal, "L", 1.25))
            lineas_dibujo.append(("sep", "", font_normal, "L", 1.0))

        lineas_dibujo.append(("txt", "Gracias por elegirnos! :)", font_pie, "C", 1.25))

        # Calcular alto del logo si existe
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

        # Calcular alto total del lienzo
        alto_total = 16
        if logo_img:
            alto_total += logo_img.height + 16
        for tipo, _, font, _, escala_y in lineas_dibujo:
            if tipo == "sep":
                alto_total += 24
            else:
                alto_total += int((font.size + 6) * escala_y) + 4
        alto_total += 20

        # Crear imagen blanca y dibujar
        canvas = Image.new("L", (ANCHO_TICKET, alto_total), 255)
        draw = ImageDraw.Draw(canvas)
        y = 10

        if logo_img:
            x_logo = (ANCHO_TICKET - logo_img.width) // 2
            canvas.paste(logo_img, (x_logo, y))
            y += logo_img.height + 16

        for tipo, texto, font, align, escala_y in lineas_dibujo:
            if tipo == "sep":
                # Línea punteada limpia y espaciada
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

        # Convertir el lienzo completo a ESC/POS en negro puro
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
        buffer.extend(b'\x1b\x40')  # Reset
        buffer.extend(b'\x1b\x61\x01')  # Centrado
        buffer.extend(b'\x1d\x76\x30\x00' + bytes([xL, xH, yL, yH]) + bytes(raster))
        buffer.extend(b'\n\n\n\x1b\x64\x01')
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
