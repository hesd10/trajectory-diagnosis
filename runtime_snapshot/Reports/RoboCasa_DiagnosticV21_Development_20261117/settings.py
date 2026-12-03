from pathlib import Path
H=Path(__file__).resolve().parent
ROOT=H.parents[1]
PILOT=['Q07','Q97']
DEVELOPMENT=['Q68', 'Q62', 'Q80', 'Q05', 'Q06', 'Q57', 'Q81', 'Q65', 'Q70', 'Q94', 'Q36', 'Q21', 'Q32', 'Q28', 'Q08', 'Q148', 'Q131', 'Q135', 'Q163', 'Q123', 'Q138', 'Q18', 'Q150', 'Q132']
CASES=PILOT+DEVELOPMENT
def cohort(cid):
    assert cid in CASES
    return 'pilot' if cid in PILOT else 'development24'
def members(name):
    assert name in ['pilot','development24']
    return PILOT if name=='pilot' else DEVELOPMENT
