#!/usr/bin/env python3
"""Deterministic synthetic fuel inventory generator. Python 3.10+, standard library only."""
import argparse, csv, datetime as dt, json, math, random, sqlite3, hashlib
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
# All volumes integer litres, timestamps UTC, dates operational UTC.
SCHEMA={
'customers': 'customer_id TEXT PRIMARY KEY,name TEXT,segment TEXT',
'providers':'provider_id TEXT PRIMARY KEY,name TEXT,specialty TEXT',
'stations':'station_id TEXT PRIMARY KEY,customer_id TEXT REFERENCES customers,provider_id TEXT REFERENCES providers,name TEXT,region TEXT,station_type TEXT',
'products':'product_id TEXT PRIMARY KEY,name TEXT',
 'tanks':'tank_id TEXT PRIMARY KEY,station_id TEXT REFERENCES stations,product_id TEXT REFERENCES products,capacity_l INTEGER,nominal_sales_l_day INTEGER',
'equipment':'equipment_id TEXT PRIMARY KEY,station_id TEXT REFERENCES stations,tank_id TEXT REFERENCES tanks,equipment_type TEXT',
'sales':'record_id TEXT PRIMARY KEY,source_ref TEXT,tank_id TEXT REFERENCES tanks,operational_date TEXT,event_at TEXT,received_at TEXT,volume_l INTEGER,transaction_count INTEGER',
'deliveries':'record_id TEXT PRIMARY KEY,source_ref TEXT,tank_id TEXT REFERENCES tanks,operational_date TEXT,event_at TEXT,received_at TEXT,volume_l INTEGER',
'adjustments':'record_id TEXT PRIMARY KEY,tank_id TEXT REFERENCES tanks,operational_date TEXT,event_at TEXT,volume_l INTEGER,reason TEXT',
'readings':'record_id TEXT PRIMARY KEY,source_ref TEXT,tank_id TEXT REFERENCES tanks,operational_date TEXT,measured_at TEXT,received_at TEXT,reading_kind TEXT,volume_l INTEGER,temperature_c REAL',
'equipment_status':'status_id TEXT PRIMARY KEY,equipment_id TEXT REFERENCES equipment,operational_date TEXT,observed_at TEXT,status TEXT,latency_ms INTEGER,battery_pct INTEGER',
'work_orders':'order_id TEXT PRIMARY KEY,equipment_id TEXT REFERENCES equipment,opened_at TEXT,closed_at TEXT,description TEXT,status TEXT',
}
KINDS={'physical_loss_gradual':12,'physical_loss_step':1,'missing_delivery':1,'duplicate_delivery':1,'wrong_delivery_volume':1,'duplicate_sale':1,'missing_sale':1,'late_sale':1,'wrong_sale_date':1,'missing_close':3,'duplicate_close':2,'frozen_sensor':5,'out_of_range':1,'sensor_bias':7,'temperature_bias':5,'communications_failure':3,'pending_adjustment':2,'intermittent_bias':8}
REGIONS=['Madrid','Castilla-La Mancha','Castilla y León','Aragón','Andalucía','Comunitat Valenciana','Galicia','Cataluña']
class Sink:
 def __init__(self,root):
  self.root=root; self.db=sqlite3.connect(root/'database/monigas.sqlite'); self.db.execute('PRAGMA foreign_keys=ON'); self.db.execute('PRAGMA journal_mode=OFF'); self.db.execute('PRAGMA synchronous=OFF'); self.handles={}; self.writers={}; self.buffers={}; self.count=Counter()
  for name,ddl in SCHEMA.items():
   self.db.execute(f'DROP TABLE IF EXISTS {name}') if False else None
   self.db.execute(f'CREATE TABLE {name} ({ddl})'); f=(root/'data/raw'/f'{name}.csv').open('w',newline='',encoding='utf-8'); self.handles[name]=f; w=csv.writer(f); w.writerow([x.split()[0] for x in ddl.split(',')]); self.writers[name]=w; self.buffers[name]=[]
 def add(self,name,row):
  self.writers[name].writerow(row); b=self.buffers[name]; b.append(row); self.count[name]+=1
  if len(b)>=5000:self.flush(name)
 def flush(self,name):
  b=self.buffers[name]
  if b:self.db.executemany(f'INSERT INTO {name} VALUES ({",".join("?" for _ in b[0])})',b); b.clear()
 def close(self):
  for n in SCHEMA:self.flush(n); self.handles[n].close()
  for t in ('sales','deliveries','adjustments','readings'):
   self.db.execute(f'CREATE INDEX idx_{t}_tank_date ON {t}(tank_id,operational_date)')
  self.db.execute('CREATE INDEX idx_status_equipment_date ON equipment_status(equipment_id,operational_date)')
  self.db.commit(); assert self.db.execute('PRAGMA foreign_key_check').fetchone() is None; self.db.close()
def iso(d,h):return f'{d.isoformat()}T{h}:00Z'
def generate(root,stations=48,days=730,seed=20261202):
 if stations<1 or days<1:raise ValueError('positive stations and days required')
 for d in ('database','data/raw','data/ground-truth'): (root/d).mkdir(parents=True,exist_ok=True)
 (root/'database/monigas.sqlite').unlink(missing_ok=True)
 rng=random.Random(seed); start=dt.date(2024,12,3); sink=Sink(root); add=sink.add
 for i in range(1,13):add('customers',(f'C{i:03}',f'Operador ficticio {i:02}','red' if i%2 else 'independiente'))
 for i in range(1,9):add('providers',(f'M{i:03}',f'Mantenimiento ficticio {i:02}','instrumentación y comunicaciones'))
 for p,n in [('G95','Gasolina 95'),('G98','Gasolina 98'),('DIE','Gasóleo A')]:add('products',(p,n))
 tanks=[]
 for i in range(1,stations+1):
  s=f'E{i:03}'; typ=['urbana','carretera','mixta'][i%3]; add('stations',(s,f'C{(i-1)%12+1:03}',f'M{(i-1)%8+1:03}',f'Estación ficticia {i:03}',REGIONS[(i-1)%8],typ)); add('equipment',(s+'-GW',s,None,'gateway'))
  for j,p in enumerate(['G95','G98','DIE','DIE'] if i%3==0 else ['G95','G98','DIE','G95'],1):
   t=f'{s}-T{j}'; cap=rng.choice([20000,25000,30000,40000,50000]); base=int(rng.uniform(800,3200)*(0.55 if p=='G98' else 1)); tanks.append((t,s,cap,base)); add('tanks',(t,s,p,cap,base)); add('equipment',(t+'-ATG',s,t,'sonda ATG simulada'))
 # Flush dimensions so foreign keys are available.
 for n in SCHEMA:sink.flush(n)
 with (root/'data/ground-truth/events.csv').open('w',newline='',encoding='utf-8') as ef,(root/'data/ground-truth/physical_daily.csv').open('w',newline='',encoding='utf-8') as pf:
  ew=csv.writer(ef); pw=csv.writer(pf); ew.writerow(['scenario_id','tank_id','kind','start_date','end_date','expected_effect']); pw.writerow(['tank_id','operational_date','opening_l','delivered_l','sold_l','adjustment_l','loss_l','closing_l','scenario_id'])
  event_count=0; type_counts=Counter(); order_n=0
  for ix,(t,s,cap,base) in enumerate(tanks):
   schedule={}; slot=0
   # 3 non-overlapping events per tank, on separate periods, 25% of tanks clean.
   if days>=60 and ix%4!=3:
    for k in range(3):
     lo=10+k*(days-20)//3; hi=min(days-14,lo+max(0,(days-20)//3-14)); offset=rng.randint(lo,max(lo,hi)); kind=list(KINDS)[(event_count)%len(KINDS)]; dur=KINDS[kind]; end=min(days-1,offset+dur-1); event_count+=1; sid=f'X{event_count:05}'; type_counts[kind]+=1
     for day in range(offset,end+1):schedule[day]=(kind,sid)
     ew.writerow([sid,t,kind,(start+dt.timedelta(days=offset)).isoformat(),(start+dt.timedelta(days=end)).isoformat(),'physical loss' if kind.startswith('physical_loss') else 'observed data or equipment distortion'])
     if kind in ('communications_failure','frozen_sensor','sensor_bias'):
      order_n+=1; add('work_orders',(f'WO{order_n:05}',t+'-ATG',iso(start+dt.timedelta(days=offset+1),'09:00'),iso(start+dt.timedelta(days=end+1),'16:00') if end+1<days else None,'Revisión programada de equipo','closed' if end+1<days else 'open'))
   stock=int(cap*rng.uniform(.45,.75)); last_close=stock; frozen=None
   for di in range(days):
    d=start+dt.timedelta(days=di); ds=d.isoformat(); key=f'{t}-{ds}'; kind,sid=schedule.get(di,('','')); opening=stock
    temp=round(17+8*math.sin(2*math.pi*(d.timetuple().tm_yday-105)/365)+rng.gauss(0,1.3),1)
    expected=int(base*(.88 if d.weekday()>=5 else 1.05)*(1+.12*math.sin(2*math.pi*di/365))*rng.uniform(.8,1.2)); expected=max(60,expected)
    delivered=0; sold=0; adj=0; loss=0
    def read(tag,clock,vol):
     nonlocal last_close,frozen
     if kind=='communications_failure' or (tag=='close' and kind=='missing_close'):return
     observed=max(0,min(cap,vol+rng.randint(-8,8)))
     if kind=='sensor_bias':observed+=95
     if kind=='intermittent_bias' and di%2==0:observed+=160
     if kind=='temperature_bias':observed+=int(vol*.0012*(temp-15))
     if kind=='frozen_sensor':
      if frozen is None:frozen=last_close
      observed=frozen
     else:frozen=None
     if tag=='close' and kind=='out_of_range':observed=cap+500
     ref=key+'-'+tag; row=(ref+'-1',ref,t,ds,iso(d,clock),iso(d,clock),tag,observed,temp); add('readings',row)
     if tag=='close':
      last_close=observed
      if kind=='duplicate_close':add('readings',(ref+'-2',*row[1:]))
    read('open','00:00',stock)
    for b,(hour,rhour) in enumerate([('02:00','03:00'),('06:00','07:00'),('10:00','11:00'),('14:00','15:00'),('18:00','19:00'),('22:00','23:59')]):
     if b==2 and (stock<cap*.40 or kind in ('missing_delivery','duplicate_delivery','wrong_delivery_volume')):
      delivered=max(0,int(cap*.82)-stock); stock+=delivered
      if delivered and kind!='missing_delivery':
       ref=key+'-D'; amount=delivered+300 if kind=='wrong_delivery_volume' else delivered; row=(ref+'-1',ref,t,ds,iso(d,'09:00'),iso(d,'09:00'),amount); add('deliveries',row)
       if kind=='duplicate_delivery':add('deliveries',(ref+'-2',*row[1:]))
     if b==4 and (kind=='pending_adjustment' or rng.random()<.008):
      adj=min(cap-stock, max(-stock,-40 if kind=='pending_adjustment' else rng.choice([-15,15,25]))); stock+=adj
      if kind!='pending_adjustment':add('adjustments',(key+'-A',t,ds,iso(d,'17:00'),adj,'ajuste físico simulado documentado'))
     if b==5 and kind.startswith('physical_loss'):
      loss=min(stock, 20 if kind=='physical_loss_gradual' else 450); stock-=loss
     amount=min(stock,max(1,int(expected*[.08,.12,.19,.23,.25,.13][b]*rng.uniform(.9,1.1)))); stock-=amount; sold+=amount
     if not (b==3 and kind=='missing_sale'):
      ref=key+f'-S{b}'; when=iso(d,hour); received=iso(d+dt.timedelta(days=1),hour) if b==3 and kind=='late_sale' else when; od=(d+dt.timedelta(days=1)).isoformat() if b==3 and kind=='wrong_sale_date' else ds; row=(ref+'-1',ref,t,od,when,received,amount,max(1,round(amount/35))); add('sales',row)
      if b==3 and kind=='duplicate_sale':add('sales',(ref+'-2',*row[1:]))
     read('close' if b==5 else f'interval_{b+1}',rhour,stock)
    status='offline' if kind=='communications_failure' else 'stale' if kind=='frozen_sensor' else 'online'; add('equipment_status',(key+'-ATG',t+'-ATG',ds,iso(d,'23:59'),status,None if status=='offline' else rng.randint(25,240),rng.randint(55,100)))
    assert 0<=stock<=cap and stock==opening+delivered-sold+adj-loss
    pw.writerow([t,ds,opening,delivered,sold,adj,loss,stock,sid])
  for i in range(1,stations+1):
   s=f'E{i:03}'
   for di in range(days):
    d=start+dt.timedelta(days=di); status='offline' if rng.random()<.002 else 'online'; add('equipment_status',(s+'-GW-'+d.isoformat(),s+'-GW',d.isoformat(),iso(d,'23:59'),status,None if status=='offline' else rng.randint(15,170),None))
 sink.close()
 manifest={'dataset_version':'1.0.0','seed':seed,'synthetic':True,'timezone':'UTC','start_date':start.isoformat(),'end_date':(start+dt.timedelta(days=days-1)).isoformat(),'stations':stations,'tanks':len(tanks),'days':days,'operational_rows':sum(sink.count.values()),'rows_by_table':dict(sink.count),'truth_rows':{'events':event_count,'physical_daily':len(tanks)*days},'scenarios_by_kind':dict(type_counts)}
 (root/'data/manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n',encoding='utf-8'); print(json.dumps(manifest,ensure_ascii=False))
if __name__=='__main__':
 p=argparse.ArgumentParser(); p.add_argument('--root',type=Path,default=ROOT); p.add_argument('--stations',type=int,default=48); p.add_argument('--days',type=int,default=730); p.add_argument('--seed',type=int,default=20261202); a=p.parse_args(); generate(a.root,a.stations,a.days,a.seed)
