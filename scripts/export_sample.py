import csv, sqlite3
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
with sqlite3.connect(ROOT/'database/monigas.sqlite') as db:
 db.executescript((ROOT/'database/analysis.sql').read_text()); db.commit()
 cur=db.execute("SELECT operational_date,tank_id,opening_l,deliveries_l,sales_l,adjustments_l,measured_l,quality_status,theoretical_l,deviation_l,deviation_pct FROM v_daily_baseline WHERE station_id='E001' AND operational_date BETWEEN '2026-11-03' AND '2026-12-02' ORDER BY operational_date,tank_id")
 with (ROOT/'data/fixtures/excel_sample.csv').open('w',encoding='utf-8',newline='') as f:
  w=csv.writer(f); w.writerow([c[0] for c in cur.description]); w.writerows(cur)
