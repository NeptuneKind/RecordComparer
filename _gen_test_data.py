"""Genera archivos de prueba realistas con formato ONT Tester."""
import random
import string
from datetime import datetime, timedelta

import pandas as pd

random.seed(42)

# ── Modelos y sus atributos ────────────────────────────────────────────────────

MODELS = [
    "HG8145V5",
    "HG6145F",
    "F670L",
    "HG8145X6",
    "EG8145V5",
    "HG8321R",
    "F601",
    "HG8145W5",
    "F660",
]

_SN_PREFIX = {
    "HG8145V5": "FHTT",
    "HG6145F":  "FHTB",
    "F670L":    "ZTEG",
    "HG8145X6": "FHTX",
    "EG8145V5": "FHTE",
    "HG8321R":  "FHTR",
    "F601":     "ZTEF",
    "HG8145W5": "FHTW",
    "F660":     "ZTEY",
}

_SFTVER = {
    "HG8145V5": ["V5R019C00SPC010", "V5R019C00SPC020", "V5R020C00SPC030"],
    "HG6145F":  ["V3R017C00SPC010", "V3R017C00SPC020"],
    "F670L":    ["V9.0.20P2N2",     "V9.0.20P3N1"],
    "HG8145X6": ["V6R019C00SPC010", "V6R020C00SPC020"],
    "EG8145V5": ["V5R019C10SPC010", "V5R019C10SPC020"],
    "HG8321R":  ["V3R013C00SPC010"],
    "F601":     ["V8.0.10P1N6",     "V8.0.10P2N1"],
    "HG8145W5": ["V5R019C00SPC015", "V5R019C00SPC025"],
    "F660":     ["V9.0.10P3N2",     "V9.0.10P4N1"],
}

# ── Helpers de generación ──────────────────────────────────────────────────────

def _hex(n: int) -> str:
    return "".join(random.choices("0123456789ABCDEF", k=n))

def _sn(modelo: str) -> str:
    return _SN_PREFIX[modelo] + _hex(8)

def _mac() -> str:
    return ":".join(_hex(2) for _ in range(6))

def _ssid_base(sn: str) -> str:
    return "ONT_" + sn[-6:]

def _pass() -> str:
    chars = string.ascii_letters + string.digits
    return "".join(random.choices(chars, k=random.randint(8, 12)))

def _test_result(pass_prob: float) -> str:
    r = random.random()
    if r < pass_prob:
        return "PASS"
    elif r < pass_prob + 0.06:
        return "FAIL"
    else:
        return "SIN PRUEBA"

def _date(base: datetime, spread_days: int) -> str:
    delta = timedelta(
        days=random.randint(0, spread_days),
        hours=random.randint(7, 18),
        minutes=random.randint(0, 59),
        seconds=random.randint(0, 59),
    )
    return (base + delta).strftime("%Y-%m-%d %H:%M:%S")

# ── Pool de dispositivos únicos ────────────────────────────────────────────────

def make_device_pool(n: int) -> list[dict]:
    pool = []
    for _ in range(n):
        modelo = random.choice(MODELS)
        sn     = _sn(modelo)
        mac    = _mac()
        ssid   = _ssid_base(sn)
        pool.append({
            "modelo":   modelo,
            "sn":       sn,
            "mac":      mac,
            "sftver":   random.choice(_SFTVER[modelo]),
            "wifi24":   ssid,
            "wifi5":    ssid + "_5G",
            "passwifi": _pass(),
        })
    return pool

# ── Constructores de registros por tipo ───────────────────────────────────────

def make_testeo(dev: dict, fecha: str, pass_prob: float = 0.90) -> dict:
    tests = {k: _test_result(pass_prob) for k in ("ping", "reset", "usb", "tx", "rx", "w24", "w5", "sftu")}
    valido = "1" if all(v == "PASS" for v in tests.values()) else "0"
    return {"tipo": "TESTEO", "fecha_test": fecha, **dev, **tests, "valido": valido}

def make_retest(dev: dict, fecha: str, pass_prob: float = 0.93) -> dict:
    tests = {k: _test_result(pass_prob) for k in ("ping", "reset", "usb", "tx", "rx", "w24", "w5", "sftu")}
    valido = "1" if all(v == "PASS" for v in tests.values()) else "0"
    return {"tipo": "RETEST", "fecha_test": fecha, **dev, **tests, "valido": valido}

def make_etiqueta(dev: dict, fecha: str) -> dict:
    # En etiqueta solo se validan datos del label — pruebas de conectividad no aplican
    return {
        "tipo": "ETIQUETA", "fecha_test": fecha, **dev,
        "ping": "SIN PRUEBA", "reset": "SIN PRUEBA", "usb": "SIN PRUEBA",
        "tx": "SIN PRUEBA", "rx": "SIN PRUEBA",
        "w24": "PASS", "w5": "PASS", "sftu": "SIN PRUEBA",
        "valido": "1",
    }

# ── Simulador de flujo por dispositivo ────────────────────────────────────────

BASE_DATE   = datetime(2025, 2, 1)
SPREAD_DAYS = 90

def simulate_device(dev: dict) -> list[dict]:
    """
    Simula el flujo real: TESTEO → (RETEST?) → (ETIQUETA?).
    Algunos dispositivos pasan por la misma etapa varias veces.
    """
    records = []

    # TESTEO inicial (siempre hay al menos uno)
    n_testeos = random.choices([1, 2, 3], weights=[75, 20, 5])[0]
    fecha_base = _date(BASE_DATE, SPREAD_DAYS)
    for i in range(n_testeos):
        pp = 0.88 if i == 0 else 0.75  # primer testeo más probable de pasar
        fecha = _date(BASE_DATE + timedelta(days=i), SPREAD_DAYS)
        records.append(make_testeo(dev, fecha, pass_prob=pp))

    last_valido = records[-1]["valido"]

    # RETEST: obligatorio si el último TESTEO fue inválido, opcional si fue válido
    do_retest = (last_valido == "0") or (random.random() < 0.30)
    if do_retest:
        n_retests = random.choices([1, 2], weights=[80, 20])[0]
        for i in range(n_retests):
            fecha = _date(BASE_DATE + timedelta(days=n_testeos + i), SPREAD_DAYS)
            records.append(make_retest(dev, fecha, pass_prob=0.92))

        last_valido = records[-1]["valido"]

    # ETIQUETA: solo si el último registro es válido y hay probabilidad de continuar
    if last_valido == "1" and random.random() < 0.70:
        offset = len(records)
        fecha  = _date(BASE_DATE + timedelta(days=offset), SPREAD_DAYS)
        records.append(make_etiqueta(dev, fecha))

    return records

# ── Generador principal ────────────────────────────────────────────────────────

COLUMNS = [
    "tipo", "fecha_test", "modelo", "sn", "mac", "sftver",
    "wifi24", "wifi5", "passwifi",
    "ping", "reset", "usb", "tx", "rx", "w24", "w5", "sftu",
    "valido",
]

def generate(target_rows: int) -> pd.DataFrame:
    # Estimar pool: cada dispositivo genera ~2.5 registros en promedio
    pool_size = int(target_rows / 2.5) + 200
    pool      = make_device_pool(pool_size)

    rows: list[dict] = []
    random.shuffle(pool)

    for dev in pool:
        rows.extend(simulate_device(dev))
        if len(rows) >= target_rows:
            break

    # Ajustar al tamaño exacto
    rows = rows[:target_rows]
    random.shuffle(rows)

    df = pd.DataFrame(rows, columns=COLUMNS)
    return df

# ── Main ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    out_dir = r"C:\Users\PAULUR~1\Downloads"

    print("Generando archivo 10k...")
    df10 = generate(10_000)
    path10 = out_dir + r"\test_data_10k.csv"
    df10.to_csv(path10, index=False, encoding="utf-8")
    print(f"  OK {path10}  ({len(df10):,} filas)")

    print("Generando archivo 15k...")
    df15 = generate(15_000)
    path15 = out_dir + r"\test_data_15k.csv"
    df15.to_csv(path15, index=False, encoding="utf-8")
    print(f"  OK {path15}  ({len(df15):,} filas)")

    # Verificación rápida
    for label, df in [("10k", df10), ("15k", df15)]:
        tipos = df["tipo"].value_counts().to_dict()
        modelos_n = df["modelo"].nunique()
        sn_multi  = (df.groupby("sn").size() > 1).sum()
        print(f"\n[{label}] tipos={tipos} | modelos={modelos_n} | SN con >1 registro={sn_multi:,}")
