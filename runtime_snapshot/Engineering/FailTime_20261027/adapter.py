"""Case-bound raw evidence adapter; no annotations, FK, changepoints or learned summaries."""
from common import *
import bisect
import json
from io import BytesIO
import inspect
import secrets
import numpy as np
import av
from PIL import Image
from s1_diagnostics.core import require, BoundaryError, MissingEvidence, hash_bytes
from s1_diagnostics.evidence import EvidenceAdapter, finite

class FailTimeAdapter(EvidenceAdapter):
    def __init__(self,cid,journal,max_images=240,manifest_name='MANIFEST.json'):
        require(isinstance(manifest_name,str) and Path(manifest_name).name==manifest_name
                and manifest_name.startswith('MANIFEST') and manifest_name.endswith('.json'),'invalid_manifest_name')
        manifest=read(INPUTS/manifest_name)
        require(isinstance(cid,str) and cid in {x['case_key'] for x in manifest['cases']},'unknown_case')
        self.root=INPUTS/cid
        entry=next(x for x in manifest['cases'] if x['case_key']==cid)
        require(sha(self.root/'case.json')==entry['metadata_sha256'],'metadata_hash_mismatch')
        self.meta=read(self.root/'case.json');verify_files(self.root,self.meta['files'])
        self.journal=journal;self.delivered={};self.max_images=max_images;self.image_count=0
        self._request_refs={}
        self.states=np.load(self.root/'robot.npz',allow_pickle=False)
        self.case={'case_key':cid,'identity':cid,'cohort':'external',
                   'duration_s':self.meta['duration_s'],'video_sha256':{v:self.meta['files'][m['file']] for v,m in self.meta['cameras'].items() if m['format']=='mp4'}}
        self.task_language=json.dumps(self.meta['task'],ensure_ascii=False)

    def source(self,name):
        require(name in self.meta['files'] or name=='case.json','source_not_allowed')
        return {'source_name':name,'source_sha256':sha(self.root/name),'origin':self.case['case_key']+'/'+name}

    def task(self):
        return [self._text(self.meta['task'],self.source('case.json'),'task_instruction','offline_privileged',{'time_domain':'task_context'})]

    def video_info(self):
        value={k:self.meta[k] for k in ['duration_s','first_timestamp_s','cameras','state_fields','units_and_coordinates','time_interpretation','unavailable','visibility']}
        return [self._text(value,self.source('case.json'),'video_metadata','offline_privileged',{'time_domain':'video_presentation_seconds'})]

    def window(self,start_s,end_s,samples,times,max_count):
        require(finite(start_s) and finite(end_s) and times[0]<=start_s<=end_s<=times[-1]+1e-5,'invalid_time_window')
        require(type(samples) is int and 1<=samples<=max_count,'invalid_sample_count')
        targets=np.linspace(start_s,end_s,samples)
        indices=sorted(set(max(0,bisect.bisect_right(times,float(t))-1) for t in targets))
        return indices

    def video_frames(self,start_s,end_s,frames,camera,crop=None):
        require(camera in self.meta['cameras'],'unavailable_camera')
        m=self.meta['cameras'][camera];times=self.states[m['timestamp_key']]
        idx=self.window(start_s,end_s,frames,times,32)
        require(self.image_count+len(idx)<=self.max_images,'image_budget_exhausted')
        if crop is not None:
            require(isinstance(crop,list) and len(crop)==4 and all(type(x) is int for x in crop),'invalid_crop')
            x,y,w,h=crop;require(x>=0 and y>=0 and w>0 and h>0 and x+w<=m['width'] and y+h<=m['height'],'crop_outside_frame')
        images={}
        if m['format']=='mp4':
            with av.open(str(self.root/m['file'])) as container:
                for n,frame in enumerate(container.decode(video=0)):
                    if n in idx:images[n]=frame.to_image()
                    if n>=idx[-1]:break
        else:
            for n in idx:
                with Image.open(self.root/m['file']/f'{n:06d}.png') as im:images[n]=im.copy()
        require(set(images)==set(idx),'decode_missing_frame')
        result=[]
        for n in idx:
            im=images[n]
            if crop:im=im.crop((x,y,x+w,y+h))
            stream=BytesIO();im.save(stream,format='PNG')
            name=m['file'] if m['format']=='mp4' else m['file']+f'/{n:06d}.png'
            result.append(self._image(stream.getvalue(),self.source(name),'video_frame','offline_privileged',
                {'time_domain':'video_presentation_seconds','frame_index':n,'video_time_s':float(times[n]),'camera':camera,
                 'requested_window_s':[start_s,end_s],'crop':crop,'tool_step':None,'wall_time_ms':None}))
        self.image_count+=len(result)
        return result

    def state(self,start_s,end_s,samples=16):
        t=self.states['timestamp'];idx=self.window(start_s,end_s,samples,t,50)
        fields=[k for k in self.states.files if k not in ['timestamp'] and not k.startswith('camera_')]
        value={'units_and_coordinates':self.meta['units_and_coordinates'],'sampling':'uniform requested times -> preceding recorded samples; no derived interpretation',
               'rows':[{'index':i,'time_s':float(t[i]),**{k:self.states[k][i].tolist() for k in fields}} for i in idx]}
        return [self._text(value,self.source('robot.npz'),'state_robot','offline_privileged',
                          {'time_domain':'video_presentation_seconds','sample_indices':idx,'times_s':[float(t[i]) for i in idx]})]

    def dispatch(self,operation,args):
        methods={'task':self.task,'video_info':self.video_info,'video_frames':self.video_frames,'state':self.state}
        if operation in ['trace','joins','state_image']:raise MissingEvidence('not_recorded_in_external_dataset; no substitute fabricated')
        require(operation in methods,'tool_not_allowed')
        require(isinstance(args,dict),'invalid_arguments')
        try:inspect.signature(methods[operation]).bind(**args)
        except TypeError as e:raise BoundaryError('invalid_tool_arguments') from e
        return methods[operation](**args)

    def deliver(self,operation,args,question_id):
        """Deliver each exact evidence request once per Case.

        A repeated request keeps the original evidence IDs available to the ledger,
        but does not transmit duplicate image bytes. The prior tool response remains
        in the same model context, so this preserves the evidence and investigation
        protocol while preventing accidental repeated media transfer.
        """
        key=json.dumps({'operation':operation,'arguments':args},sort_keys=True,ensure_ascii=False)
        if key in self._request_refs:
            request_id=secrets.token_hex(12)
            refs=self._request_refs[key]
            payload={'content':[{'type':'text','text':json.dumps({'request_id':request_id,'evidence':refs,
                'reused_evidence':True,'note':'Exact request already delivered in this Case; prior image blocks remain in context.'},ensure_ascii=False)}]}
            wire=json.dumps(payload,ensure_ascii=False).encode('utf8')
            self.journal.record('tool_transport_reused',request_id=request_id,question_id=question_id,
                operation=operation,arguments=args,evidence=refs,wire_sha256=hash_bytes(wire),
                actual_image_blocks=0,model_received=False,delivery_scope='serialized_tool_boundary_only_not_model_vision')
            return wire
        wire=super().deliver(operation,args,question_id)
        meta=json.loads(json.loads(wire)['content'][0]['text'])
        self._request_refs[key]=meta['evidence']
        return wire
