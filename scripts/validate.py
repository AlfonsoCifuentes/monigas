#!/usr/bin/env python3
import csv, json, sqlite3, hashlib
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
def run(root=ROOT):
 m=json.loads((root/'data/manifest.json').read_text()); db=sqlite3.connect(root/'database/monigas.sqlite'); checks={}
 def ck(name,ok):checks[name]=bool(ok); assert ok,name
 ck('sqlite_integrity',db.execute('PRAGMA integrity_check').fetchone()[0]=='ok')
 ck('foreign_keys',db.execute('PRAGMA foreign_key_check').fetchone() is None)
 for t,n in m['rows_by_table'].items():
  ck(t+'_sqlite_count',db.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]==n)
  with (root/'data/raw'/f'{t}.csv').open(encoding='utf-8',newline='') as f:
   rr=csv.reader(f); cols=next(rr); ck(t+'_csv_header',cols==[r[1] for r in db.execute(f'PRAGMA table_info({t})')]); ck(t+'_csv_count',sum(1 for _ in rr)==n)
 caps=dict(db.execute('SELECT tank_id,capacity_l FROM tanks')); prev={}; n=0; observed_events=set(); loss_count=0; event_dates={}; event_kinds=Counter(); continuity_ok=True; physical_ok=True
 with (root/'data/ground-truth/events.csv').open(encoding='utf-8') as f:
  for r in csv.DictReader(f):event_dates[r['scenario_id']]=r; event_kinds[r['kind']]+=1
 with (root/'data/ground-truth/physical_daily.csv').open(encoding='utf-8') as f:
  for r in csv.DictReader(f):
   t=r['tank_id']; a,b,c,d,e,g=[int(r[k]) for k in ('opening_l','delivered_l','sold_l','adjustment_l','loss_l','closing_l')]; n+=1
   physical_ok &= (a+b-c+d-e==g and 0<=g<=caps[t] and 0<=a<=caps[t] and min(b,c,e)>=0)
   continuity_ok &= t not in prev or prev[t]==a; prev[t]=g
   if r['scenario_id']:
    sid=r['scenario_id']; observed_events.add(sid); q=event_dates[sid]; physical_ok &= q['tank_id']==t and q['start_date']<=r['operational_date']<=q['end_date']
   if e:loss_count+=1; physical_ok &= bool(r['scenario_id']) and event_dates[r['scenario_id']]['kind'].startswith('physical_loss')
 ck('physical_mass_balance_and_capacity',physical_ok); ck('daily_continuity',continuity_ok); ck('truth_daily_count',n==m['truth_rows']['physical_daily']); ck('event_coverage',len(observed_events)==len(event_dates)==m['truth_rows']['events'] and dict(event_kinds)==m['scenarios_by_kind'])
 ck('intentional_duplicate_sales',db.execute('SELECT COUNT(*)-COUNT(DISTINCT source_ref) FROM sales').fetchone()[0]==event_kinds['duplicate_sale'])
 ck('intentional_duplicate_deliveries',db.execute('SELECT COUNT(*)-COUNT(DISTINCT source_ref) FROM deliveries').fetchone()[0]==event_kinds['duplicate_delivery'])
 ck('intentional_wrong_sale_dates',db.execute('SELECT COUNT(*) FROM sales WHERE substr(event_at,1,10)<>operational_date').fetchone()[0]==event_kinds['wrong_sale_date'])
 ck('intentional_late_sales',db.execute('SELECT COUNT(*) FROM sales WHERE substr(received_at,1,10)>operational_date').fetchone()[0]==event_kinds['late_sale'])
 db.executescript((root/'database/analysis.sql').read_text()); db.commit()
 ck('daily_baseline_count',db.execute('SELECT COUNT(*) FROM v_daily_baseline').fetchone()[0]==n)
 ck('no_invalid_deviation',db.execute("SELECT COUNT(*) FROM v_daily_baseline WHERE quality_status='REVIEW_DATA' AND deviation_l IS NOT NULL").fetchone()[0]==0)
 quality=dict(db.execute('SELECT quality_status,COUNT(*) FROM v_daily_baseline GROUP BY quality_status')); db.close()
 report={'status':'PASS','checks':checks,'quality_status_counts':quality,'physical_loss_days':loss_count,'notes':['Synthetic baseline only; no detection sensitivity or specificity evaluated.','CSV and SQLite counts and headers verified; not a full row-by-row equality audit.','Excel/VBA execution not tested.']}
 (root/'data/validation.json').write_text(json.dumps(report,indent=2)+'\n'); print(json.dumps(report,indent=2))
if __name__=='__main__':run()
