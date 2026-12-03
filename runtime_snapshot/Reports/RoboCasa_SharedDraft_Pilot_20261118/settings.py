from pathlib import Path
H=Path(__file__).resolve().parent
ROOT=H.parents[1]
SOURCE_CASES=['Q07', 'Q131', 'Q62', 'Q135']
CASES=[c+'_r'+str(r) for c in SOURCE_CASES for r in [1,2]]
MODES=['fixed','active']
def cohort(cid):
 assert cid in CASES
 return 'pilot'
def members(group):
 assert group=='pilot'
 return CASES
