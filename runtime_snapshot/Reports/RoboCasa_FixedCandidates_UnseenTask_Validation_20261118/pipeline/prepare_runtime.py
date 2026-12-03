"""Version/prompt preparation; no model calls and no historical file edits."""
from config import *
import shutil,difflib,datetime
def main():
 selection();binding=read(H/'METHOD_BINDINGS.json')
 for p,digest in binding['files'].items():assert sha(ROOT/p)==digest,'Frozen method mismatch '+p
 assert sha(H/'SCORING_RULES_FROZEN.md')==read(H/'RULE_FREEZE.json')['rules_sha256']
 for n in ['DIRECT_PROMPT.txt','ISOLATION_POLICY.json']:
  q=H/n
  if not q.exists():shutil.copyfile(OLD/n,q)
  assert sha(q)==sha(OLD/n)
 # Original key-process semantics, no old candidates exist for new executions.
 src=ROOT/'Reports/RoboCasa_KeyProcess_Q25_Q48_20261104/REFERENCE_PROMPT.txt';original=src.read_text(encoding='utf-8')
 ref=original.replace('original evidence, old candidate reference items, and these neutral rules','original evidence and these neutral rules').replace('Old references are revisable AI candidates, NOT Gold.','No previous candidate references are supplied for this execution.')
 ref=ref.replace('Review the full old candidate list, allowing retain/simplify/merge/split/exclude with short reasons and old-ID mapping.','Build the reference directly from the allowed original evidence before any diagnosis is read. Set old_ids and old_mapping to empty lists because no previous candidates exist.')
 ref=ref.replace('task, old candidates and raw record index','task and raw record index').replace('Correct any unreliable old reference reasoning without importing a method claim.','Do not import any method claim.').replace('Include every supplied old F/S ID once in old_mapping; excluded items have new_ids empty.','No old F/S IDs are supplied; old_mapping and old_ids must be empty.')
 score_src=ROOT/'Reports/RoboCasa_V21Fixed_SixWay_20261118/SCORE_PROMPT.txt';oldscore=score_src.read_text(encoding='utf-8')
 score=oldscore.replace('six effective','four effective').replace('R01-R06','R01-R04').replace('all_six_complete_outputs_read','all_four_complete_outputs_read')
 rules=(H/'SCORING_RULES_FROZEN.md').read_text(encoding='utf-8')
 # Remove coordinator-facing heading and calibration provenance, keep frozen numbered rules verbatim.
 rulebody='\n'.join(line for line in rules.splitlines() if line[:1].isdigit())
 changes=[]
 for name,source,old,new in [('REFERENCE_PROMPT.txt',src,original,ref),('SCORE_PROMPT.txt',score_src,oldscore,score)]:
  new+='\n\nFrozen matching clarifications (apply consistently; output English):\n'+rulebody+'\n'
  p=CODE/name
  if p.exists():assert p.read_text(encoding='utf-8')==new
  else:p.write_text(new,encoding='utf-8')
  changes.append({'file':name,'source':str(source.relative_to(ROOT)),'source_sha256':sha(source),'new_sha256':sha(p),'diff':''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True)))})
 if not (CODE/'PROMPT_ADAPTATION.json').exists():put(CODE/'PROMPT_ADAPTATION.json',changes)
 print('METHODS_AND_PROMPTS_BOUND',len(binding['files']))
if __name__=='__main__':main()
