import importlib.util, json, sys, traceback
from pathlib import Path

here = Path(__file__).parent
sys.path.insert(0, str(here))
sys.path.insert(0, str(here.parents[1]))
binding = importlib.import_module('binding')
binding.install()
from s1_subscription_transport import OfficialCodex
out = Path(__file__).parent / 'appserver_probe'
out.mkdir(exist_ok=True)
try:
    c = OfficialCodex(out, Path.cwd())
    c.close()
    (out / 'PROBE_RESULT.json').write_text(json.dumps({'status': 'INITIALIZED_NO_THREAD_NO_TURN'}, indent=2), encoding='utf-8')
    print('INITIALIZED_NO_THREAD_NO_TURN')
except Exception as e:
    (out / 'PROBE_RESULT.json').write_text(json.dumps({'status': 'FAILED', 'type': type(e).__name__, 'message': str(e)}, indent=2), encoding='utf-8')
    traceback.print_exc()
    sys.exit(1)
