"""Contracts for the current single-page local Power BI project."""
import ast
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DASH=ROOT/"dashboards/powerbi"
class PowerBIDomainContracts(unittest.TestCase):
 def test_exporter_has_nine_dataset_contracts(self):
  tree=ast.parse((DASH/'Update_DataNexus_Unified.py').read_text())
  ids=[c.args[0].value for c in ast.walk(tree) if isinstance(c,ast.Call) and isinstance(c.func,ast.Name) and c.func.id=='meta']
  self.assertEqual(len(ids),9)
  self.assertEqual(set(ids),{'taxi','mta','aviation','weather','coastal','river','seismic','energy','property'})
 def test_domain_model_imports_actual_local_inventory(self):
  for table,key in [('Datasets','datasets'),('Daily','daily')]:
   content=(DASH/f'DataNexus_Unified.SemanticModel/definition/tables/{table}.tmdl').read_text()
   self.assertIn(f'Snapshot[{key}]',content)
   self.assertIn('File.Contents(PowerBIDataRoot',content)
   self.assertIn('DataNexus_Unified_Data.json',content)
   self.assertNotIn('Web.Contents',content)
 def test_aviation_daily_only_uses_local_data(self):
  content=(DASH/'Update_DataNexus_Unified.py').read_text()
  self.assertIn("aviation.sqlite3')+'?mode=ro'",content)
  self.assertIn('select source_time,raw_json from events',content)
  self.assertNotIn('requests.get(',content)
 def test_model_has_new_refs(self):
  folder=DASH/'DataNexus_Unified.SemanticModel/definition'
  model=(folder/'model.tmdl').read_text()
  names=[line.removeprefix('ref table ').strip() for line in model.splitlines() if line.startswith('ref table ')]
  self.assertEqual(set(names),{'Datasets','Daily','QualityLegend'})
  for name in names:self.assertTrue((folder/f'tables/{name}.tmdl').is_file(),name)
