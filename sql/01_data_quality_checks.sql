-- 01. Data-quality checks on the RAW export (before cleaning)
-- Run: python sql/run_queries.py   (DuckDB reads the CSV files directly)

-- a) Exact duplicate rows: total rows vs distinct rows
SELECT
    COUNT(*)                                   AS total_rows,
    (SELECT COUNT(*) FROM (SELECT DISTINCT * FROM raw)) AS distinct_rows,
    COUNT(*) - (SELECT COUNT(*) FROM (SELECT DISTINCT * FROM raw)) AS duplicate_rows
FROM raw;

-- b) How many spellings does each department have?
SELECT
    UPPER(TRIM(Department))      AS department_standardised,
    COUNT(DISTINCT Department)   AS spellings,
    STRING_AGG(DISTINCT '"' || Department || '"', ', ') AS variants
FROM raw
GROUP BY 1
ORDER BY spellings DESC;

-- c) Impossible dates: departure before hire
SELECT COUNT(DISTINCT Employee_ID) AS departure_before_hire
FROM raw
WHERE Departure_Date IS NOT NULL
  AND STRPTIME(Departure_Date, '%m/%d/%Y') < STRPTIME(Hire_Date, '%m/%d/%Y');
