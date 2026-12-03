"""Offline figures: original pixels, published crops and locked numerical results.
Matplotlib renders the evidence panels; exact journal typesetting remains in source_tex.
"""
from pathlib import Path
import csv,hashlib,json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image
ROOT=Path(__file__).resolve().parent
def main():
 out=ROOT/'results/figures';out.mkdir(parents=True,exist_ok=True)
 rows=list(csv.DictReader((ROOT/'data/formal/all_three_main_and_strata.csv').open(encoding='utf-8-sig')))
 data={r['method']:r for r in rows if r['group']=='ALL' and r['stratum']=='ALL'}
 methods=['direct','reflect','v21_fixed_post'];names=['Direct','REFLECT-adapted','Ours']
 fig,axes=plt.subplots(1,2,figsize=(10.3,3.15))
 for ax,dim in zip(axes,['MAIN','LOCAL']):
  values=[100*float(data[m][dim+'_Task_equal']) for m in methods]
  ax.barh([2,1,0],values,color=['#738393','#C9904A','#087F83'],height=.54)
  ax.set_yticks([2,1,0],names);ax.set_xlim(0,100);ax.set_xlabel('FULL coverage (%)');ax.set_title(f'{dim}: +{values[2]-values[0]:.2f} pp vs Direct')
  for y,v in zip([2,1,0],values):ax.text(v-2,y,f'{v:.2f}',ha='right',va='center',color='white')
 fig.tight_layout();fig.savefig(out/'figure1.pdf');fig.savefig(out/'figure1.png',dpi=300);plt.close(fig)
 configs=[
 (2,'C273',['t16_30','t17_65','t19_05','floor'],[(70,70,160,160)]*3+[(0,122,112,112)],['16.30 s','17.65 s','19.05 s','Later wrist: tool step 7'], 'Intervening occlusion leaves the floor bottle identity uncertain; tool steps and video seconds are separate clocks.'),
 (3,'C260',['t52_50','t56_85','t61_25','floor'],[(96,80,160,160)]*3+[(74,96,112,112)],['52.50 s','56.85 s','61.25 s','Later wrist: tool step 5'],'The last panel uses a different view and time domain; no precise synchronization is inferred.'),
 (4,'C225',['t52_40','t54_40','t56_40'],[(128,112,128,128)]*3,['52.40 s','54.40 s','56.40 s'],'Identical crop coordinates retain the rack, dishes and stationary landmarks.')]
 manifest=[]
 for number,case,frames,crops,labels,note in configs:
  fig,axes=plt.subplots(1,len(frames),figsize=(3*len(frames),3.5))
  for i,(frame,box,label,ax) in enumerate(zip(frames,crops,labels,axes)):
   p=ROOT/'data/paper_evidence/images'/f'{case}_{frame}.png';im=Image.open(p);x,y,w,h=box
   assert x>=0 and y>=0 and x+w<=im.width and y+h<=im.height
   crop=im.crop((x,y,x+w,y+h));crop.save(out/f'{case}_{frame}_crop.png');ax.imshow(crop,interpolation='nearest');ax.set_title(label);ax.axis('off')
   if case=='C273' and i<3:
    for target,color,origin in [([(107,139),(126,126),(158,126)][i],'#ed9510',(.10,.15)), ([(120,145),(132,143),(136,141)][i],'#0098c9',(.12,.80))]:
     ax.annotate('',xy=(target[0]-x,target[1]-y),xytext=(w*origin[0],h*origin[1]),arrowprops=dict(arrowstyle='->',color=color,lw=2))
   manifest.append({'figure':number,'case':case,'source':p.relative_to(ROOT).as_posix(),'source_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'original_size':list(im.size),'crop_xywh':list(box),'label':label,'processing':'lossless crop; display arrows separate; no generated pixels'})
  fig.suptitle(note,fontsize=9,wrap=True);fig.tight_layout();fig.savefig(out/f'figure{number}.pdf');fig.savefig(out/f'figure{number}.png',dpi=300);plt.close(fig)
 (out/'MANIFEST.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
 print('PASS: Figures 1–4 rendered offline; original pixels retained; not byte-identical LaTeX typesetting.')
if __name__=='__main__':main()
