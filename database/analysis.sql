-- Educational daily baseline. Raw remains immutable. No ground truth used.
-- Aggregate each source separately before joining; never join fact tables row-for-row.
DROP VIEW IF EXISTS v_daily_inputs;
CREATE VIEW v_daily_inputs AS
WITH r AS (
 SELECT tank_id,operational_date,
 MAX(CASE WHEN reading_kind='open' THEN volume_l END) AS opening_l,
 MAX(CASE WHEN reading_kind='close' THEN volume_l END) AS measured_l,
 SUM(CASE WHEN reading_kind='open' THEN 1 ELSE 0 END) AS opening_count,
 SUM(CASE WHEN reading_kind='close' THEN 1 ELSE 0 END) AS closing_count,
 MAX(CASE WHEN reading_kind='close' THEN temperature_c END) AS temperature_c
 FROM readings GROUP BY tank_id,operational_date
), s AS (
 SELECT tank_id,operational_date,SUM(volume_l) AS sales_l,COUNT(*) AS sales_count,
 COUNT(DISTINCT source_ref) AS sales_unique,
 SUM(CASE WHEN substr(event_at,1,10)<>operational_date THEN 1 ELSE 0 END) AS date_errors,
 SUM(CASE WHEN substr(received_at,1,10)>operational_date THEN 1 ELSE 0 END) AS late_count
 FROM sales GROUP BY tank_id,operational_date
), d AS (
 SELECT tank_id,operational_date,SUM(volume_l) AS deliveries_l,COUNT(*) AS delivery_count,COUNT(DISTINCT source_ref) AS delivery_unique
 FROM deliveries GROUP BY tank_id,operational_date
), a AS (
 SELECT tank_id,operational_date,SUM(volume_l) AS adjustments_l FROM adjustments GROUP BY tank_id,operational_date
)
SELECT t.station_id,t.tank_id,t.product_id,e.operational_date,t.capacity_l,r.opening_l,coalesce(d.deliveries_l,0) AS deliveries_l,s.sales_l,coalesce(a.adjustments_l,0) AS adjustments_l,r.measured_l,r.temperature_c,
 coalesce(r.opening_count,0) AS opening_count,coalesce(r.closing_count,0) AS closing_count,coalesce(s.sales_count,0) AS sales_count,coalesce(s.sales_unique,0) AS sales_unique,coalesce(d.delivery_count,0) AS delivery_count,coalesce(d.delivery_unique,0) AS delivery_unique,coalesce(s.date_errors,0) AS date_errors,coalesce(s.late_count,0) AS late_count,e.status AS equipment_status
FROM equipment_status e JOIN equipment q USING(equipment_id) JOIN tanks t USING(tank_id)
LEFT JOIN r ON r.tank_id=t.tank_id AND r.operational_date=e.operational_date
LEFT JOIN s ON s.tank_id=t.tank_id AND s.operational_date=e.operational_date
LEFT JOIN d ON d.tank_id=t.tank_id AND d.operational_date=e.operational_date
LEFT JOIN a ON a.tank_id=t.tank_id AND a.operational_date=e.operational_date;
DROP VIEW IF EXISTS v_daily_baseline;
CREATE VIEW v_daily_baseline AS
WITH q AS (
 SELECT *,CASE WHEN opening_count<>1 OR closing_count<>1 OR sales_count<>6 OR sales_unique<>6 OR delivery_count<>delivery_unique OR date_errors>0 OR equipment_status<>'online' OR opening_l NOT BETWEEN 0 AND capacity_l OR measured_l NOT BETWEEN 0 AND capacity_l THEN 'REVIEW_DATA' ELSE 'VALID_INPUT' END AS quality_status
 FROM v_daily_inputs
), calc AS (
 SELECT *,CASE WHEN quality_status='VALID_INPUT' THEN opening_l+deliveries_l-sales_l+adjustments_l END AS theoretical_l FROM q
)
SELECT *,CASE WHEN theoretical_l IS NOT NULL THEN measured_l-theoretical_l END AS deviation_l,
 CASE WHEN theoretical_l>0 THEN 100.0*(measured_l-theoretical_l)/theoretical_l END AS deviation_pct
FROM calc;
