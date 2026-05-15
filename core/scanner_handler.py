import json
import time

# Campos esperados en el payload QR del ONT Tester
QR_FIELDS = ("sn", "mac", "ssid", "ssid_5g", "password")

# Umbral en ms: si todos los caracteres llegaron más rápido que esto, es scanner
SCANNER_THRESHOLD_MS = 100


class ScanResult:
    """Resultado de procesar un input (scanner o manual)."""

    def __init__(
        self,
        raw: str,
        is_qr: bool,
        fields: dict | None = None,
        error: str | None = None,
    ):
        self.raw = raw
        self.is_qr = is_qr          # True = vino del scanner con payload JSON válido
        self.fields = fields or {}   # {'sn': ..., 'mac': ..., ...}
        self.error = error           # None si todo OK

    def __repr__(self) -> str:
        return f"ScanResult(is_qr={self.is_qr}, fields={list(self.fields)}, error={self.error!r})"


def parse_input(raw: str) -> ScanResult:
    """
    Procesa el texto recibido del campo de input.
    - Si es JSON válido con campos QR → ScanResult(is_qr=True)
    - Si es texto plano (búsqueda manual) → ScanResult(is_qr=False)
    """
    raw = raw.strip()

    if not raw:
        return ScanResult(raw, is_qr=False, error="Input vacío.")

    if raw.startswith("{"):
        return _parse_qr_json(raw)

    return ScanResult(raw, is_qr=False)


def _parse_qr_json(raw: str) -> ScanResult:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        return ScanResult(raw, is_qr=False, error=f"JSON inválido: {e}")

    if not isinstance(data, dict):
        return ScanResult(raw, is_qr=False, error="Payload QR no es un objeto JSON.")

    fields = {k: str(v).strip() for k, v in data.items() if k in QR_FIELDS and v is not None}

    missing = [f for f in QR_FIELDS if f not in fields or not fields[f]]
    if missing:
        return ScanResult(
            raw,
            is_qr=True,
            fields=fields,
            error=f"Campos ausentes o vacíos: {', '.join(missing)}",
        )

    return ScanResult(raw, is_qr=True, fields=fields)


class InputTimer:
    """
    Usado por la UI para medir si el input llegó rápido (scanner) o lento (manual).
    La UI llama start() al primer keypress y elapsed_ms() al recibir Enter.
    """

    def __init__(self):
        self._t0: float | None = None

    def start(self) -> None:
        if self._t0 is None:
            self._t0 = time.monotonic()

    def reset(self) -> None:
        self._t0 = None

    def elapsed_ms(self) -> int:
        if self._t0 is None:
            return 0
        return int((time.monotonic() - self._t0) * 1000)

    def is_scanner(self, char_count: int) -> bool:
        """
        Heurística: scanner envía N caracteres en menos de SCANNER_THRESHOLD_MS.
        JSON de ~80 chars en <100ms = scanner. Escritura humana = mucho más lento.
        """
        if char_count < 10:
            return False
        return self.elapsed_ms() < SCANNER_THRESHOLD_MS
