"""Explicitly disable the current Codex agents switch; retain all existing guards."""
import copy
from common import put,module
from pathlib import Path
from s1_subscription_transport import OfficialCodex

ORIGINAL_RPC=OfficialCodex.rpc

def rpc(self,method,params,private=False):
 if method in ('thread/start','thread/resume'):
  params=copy.deepcopy(params)
  cfg=params.setdefault('config',{})
  cfg.setdefault('agents',{})['enabled']=False
  cfg.setdefault('features',{})['multi_agent_v2']=False
  cfg['features']['multi_agent']=False
 result=ORIGINAL_RPC(self,method,params,private)
 if method in ('thread/start','thread/resume'):
  put(self.output/'AGENTS_DISABLED_RECEIPT.json',{'requested_agents_enabled':False,'multiAgentMode':result.get('multiAgentMode'),'thread_id':result['thread']['id']})
  # multiAgentMode is an instruction policy, not an enabled switch (no disabled enum).
  cfg=ORIGINAL_RPC(self,'config/read',{'includeLayers':False,'cwd':str(self.cwd)})['config']
  effective={'agents':cfg.get('agents'),'features':{k:cfg.get('features',{}).get(k) for k in ('multi_agent','multi_agent_v2','multi_agent_v2_dynamic_tools')}}
  put(self.output/'EFFECTIVE_AGENT_CONFIG.json',effective)
  assert effective['agents']['enabled'] is False,'ISOLATION process agents switch not disabled'
  assert all(v is False for v in effective['features'].values()),'ISOLATION process feature switch'
 return result

def install():
 OfficialCodex.__init__=module('isolated_subscription_init',Path(__file__).with_name('subscription_isolated.py')).OfficialCodex.__init__
 OfficialCodex.rpc=rpc
