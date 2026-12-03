import csv, sys, unittest, math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from analytics.reconcile import reconcile
class ReferenceTests(unittest.TestCase):
 def test_fixtures(self):
  with (ROOT/'data/fixtures/reconciliation_cases.csv').open(encoding='utf-8') as f:
   for r in csv.DictReader(f):
    with self.subTest(case=r['case_id']):
     num=lambda k:float(r[k]) if r[k] else None
     actual=reconcile(*(num(k) for k in ['opening_l','deliveries_l','sales_l','adjustments_l','measured_l']),quality=r['quality_status'])
     expected=[num(k) for k in ['expected_theoretical_l','expected_deviation_l','expected_deviation_pct']]
     for a,e in zip(actual,expected):
      if e is None:self.assertIsNone(a)
      else:self.assertTrue(math.isclose(a,e,abs_tol=1e-10))
 def test_missing_data(self):self.assertEqual(reconcile(None,0,5,0,1),(None,None,None))
if __name__=='__main__':unittest.main()
