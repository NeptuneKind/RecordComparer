from pathlib import Path

import pandas as pd


def export_results(results: dict, path: str) -> None:
    records = results.get("results", [])
    if not records:
        raise ValueError("No hay resultados para exportar.")

    all_data_keys: list[str] = []
    seen: set[str] = set()
    for r in records:
        for k in r["data"]:
            if k not in seen:
                all_data_keys.append(k)
                seen.add(k)

    rows = []
    for r in records:
        row: dict = {
            "Archivo": r["file_name"],
            "Fila": r["row_index"] + 1,
            "Columnas coincidentes": ", ".join(r["matched_cols"]),
        }
        for k in all_data_keys:
            row[k] = r["data"].get(k, "")
        rows.append(row)

    df = pd.DataFrame(rows)
    ext = Path(path).suffix.lower()

    if ext == ".xlsx":
        with pd.ExcelWriter(path, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name="Resultados", index=False)
            files = df["Archivo"].unique()
            if len(files) > 1:
                for fname in files:
                    df[df["Archivo"] == fname].to_excel(
                        writer, sheet_name=str(fname)[:31], index=False
                    )
    elif ext == ".csv":
        df.to_csv(path, index=False, encoding="utf-8-sig")
    else:
        raise ValueError(f"Formato no soportado: {ext}")
