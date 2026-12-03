# SPDX-License-Identifier: Apache-2.0
"""Read archived probe measurements without claiming a fresh NPZ verification."""
from pathlib import Path
import hashlib,json

SOURCES={
 'provenance/remote_export/intervention_and_scope_checks.json':'b5359d173b5d40d001fbe20aa7cbc56f8ad6a3ecdc9beaebf46d2682c980e923',
 'experiments/interventions/prompts/direct_probe_instructions.json':'7d7a684b9cf3856df69aebcb1ecf19e40cbcf433686968773db51f16e236102b'}

def classify_units(pairs,instructions):
 """Use the actual language receipt, never even/odd unit parity, for arm identity."""
 language_to_arm={}
 for row in instructions['pairs']:
  for field,arm in [('full_task','full'),('local_instruction','subtask')]:
   language=row[field]
   if language in language_to_arm and language_to_arm[language]!=arm:raise ValueError('Ambiguous instruction identity')
   language_to_arm[language]=arm
 result={}
 if len(pairs)!=4 or {r['pair'] for r in pairs}!=set(range(4)):raise ValueError('Missing or duplicate probe pair')
 for pair in pairs:
  if len(pair['languages'])!=2:raise ValueError('Expected two language receipts per pair')
  arms=[]
  for offset,language in enumerate(pair['languages']):
   if language not in language_to_arm:raise ValueError('Unrecognized language receipt; do not infer an arm')
   arm=language_to_arm[language];arms.append(arm);result[2*pair['pair']+offset]=arm
  if set(arms)!={'full','subtask'}:raise ValueError('A matched pair must contain both arms')
 return result

def completion_counts(placements,arms):
 if len(placements)!=8 or {x['unit'] for x in placements}!=set(range(8)):raise ValueError('Incomplete or duplicated placement record')
 result={a:{'episodes':0,'successes':0} for a in ['full','subtask']}
 for row in placements:
  value=row['requested_object_placement']
  if type(value) is not bool:raise ValueError('Placement must be an observed boolean')
  d=result[arms[row['unit']]];d['episodes']+=1;d['successes']+=int(value)
 return result

def load_locked_probe(root=None):
 root=Path(root or Path(__file__).resolve().parent);data={}
 for rel,expected in SOURCES.items():
  b=(root/rel).read_bytes()
  if hashlib.sha256(b).hexdigest()!=expected:raise ValueError('Archived probe source changed: '+rel)
  data[rel]=json.loads(b)
 probe=data[next(iter(SOURCES))]['probe_original_arrays']
 if probe['status']!='PASS':raise ValueError('Source is not a completed historical measurement check')
 arms=classify_units(probe['probe_pairs'],data['experiments/interventions/prompts/direct_probe_instructions.json'])
 return {'status':'LOCKED_RECORDS_ONLY','original_arrays_reverified_in_this_run':False,
         'source_hashes':SOURCES,'arm_by_unit':arms,'completion_by_arm':completion_counts(probe['placements'],arms),
         'probe_pairs':probe['probe_pairs'],'placements':probe['placements']}
