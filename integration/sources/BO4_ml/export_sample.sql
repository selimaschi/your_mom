-- Export de secours pour bo4_apriori.py --csv-in
-- SSMS : executer, puis clic droit sur le resultat > "Enregistrer les resultats sous" > CSV (avec en-tetes).
-- Meme requete (agregee) que celle du script ; quelques centaines de milliers de lignes au plus.
USE DW_RoadSafety;
SELECT
    LTRIM(RTRIM(d.age_band_of_driver))      AS age_band_of_driver,
    LTRIM(RTRIM(d.sex_of_driver))           AS sex_of_driver,
    LTRIM(RTRIM(v.vehicle_type))            AS vehicle_type,
    LTRIM(RTRIM(l.urban_or_rural_area))     AS urban_or_rural_area,
    t.[hour]                                AS [hour],
    LTRIM(RTRIM(m.vehicle_manoeuvre))       AS vehicle_manoeuvre,
    LTRIM(RTRIM(c.light_conditions))        AS light_conditions,
    LTRIM(RTRIM(c.weather_conditions))      AS weather_conditions,
    CASE WHEN LTRIM(RTRIM(s.severity_code)) IN ('1','2') THEN 1 ELSE 0 END AS ksi,
    SUM(CAST(f.vehicle_count AS BIGINT))    AS n
FROM dbo.Fact_Vehicle   f
JOIN dbo.Dim_Driver     d ON d.driver_key     = f.driver_key
JOIN dbo.Dim_Vehicle    v ON v.vehicle_key    = f.vehicle_key
JOIN dbo.Dim_Location   l ON l.location_key   = f.location_key
JOIN dbo.Dim_Time       t ON t.time_key       = f.time_key
JOIN dbo.Dim_Manoeuvre  m ON m.manoeuvre_key  = f.manoeuvre_key
JOIN dbo.Dim_Conditions c ON c.conditions_key = f.conditions_key
JOIN dbo.Dim_Severity   s ON s.severity_key   = f.severity_key
GROUP BY
    LTRIM(RTRIM(d.age_band_of_driver)), LTRIM(RTRIM(d.sex_of_driver)),
    LTRIM(RTRIM(v.vehicle_type)),       LTRIM(RTRIM(l.urban_or_rural_area)),
    t.[hour],                           LTRIM(RTRIM(m.vehicle_manoeuvre)),
    LTRIM(RTRIM(c.light_conditions)),   LTRIM(RTRIM(c.weather_conditions)),
    CASE WHEN LTRIM(RTRIM(s.severity_code)) IN ('1','2') THEN 1 ELSE 0 END;
