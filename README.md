# Reservas de petróleo y gas en Argentina, 2023 a 2025

Análisis de las reservas comprobadas, probables y posibles de hidrocarburos, con datos de la Secretaría de Energía de la Nación.

**Pregunta principal:** ¿cómo cambiaron las reservas argentinas entre 2023 y 2025, y qué peso tiene el no convencional (Vaca Muerta)?

## Fuente

- Datos de Reservas de Petróleo y Gas, Secretaría de Energía, [Datos Argentina](https://datos.gob.ar/dataset/reservas-de-petroleo-y-gas).
- Licencia: Creative Commons Attribution.
- Archivos usados: reservas al 31/12/2023, 31/12/2024 y 31/12/2025, con las hojas "fin de concesión" y "fin de vida útil".

## Estructura

```
reservas-argentina/
├── data/
│   ├── raw/          Excel originales
│   └── processed/    CSV limpio (reservas_2023_2025.csv)
├── sql/              Consultas, numeradas
├── resultados/       Resultado de cada consulta en CSV
├── capturas/         Capturas de DB Browser
├── notebooks/        Limpieza y unión en Python
└── README.md
```

## Notas sobre los datos

- **Horizonte:** `fin_concesion` o `fin_vida_util`. Filtrá siempre por uno solo; si sumás los dos, el total se duplica.
- **Columnas `pet_p1` a `pet_p12` y `gas_p1` a `gas_p12`:** son los pares de petróleo y gas de cada categoría de reserva. Según el cruce con el Excel de 2025:
  - `p1`: convencional, comprobadas.
  - `p5`: no convencional, comprobadas.
  - `p9`: total, comprobadas (convencional + no convencional).
  - `p10`: total, probables.
  - `p11`: total, posibles.
  - `p12`: recursos contingentes (por confirmar con el Excel).
- **Unidades:** petróleo en miles de m³ (Mm³) y gas en millones de m³ (MMm³), según los encabezados del Excel.

## Consultas

Tabla: `reservas_2023_2024_2025`.

### 1. Totales por año (`sql/01_totales_por_anio.sql`)

**Pregunta:** ¿cuánto petróleo y gas comprobado tiene el país cada año?

```sql
SELECT anio,
       ROUND(SUM(pet_p9), 1) AS petroleo_comprobadas,
       ROUND(SUM(gas_p9), 1) AS gas_comprobadas
FROM reservas_2023_2024_2025
WHERE horizonte = 'fin_concesion'
GROUP BY anio
ORDER BY anio;
```

**Explicación:** agrupa por año y suma las reservas comprobadas. Sirve como base para todo lo demás.

**Resultado clave:** en petróleo, las reservas pasaron de 459.035 (2023) a 601.383 (2025).

### 2. Convencional contra no convencional por año (`sql/02_convencional_vs_no_convencional.sql`)

**Pregunta:** ¿cuánto de las reservas de petróleo viene de yacimientos convencionales y cuánto de no convencionales?

```sql
SELECT anio,
       ROUND(SUM(pet_p1), 1) AS convencional,
       ROUND(SUM(pet_p5), 1) AS no_convencional
FROM reservas_2023_2024_2025
WHERE horizonte = 'fin_concesion'
GROUP BY anio
ORDER BY anio;
```

**Explicación:** separa las reservas comprobadas en convencional (`p1`) y no convencional (`p5`).

**Resultado clave:** en 2025, el no convencional llega a 407.695 frente a 193.688 del convencional.

### 3. Comparación 2023 contra 2025 por provincia (`sql/03_comparacion_provincias.sql`)

**Pregunta:** ¿qué provincias ganaron o perdieron reservas de petróleo entre 2023 y 2025?

```sql
SELECT provincia,
       ROUND(SUM(CASE WHEN anio = '2023' THEN pet_p9 ELSE 0 END), 1) AS y2023,
       ROUND(SUM(CASE WHEN anio = '2025' THEN pet_p9 ELSE 0 END), 1) AS y2025
FROM reservas_2023_2024_2025
WHERE horizonte = 'fin_concesion'
GROUP BY provincia
ORDER BY y2025 DESC;
```

**Explicación:** usa `CASE WHEN` para armar dos columnas, una por año, en la misma consulta.

**Resultado clave:** Neuquén pasa de 247.858 a 408.226.

### 4. Top 10 operadores en 2025 (`sql/04_top_operadores_2025.sql`)

**Pregunta:** ¿qué operadores concentran más reservas de petróleo?

```sql
SELECT operador,
       ROUND(SUM(pet_p9), 1) AS petroleo
FROM reservas_2023_2024_2025
WHERE horizonte = 'fin_concesion'
  AND anio = '2025'
GROUP BY operador
ORDER BY petroleo DESC
LIMIT 10;
```

**Explicación:** filtra por año, agrupa por operador y muestra los 10 primeros.

**Resultado clave:** YPF S.A. encabeza con 205.446.

### 5. Variación año a año por provincia (`sql/05_variacion_anual_provincia.sql`)

**Pregunta:** ¿en qué año y en qué provincia cambiaron más las reservas?

```sql
WITH tot AS (
    SELECT provincia, anio, SUM(pet_p9) AS pet
    FROM reservas_2023_2024_2025
    WHERE horizonte = 'fin_concesion'
    GROUP BY provincia, anio
)
SELECT provincia, anio,
       ROUND(pet, 1) AS pet,
       ROUND(pet - LAG(pet) OVER (PARTITION BY provincia ORDER BY anio), 1) AS cambio
FROM tot
ORDER BY provincia, anio;
```

**Explicación:** una CTE calcula el total por provincia y año. `LAG` trae el valor del año anterior para restarlo.

**Resultado clave:** el primer año de cada provincia no tiene cambio, porque no hay año anterior.

### 6. Yacimientos que más crecieron entre 2023 y 2025 (`sql/06_yacimientos_que_crecieron.sql`)

**Pregunta:** ¿qué yacimientos sumaron más reservas en estos dos años?

```sql
SELECT yacimiento,
       ROUND(SUM(CASE WHEN anio = '2023' THEN pet_p9 END), 1) AS y2023,
       ROUND(SUM(CASE WHEN anio = '2025' THEN pet_p9 END), 1) AS y2025
FROM reservas_2023_2024_2025
WHERE horizonte = 'fin_concesion'
GROUP BY yacimiento
HAVING y2023 > 0 AND y2025 > 0
ORDER BY (y2025 - y2023) DESC
LIMIT 10;
```

**Explicación:** `HAVING` deja solo los yacimientos con reservas en los dos años. Después ordena por la diferencia.

**Resultado clave:** BANDURRIA SUR pasa de 22.779 a 50.074.

### 7. Operadores que salieron del mapa de reservas (`sql/07_operadores_que_salieron.sql`)

**Pregunta:** ¿qué operadores tenían reservas de petróleo en 2023 y dejaron de tenerlas en 2025?

```sql
SELECT DISTINCT operador
FROM reservas_2023_2024_2025
WHERE horizonte = 'fin_concesion'
  AND anio = '2023'
  AND pet_p9 > 0
  AND operador NOT IN (
      SELECT operador
      FROM reservas_2023_2024_2025
      WHERE horizonte = 'fin_concesion'
        AND anio = '2025'
        AND pet_p9 > 0
  );
```

**Explicación:** la subconsulta arma la lista de operadores que tienen reservas en 2025. `NOT IN` deja los que están en 2023 pero no en esa lista.

**Resultado clave:** aparecen 13 operadores, varios con nombres parecidos (por ejemplo, CAPETROL ARGENTINA S.A. y CAPETROL S.A.). Conviene revisar si son el mismo operador antes de sacar conclusiones.

### 8. Peso del no convencional por año (`sql/08_pct_no_convencional.sql`)

**Pregunta:** ¿qué porcentaje de las reservas de petróleo es no convencional, y cómo evolucionó?

```sql
SELECT anio,
       ROUND(100.0 * SUM(pet_p5) / SUM(pet_p9), 1) AS pct_no_convencional
FROM reservas_2023_2024_2025
WHERE horizonte = 'fin_concesion'
GROUP BY anio
ORDER BY anio;
```

**Explicación:** divide el no convencional entre el total de comprobadas, y multiplica por 100.

**Resultado clave:** 53,4% en 2023, 61,8% en 2024 y 67,8% en 2025.

### 9. Operadores y yacimientos por cuenca en 2025 (`sql/09_cuencas_2025.sql`)

**Pregunta:** ¿cuántos operadores y yacimientos activos tiene cada cuenca?

```sql
SELECT cuenca,
       COUNT(DISTINCT operador) AS operadores,
       COUNT(DISTINCT yacimiento) AS yacimientos
FROM reservas_2023_2024_2025
WHERE horizonte = 'fin_concesion'
  AND anio = '2025'
  AND pet_p9 > 0
GROUP BY cuenca
ORDER BY operadores DESC;
```

**Explicación:** `COUNT(DISTINCT)` cuenta sin repetir. Solo entran los yacimientos con reservas mayores a cero.

**Resultado clave:** NEUQUINA tiene 29 operadores y 167 yacimientos.

### 10. Control de calidad (`sql/10_control_calidad.sql`)

**Pregunta:** ¿los datos cargaron bien y no faltan valores?

```sql
SELECT anio,
       COUNT(*) AS filas,
       SUM(CASE WHEN pet_p9 IS NULL THEN 1 ELSE 0 END) AS sin_dato
FROM reservas_2023_2024_2025
GROUP BY anio
ORDER BY anio;
```

**Explicación:** cuenta las filas por año y los valores vacíos en la columna de reservas comprobadas. Conviene correrla primero.

**Resultado clave:** 2.494 filas en 2023, 2.468 en 2024 y 2.340 en 2025, sin valores vacíos en `pet_p9`.

## Cómo reproducir

1. Cargar `data/processed/reservas_2023_2025.csv` en SQLite como tabla `reservas_2023_2024_2025`.
2. Ejecutar cada archivo de `sql/` en orden.
3. Comparar con los resultados de `resultados/`.

## Conclusiones

- Las reservas comprobadas de petróleo crecieron entre 2023 y 2025, sobre todo por el aporte del no convencional.
- Neuquén concentra la mayor parte del crecimiento.
- YPF es el operador con más reservas.

*Análisis hecho como proyecto personal. Los datos y las cifras son de la Secretaría de Energía; cualquier error de interpretación es mío.*
