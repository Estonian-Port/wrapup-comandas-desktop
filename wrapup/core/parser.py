import re
from datetime import datetime

from .text import formatear_ars, parsear_monto_float
from .catalog import resolver_abreviatura

def parsear_pedido_wpp(texto, catalogo_productos=None):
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
            m_abreviado = re.match(
                r'^(\d+)\s*(?:[xX.]|\b)\s*([A-Za-z][A-Za-z.]*)'
                r'(?:\s+(ME|XL|MEDIAN[A-Z]*|GRANDE))?'
                r'(?:\s+((?:\$|ARS\s*)?[\d.,]+))?$',
                l,
                re.IGNORECASE
            )
            if m_abreviado:
                cant = m_abreviado.group(1)
                producto = resolver_abreviatura(m_abreviado.group(2), catalogo_productos)
                if producto:
                    tamano = m_abreviado.group(3)
                    nombre = producto[0] + (f" {tamano.upper()}" if tamano else "")
                    precio_linea = m_abreviado.group(4) or ""
                    if not precio_linea and i + 1 < len(lineas) and re.match(
                        r'^(\$|ARS\s*)?[\d.,]+$',
                        lineas[i + 1],
                        re.IGNORECASE
                    ):
                        precio_linea = lineas[i + 1]
                        i += 1
                    precio = ""
                    if precio_linea:
                        precio_valor = parsear_monto_float(precio_linea)
                        precio = (
                            formatear_ars(precio_valor)
                            if precio_valor > 0
                            else precio_linea.strip()
                        )
                    items.append((cant, nombre, precio))
                    i += 1
                    continue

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

    if not total_items:
        total_items = str(sum(int(cant) for cant, _, _ in items))

    if not fecha:
        fecha = datetime.now().strftime("%H:%M, %d/%m/%Y")

    return {
        "fecha": fecha,
        "total_items": total_items,
        "total_monto": total_monto,
        "items": items
    }
