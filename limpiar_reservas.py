"""Limpia y une las 6 hojas de 'reservas al 31-12-YYYY.xlsx' en un solo CSV.

Estructura de cada hoja (verificada):
  filas 1-7 (idx 0-6): título, encabezados de grupo y fila de nombres (OPERADOR, ..., PET, GAS)
  filas 8 en adelante: datos de operador/yacimiento
  última fila: TOTAL (sumas de cada columna)
Columnas 1-5: identificación (operador, cuenca, provincia, concesión/permiso, yacimiento).
Columnas 6-29: 24 columnas de valores = 12 pares PET/GAS, en el orden de PARES.
"""

import re
from pathlib import Path

import numpy as np
import pandas as pd

CARPETA = Path(__file__).resolve().parent
SALIDA = CARPETA / "reservas_2023-2024-2025.csv"
SALIDA_DICCIONARIO = CARPETA / "diccionario_columnas.csv"

FILAS_ENCABEZADO = 7          # filas 1-7 del Excel son encabezados
ID_COLS = ["operador", "cuenca", "provincia", "concesion_o_permiso", "yacimiento"]

# 12 pares PET/GAS, en el orden de las columnas del Excel (verificado en las 6 hojas).
PARES = {
    1: "convencional | reservas comprobadas",
    2: "convencional | reservas probables",
    3: "convencional | reservas posibles",
    4: "convencional | recursos contingentes",
    5: "no convencional | reservas comprobadas",
    6: "no convencional | reservas probables",
    7: "no convencional | reservas posibles",
    8: "no convencional | recursos contingentes",
    9: "convencional + no convencional | reservas comprobadas",
    10: "convencional + no convencional | reservas probables",
    11: "convencional + no convencional | reservas posibles",
    12: "convencional + no convencional | recursos contingentes",
}
UNIDAD = {"pet": "Mm3", "gas": "MMm3"}

VALUE_COLS = []  # nombres de las 24 columnas de valores, en orden
for k in PARES:
    VALUE_COLS += [f"pet_p{k}", f"gas_p{k}"]


def limpiar_texto(v):
    if isinstance(v, str):
        v = re.sub(r"\s+", " ", v).strip()
        return v if v else None
    return v


def horizonte_de_hoja(nombre):
    n = nombre.lower()
    if "concesi" in n:
        return "fin_concesion"
    if "vida" in n:
        return "fin_vida_util"
    raise ValueError(f"No reconozco el horizonte de la hoja: {nombre!r}")


def leer_hoja(ruta, hoja, anio):
    raw = pd.read_excel(ruta, sheet_name=hoja, header=None)

    # Comprobaciones de estructura
    assert str(raw.iloc[6, 0]).strip().upper() == "OPERADOR", f"Encabezado inesperado en {ruta.name}/{hoja}"
    assert list(raw.iloc[5, 5:29]) == ["PET", "GAS"] * 12, f"Pares PET/GAS inesperados en {ruta.name}/{hoja}"

    idx_total = raw.index[raw[0].astype(str).str.strip().str.upper() == "TOTAL"]
    assert len(idx_total) == 1, f"Debe haber exactamente una fila TOTAL en {ruta.name}/{hoja}"
    idx_total = idx_total[0]

    total = raw.loc[idx_total, 5:28].astype(float).to_numpy()

    datos = raw.iloc[FILAS_ENCABEZADO:idx_total, : 5 + 24].copy()
    datos = datos.dropna(how="all")  # filas totalmente vacías
    datos.columns = ID_COLS + VALUE_COLS

    # Limpiar texto de identificación
    for c in ID_COLS:
        datos[c] = datos[c].map(limpiar_texto)
    datos = datos[datos["operador"].notna()].copy()

    # Valores a número (celdas vacías quedan NaN)
    datos[VALUE_COLS] = datos[VALUE_COLS].apply(pd.to_numeric, errors="coerce")

    # Comparar sumas con la fila TOTAL
    sumas = datos[VALUE_COLS].sum(axis=0, skipna=True).to_numpy()
    ok = np.isclose(sumas, total, rtol=1e-9, atol=1e-6)
    diferencias = [
        (VALUE_COLS[i], sumas[i], total[i]) for i in range(len(VALUE_COLS)) if not ok[i]
    ]

    datos.insert(5, "anio", anio)
    datos.insert(6, "horizonte", horizonte_de_hoja(hoja))
    return datos, diferencias, len(datos)


def main():
    archivos = sorted(CARPETA.glob("reservas al *.xlsx"))
    assert len(archivos) == 3, f"Esperaba 3 archivos, encontré {len(archivos)}"

    partes = []
    problemas = []
    for ruta in archivos:
        anio = int(re.search(r"(\d{4})", ruta.stem).group(1))
        for hoja in pd.ExcelFile(ruta).sheet_names:
            datos, diferencias, n = leer_hoja(ruta, hoja, anio)
            print(f"{ruta.name} | {hoja}: {n} filas, horizonte={horizonte_de_hoja(hoja)}")
            for col, suma, tot in diferencias:
                problemas.append(f"{anio} {horizonte_de_hoja(hoja)} {col}: suma={suma:.6f} TOTAL={tot:.6f}")
            partes.append(datos)

    df = pd.concat(partes, ignore_index=True)

    # Revisar nombres de operadores entre años y horizontes
    ops = {(a, h): set(g["operador"]) for (a, h), g in df.groupby(["anio", "horizonte"])}
    todos = set().union(*ops.values())
    print("\nOperadores distintos en total:", len(todos))
    for clave, s in ops.items():
        faltan = todos - s
        if faltan:
            print(f"  {clave} no tiene: {sorted(faltan)}")

    print("\nComparación de sumas con TOTAL:")
    if problemas:
        for p in problemas:
            print("  DIFERENCIA:", p)
    else:
        print("  OK: todas las columnas coinciden con la fila TOTAL en las 6 hojas.")

    df = df[ID_COLS + ["anio", "horizonte"] + VALUE_COLS]
    df.to_csv(SALIDA, index=False, encoding="utf-8-sig")
    print(f"\nGuardado: {SALIDA} ({len(df)} filas, {df.shape[1]} columnas)")

    dic = pd.DataFrame(
        [
            {
                "columna": f"{tipo}_p{k}",
                "par": k,
                "descripcion": desc,
                "unidad": UNIDAD[tipo],
            }
            for k, desc in PARES.items()
            for tipo in ("pet", "gas")
        ]
    )
    dic.to_csv(SALIDA_DICCIONARIO, index=False, encoding="utf-8-sig")
    print(f"Diccionario de columnas: {SALIDA_DICCIONARIO}")


if __name__ == "__main__":
    main()
