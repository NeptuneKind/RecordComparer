# Formato QR de etiquetas ONT Tester: sn*mac*wifi24*wifi5*passWifi
# El separador "*" también sirve como nomenclatura general para buscar varios valores a la vez.


def extract_qr_values(text: str) -> list[str] | None:
    """Detecta el separador '*' y devuelve la lista de valores no vacíos.
    Devuelve None si el texto no contiene el separador."""
    raw = text.strip()
    if "*" not in raw:
        return None
    values = [v.strip() for v in raw.split("*") if v.strip()]
    return values if values else None
