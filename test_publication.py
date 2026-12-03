# SPDX-License-Identifier: Apache-2.0
"""Targeted offline regression tests; never dispatch a model or robot."""
import ast,copy,json,unittest
from pathlib import Path
from unittest.mock import patch
from locked_probe import load_locked_probe,classify_units,completion_counts
ROOT=Path(__file__).resolve().parent

class PublicationTests(unittest.TestCase):
 def test_locked_probe_and_reversed_pair_order(self):
  locked=load_locked_probe(ROOT)
  self.assertEqual(locked['arm_by_unit'],{0:'full',1:'subtask',2:'subtask',3:'full',4:'subtask',5:'full',6:'full',7:'subtask'})
  self.assertEqual(locked['completion_by_arm'],{'full':{'episodes':4,'successes':0},'subtask':{'episodes':4,'successes':0}})
  self.assertFalse(locked['original_arrays_reverified_in_this_run'])
  fixture=copy.deepcopy(locked['placements']);fixture[2]['requested_object_placement']=True
  counts=completion_counts(fixture,locked['arm_by_unit'])
  self.assertEqual(counts['subtask']['successes'],1);self.assertEqual(counts['full']['successes'],0)

 def test_changed_archive_rejected(self):
  with patch.object(Path,'read_bytes',return_value=b'{"altered": true}'):
   with self.assertRaisesRegex(ValueError,'source changed'):load_locked_probe(ROOT)

 def test_unknown_language_is_not_guessed(self):
  locked=load_locked_probe(ROOT);pairs=copy.deepcopy(locked['probe_pairs']);pairs[0]['languages'][0]='unrecognized language'
  instructions=json.loads((ROOT/'experiments/interventions/prompts/direct_probe_instructions.json').read_text(encoding='utf-8'))
  with self.assertRaisesRegex(ValueError,'Unrecognized language'):classify_units(pairs,instructions)

 def test_missing_placement_is_not_zero(self):
  locked=load_locked_probe(ROOT)
  with self.assertRaisesRegex(ValueError,'Incomplete'):completion_counts(locked['placements'][:-1],locked['arm_by_unit'])

 def test_publication_text_io_is_explicit_utf8(self):
  for name in ['reproduce.py','reproduce_additional.py','locked_probe.py','export_table_fragments.py']:
   for n in ast.walk(ast.parse((ROOT/name).read_text(encoding='utf-8'))):
    if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr in ['read_text','write_text']:
     self.assertTrue(any(k.arg=='encoding' and isinstance(k.value,ast.Constant) and k.value.value in {'utf-8','utf-8-sig'} for k in n.keywords),(name,n.lineno))

if __name__=='__main__':unittest.main()
