import re


PRODUCTOS = [
    ("Carne Suave", "CS", "#B71C1C"),
    ("Carne Picante", "CP", "#D32F2F"),
    ("Pollo Suave", "PS", "#F9A825"),
    ("Pollo Mostaza", "PM", "#FBC02D"),
    ("Soja", "S", "#1A1A1A"),
    ("Cerdo BBQ", "CB", "#FB8C00"),
    ("Tofu", "T", "#42A5F5"),
    ("Vegetales", "V", "#2E7D32"),
    ("Fresh Vegetariano", "FV", "#66BB6A"),
    ("Fresh Vegano", "FG", "#43A047"),
    ("Fresh Original Pollo", "FP", "#8E24AA"),
]

ABREV_TO_PRODUCTO = {abreviatura: (nombre, color) for nombre, abreviatura, color in PRODUCTOS}


def resolver_abreviatura(valor, catalogo=None):
    """Convierte abreviaturas manuales como CS, C.S. o cps a un producto conocido."""
    clave = valor.upper().replace(".", "").replace("-", "").strip()
    if catalogo is None:
        return ABREV_TO_PRODUCTO.get(clave)
    for nombre, abreviatura, color in catalogo:
        if clave == abreviatura.upper().replace(".", "").replace("-", "").strip():
            return nombre, color
    return None


def separar_tamano(nombre):
    match = re.match(r"^(.*?)\s+(ME|XL|MEDIANA|GRANDE)$", nombre.strip(), re.IGNORECASE)
    if not match:
        return nombre.strip(), ""
    return match.group(1).strip(), match.group(2).upper()
