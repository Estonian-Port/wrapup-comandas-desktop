import re
import unicodedata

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

    if ',' in limpio and '.' in limpio:
        if limpio.rfind('.') > limpio.rfind(','):
            limpio = limpio.replace(',', '')
        else:
            limpio = limpio.replace('.', '').replace(',', '.')
    elif '.' in limpio:
        partes = limpio.split('.')
        if len(partes) > 2 or (len(partes) == 2 and len(partes[-1]) == 3):
            limpio = limpio.replace('.', '')
    elif ',' in limpio:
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
