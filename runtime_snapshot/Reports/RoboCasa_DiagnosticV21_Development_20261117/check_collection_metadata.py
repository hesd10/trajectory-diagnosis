"""Read-only SSH metadata availability; never imports robot runtime or reads reports."""
import subprocess,json,pathlib
H=pathlib.Path(__file__).resolve().parent
SCRIPT=r'''
import pathlib,subprocess,json,hashlib
r=pathlib.Path('<ROBOT_ROOT>')
out={'root_exists':r.is_dir(),'repos':{},'weights':[],'static_files':{},'source_root_directories':[]}
for name in ['RPent','robocasa','RLDX-1','robosuite','RLinf']:
 p=r/'upstream'/name
 try:
  q=subprocess.run(['git','-C',str(p),'rev-parse','HEAD'],capture_output=True,text=True,timeout=10)
  out['repos'][name]={'path':str(p),'exists':p.is_dir(),'head':q.stdout.strip() if q.returncode==0 else None,'returncode':q.returncode}
 except Exception as e:out['repos'][name]={'path':str(p),'error':type(e).__name__}
for p in sorted((r/'checkpoints/rldx-1-ft-rc365').glob('*.safetensors')):
 out['weights'].append({'path':str(p),'bytes':p.stat().st_size,'sha256':'not_rehashed; prior verified source retained'})
for rel in ['configs/b0-astra-target50-01.run-lock.json','configs/b0-astra-target50-01-r01.run-lock.json','configs/target50_v2_astra.json','memory/snapshot/robocasa/global/GLOBAL_MEMORY.md']:
 p=r/rel;out['static_files'][rel]={'exists':p.is_file(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None}
if r.is_dir():out['source_root_directories']=[p.name for p in sorted(r.iterdir()) if p.is_dir()]
print(json.dumps(out))
'''
def main():
    p=H/'REMOTE_COLLECTION_METADATA.json';assert not p.exists()
    try:
        c=subprocess.run([r'C:\Program Files\OpenSSH\ssh.exe','-o','BatchMode=yes','-o','ConnectTimeout=15','<ROBOT_HOST>','python3 -'],input=SCRIPT,text=True,encoding='utf-8',capture_output=True,timeout=60)
        d={'ssh_returncode':c.returncode,'metadata':json.loads(c.stdout) if c.returncode==0 else None,'error':c.stderr[-2000:] if c.returncode else None}
    except Exception as e:d={'ssh_returncode':None,'error':str(e),'metadata':None}
    p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(d))
if __name__=='__main__':main()
