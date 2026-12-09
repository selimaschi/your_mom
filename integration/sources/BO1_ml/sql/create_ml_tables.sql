SET NOCOUNT ON;

IF OBJECT_ID('dbo.ML_BO1_Crash_Scenario', 'U') IS NOT NULL DROP TABLE dbo.ML_BO1_Crash_Scenario;
IF OBJECT_ID('dbo.ML_BO1_Network_Archetype', 'U') IS NOT NULL DROP TABLE dbo.ML_BO1_Network_Archetype;
IF OBJECT_ID('dbo.ML_BO1_Model_Summary', 'U') IS NOT NULL DROP TABLE dbo.ML_BO1_Model_Summary;

CREATE TABLE dbo.ML_BO1_Network_Archetype (
    local_authority_highway_current VARCHAR(20) NOT NULL PRIMARY KEY,
    kmeans_archetype VARCHAR(40) NOT NULL,
    cah_archetype VARCHAR(40) NOT NULL,
    network_archetype VARCHAR(40) NOT NULL,
    pc1_urban_vru_vs_rural FLOAT NOT NULL,
    pc2_night_weather FLOAT NOT NULL
);

CREATE TABLE dbo.ML_BO1_Crash_Scenario (
    collision_index VARCHAR(20) NOT NULL PRIMARY KEY,
    model_split VARCHAR(25) NOT NULL,
    kmodes_cluster INT NOT NULL,
    scenario_name VARCHAR(50) NOT NULL,
    dbscan_cluster_id INT NOT NULL,
    is_dbscan_outlier BIT NOT NULL,
    dbscan_label VARCHAR(40) NOT NULL,
    environmental_risk_score INT NOT NULL
);

CREATE TABLE dbo.ML_BO1_Model_Summary (
    track VARCHAR(60) NOT NULL,
    method VARCHAR(80) NOT NULL,
    fit_scope VARCHAR(60) NOT NULL,
    rows_or_units INT NOT NULL,
    primary_metric_name VARCHAR(40) NOT NULL,
    primary_metric_value VARCHAR(50) NOT NULL,
    bo1_finding VARCHAR(220) NOT NULL
);
