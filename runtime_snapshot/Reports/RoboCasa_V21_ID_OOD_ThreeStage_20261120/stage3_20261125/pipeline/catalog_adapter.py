"""Only external collection identity adaptation; original reader/permissions unchanged."""
from config import *
import sys
sys.path.insert(0,str(ROOT/'p1/code'))
from s1_diagnostics.core import Catalog,require
class CollectionCatalog(Catalog):
 def __init__(self,path,expected_sha256,raw_root):
  require(sha(path)==expected_sha256,'catalog_hash_mismatch');p=read(path)
  require(p['schema']=='id-ood-stage3-catalog-v1' and p['selection_sha256']==EXPECTED_SELECTION,'catalog_selection_binding')
  self.root=Path(raw_root).resolve();require(self.root==ROOT.resolve(),'raw_root_binding');self.entries={}
  selected={r['execution_id']:r for r in selection()['cases']}
  for c in p['cases']:
   r=selected[c['case_key']];require(c['cohort']=='ID_OOD_STAGE3' and c['split'] is None,'collection_cohort')
   require((c['task'],c['seed'],c['origin'],c['video_sha256'])==(r['task'],r['seed'],r['origin'],r['video_sha256']),'collection_identity_mismatch')
   require(c['identity']==f"target/{r['task']}_s{r['seed']}",'task_identity_mismatch')
   require(c['case_key'] not in self.entries,'duplicate_execution');self.entries[c['case_key']]=c
  require(set(self.entries)==set(selected),'incomplete_catalog');self.sha256=expected_sha256
