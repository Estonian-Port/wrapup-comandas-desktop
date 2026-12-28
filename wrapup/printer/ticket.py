import os
import re

from PIL import Image, ImageDraw, ImageFont

from wrapup.core.parser import parsear_pedido_wpp
from wrapup.core.paths import resource_path
from wrapup.core.text import limpiar_ascii


def nombre_para_ticket(nombre):
    return re.sub(r"^\s*Wrap de\s+", "", nombre, flags=re.IGNORECASE)


def cargar_fuente(size, bold=False):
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

def generar_bytes_escpos(
    contenido_texto,
    cliente="",
    plataforma="",
    nro_pedido="",
    catalogo_productos=None
):
    """Renderiza el ticket (logo + pedido) como imagen con Pillow. No incluye cliente."""
    ANCHO_TICKET = 384
    MARGEN_X = 12

    font_normal = cargar_fuente(22, bold=False)
    font_bold = cargar_fuente(22, bold=True)
    font_pie = cargar_fuente(20, bold=False)

    lineas_dibujo = []
    pedido = parsear_pedido_wpp(contenido_texto, catalogo_productos)

    if cliente:
        lineas_dibujo.append(("txt", f"Cliente: {limpiar_ascii(cliente)}", font_bold, "L", 1.25))
    if plataforma and plataforma != "WhatsApp" and nro_pedido:
        lineas_dibujo.append(("txt", f"{limpiar_ascii(plataforma)} #{limpiar_ascii(nro_pedido)}", font_normal, "L", 1.25))

    if pedido:
        if pedido["fecha"]:
            lineas_dibujo.append(("txt", f"Fecha: {limpiar_ascii(pedido['fecha'])}", font_normal, "L", 1.25))
        if pedido["total_items"]:
            lineas_dibujo.append(("txt", f"Items: {pedido['total_items']}", font_normal, "L", 1.25))
        lineas_dibujo.append(("sep", "", font_normal, "L", 1.0))

        for cant, nombre, precio in pedido["items"]:
            nombre_ticket = nombre_para_ticket(nombre)
            lineas_dibujo.append(("txt", f"{cant}x {limpiar_ascii(nombre_ticket)}", font_bold, "L", 1.25))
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
