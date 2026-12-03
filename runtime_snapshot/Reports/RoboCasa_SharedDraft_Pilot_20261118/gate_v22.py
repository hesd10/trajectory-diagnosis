from settings import CASES
def assert_authorized(cid):
 assert cid in CASES, 'Outside fixed SharedDraft scope'
