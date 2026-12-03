from pathlib import Path
H=Path(__file__).resolve().parent
ROOT=H.parents[1]
CASES=['Q62','Q131','Q135','Q94','Q07','Q97','Q28','Q123']
MODES=['fixed','active']
def cohort(cid):
 assert cid in CASES
 return 'development8'
def members(name):
 assert name=='development8'
 return CASES
