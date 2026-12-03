"""Thin historical RPent reader. Only fixed raw files; three independent time domains."""
import base64
import bisect
from io import BytesIO
import json
import inspect
import math
from pathlib import Path
import secrets
import subprocess
from PIL import Image
from .core import BoundaryError, MissingEvidence, require, hash_bytes, digest_obj, write_new

VISIBILITIES={'online_visible','benchmark_feedback','offline_privileged'}

def finite(value): return type(value) in (int,float) and math.isfinite(value)

class EvidenceAdapter:
    def __init__(self,catalog,case,journal,ffmpeg='ffmpeg',ffprobe='ffprobe'):
        self.catalog=catalog;self.case=case;self.journal=journal
        self.ffmpeg=ffmpeg;self.ffprobe=ffprobe;self.delivered={};self._media=None
        states,meta=self.catalog.read(case,'states.json');result,_=self.catalog.read(case,'result.json')
        self.states=json.loads(states)['steps'];raw=json.loads(result)
        require(hash_bytes(result)==case['result_sha256'],'result_binding_mismatch')
        require(raw['evaluation_split']==case['split'] and raw['task_name']==case['task'] and raw['seed']==case['seed'],'raw_result_identity_mismatch')
        require(meta['source_sha256']==case['states_sha256'],'states_binding_mismatch')
        self.state_map={x['step_idx']:x for x in self.states}
        require(len(self.state_map)==len(self.states),'duplicate_state_steps')
        languages={s.get('extras',{}).get('task_language') for s in self.states if s.get('extras',{}).get('task_language')}
        require(len(languages)==1,'missing_or_ambiguous_task_language')
        self.task_language=languages.pop()
        self.stream_name=next(f['name'] for f in case['files'] if f['name'].endswith('.stream.jsonl'))
        self.calls,self.messages,self.joined=self._parse_stream()
        journal.record('case_bound',case_key=case['case_key'],identity=case['identity'],cohort=case['cohort'],
                       video_sha256=case['video_sha256'],catalog_sha256=catalog.sha256,
                       model_calls=0,robot_calls=0,time_mapping='video_to_tool_step_unknown')

    def _parse_stream(self):
        data,meta=self.catalog.read(self.case,self.stream_name)
        starts={};calls=[];messages=[];joined={}
        for lineno,line in enumerate(data.decode('utf-8').splitlines(),1):
            event=json.loads(line);payload=event.get('payload',{});item=payload.get('item',{})
            if item.get('type')=='agentMessage' and event.get('method')=='item/completed':
                messages.append({'line':lineno,'message_id':item.get('id'),'text':item.get('text',''),
                                 'at_ms':payload.get('completed_at_ms'),'evidence_role':'historical_robot_model_text_not_gold'})
            if item.get('type')!='mcpToolCall':continue
            if event.get('method')=='item/started':starts[item['id']]=payload.get('started_at_ms');continue
            if event.get('method')!='item/completed':continue
            texts=[];images=[]
            for block in (item.get('result') or {}).get('content',[]):
                if block.get('type')=='text':
                    try: texts.append(json.loads(block.get('text','')))
                    except (ValueError,TypeError):texts.append(block.get('text',''))
                elif block.get('type')=='image':images.append(block)
            call={'call_id':item['id'],'tool':item.get('tool'),'arguments':item.get('arguments'),
                  'started_at_ms':starts.get(item['id']),'completed_at_ms':payload.get('completed_at_ms'),
                  'stream_line':lineno,'state_steps':[],'text_results':texts,'image_count':len(images)}
            for obj in texts:
                if not isinstance(obj,dict) or type(obj.get('step')) is not int:continue
                step=obj['step'];s=self.state_map.get(step)
                if s is None or 'state' not in obj or 'log' not in obj:continue
                exact=obj['state']==s.get('state') and obj['log'].get('command')==s.get('command') and obj['log'].get('result')==s.get('result')
                require(exact,'state_tool_join_mismatch')
                refs={}
                require(len(obj.get('images',[]))==len(images),'stream_image_count_mismatch')
                for image_meta,block in zip(obj.get('images',[]),images):
                    artifact=image_meta['artifact'];name=f'{artifact}/{step:02d}{Path(artifact).suffix}'
                    raw,_=self.catalog.read(self.case,name)
                    require(base64.b64decode(block['data'],validate=True)==raw,'stream_png_byte_mismatch')
                    refs[image_meta['camera']]={'name':name,'sha256':hash_bytes(raw)}
                joined.setdefault(step,[]).append({'call_id':item['id'],'stream_line':lineno,'images':refs,
                    'started_at_ms':call['started_at_ms'],'completed_at_ms':call['completed_at_ms']})
                call['state_steps'].append(step)
            calls.append(call)
        return calls,messages,joined

    def _ref(self,source,kind,visibility,locator,payload):
        require(visibility in VISIBILITIES,'invalid_visibility')
        ref={'case_key':self.case['case_key'],**source,'kind':kind,'visibility':visibility,'locator':locator,
             'payload_sha256':hash_bytes(payload),'payload_bytes':len(payload)}
        ref['evidence_id']='E-'+digest_obj(ref)
        return ref

    def _text(self,value,source,kind,visibility,locator):
        data=json.dumps(value,ensure_ascii=False,sort_keys=True).encode('utf-8')
        return {'type':'text','text':data.decode('utf-8')},self._ref(source,kind,visibility,locator,data)

    def _image(self,data,source,kind,visibility,locator):
        with Image.open(BytesIO(data)) as image: image.load();size=list(image.size);require(image.format=='PNG','not_png')
        artifact=self.journal.output/'delivered_images'/(hash_bytes(data)+'.png')
        if artifact.exists():require(hash_bytes(artifact.read_bytes())==hash_bytes(data),'derived_image_changed')
        else:write_new(artifact,data)
        return {'type':'image','mimeType':'image/png','data':base64.b64encode(data).decode('ascii')},self._ref(source,kind,visibility,{**locator,'image_size':size},data)

    def _video(self):
        if self._media:return self._media
        data,source=self.catalog.read(self.case,'episode.mp4')
        require(source['source_sha256']==self.case['video_sha256'],'video_binding_mismatch')
        path=self.journal.output/'snapshots'/f"{source['source_sha256']}.mp4"
        if path.exists():require(hash_bytes(path.read_bytes())==source['source_sha256'],'snapshot_hash_mismatch')
        else:write_new(path,data)  # A failed decoder may retry the same verified run copy.
        proc=subprocess.run([self.ffprobe,'-v','error','-select_streams','v:0','-show_frames','-show_entries',
            'frame=best_effort_timestamp_time:stream=width,height,r_frame_rate,nb_frames:format=duration','-of','json',str(path)],capture_output=True,timeout=90)
        require(proc.returncode==0,'ffprobe_failed')
        info=json.loads(proc.stdout);times=[float(f['best_effort_timestamp_time']) for f in info['frames']]
        c=self.case;stream=info['streams'][0]
        require(len(times)==c['frame_count'] and all(abs(t-i/c['fps'])<.0001 for i,t in enumerate(times)),'unsupported_or_mismatched_video_timebase')
        require(stream['width']==c['width'] and stream['height']==c['height'] and abs(float(info['format']['duration'])-c['duration_s'])<.001,'video_metadata_mismatch')
        self._media=(path,source,times);return self._media

    @staticmethod
    def _split_pngs(data):
        frames=[];offset=0
        while offset<len(data):
            require(data[offset:offset+8]==b'\x89PNG\r\n\x1a\n','decoder_invalid_png_stream')
            start=offset;offset+=8
            while True:
                require(offset+12<=len(data),'decoder_truncated_png')
                length=int.from_bytes(data[offset:offset+4],'big');kind=data[offset+4:offset+8];offset+=length+12
                require(offset<=len(data),'decoder_truncated_chunk')
                if kind==b'IEND':break
            frames.append(data[start:offset])
        return frames

    def video_info(self):
        _,source,times=self._video()
        return [self._text({'duration_s':self.case['duration_s'],'fps':self.case['fps'],'frame_count':len(times),
            'width':self.case['width'],'height':self.case['height'],'time_domain':'video_presentation_seconds',
            'video_tool_step_mapping':None,'frame_zero_is_reset_state':False,'continuous_cameras':['agentview'],
            'missing':['continuous_wrist_video','continuous_navview_video','high_resolution_history','full_mujoco_states']},
            source,'video_metadata','offline_privileged',{'time_domain':'video_presentation_seconds'})]

    def video_frames(self,start_s,end_s,frames,crop=None):
        require(finite(start_s) and finite(end_s) and 0<=start_s<=end_s<=self.case['duration_s'],'invalid_video_window')
        require(type(frames) is int and 1<=frames<=32,'invalid_frame_count')
        path,source,times=self._video()
        # Check run snapshot again before decoding. Ref metadata reports ACTUAL PTS, not requested seconds.
        require(hash_bytes(path.read_bytes())==source['source_sha256'],'snapshot_hash_mismatch')
        requested=[start_s] if frames==1 else [start_s+(end_s-start_s)*i/(frames-1) for i in range(frames)]
        indices=[max(0,min(len(times)-1,bisect.bisect_right(times,t)-1)) for t in requested]
        require(len(set(indices))==frames,'requested_window_has_duplicate_frames')
        if crop is not None:
            require(isinstance(crop,list) and len(crop)==4 and all(type(x) is int for x in crop),'invalid_crop')
            x,y,w,h=crop;require(x>=0 and y>=0 and w>0 and h>0 and x+w<=self.case['width'] and y+h<=self.case['height'],'crop_out_of_bounds')
        select='+'.join(f'eq(n\\,{i})' for i in indices)
        proc=subprocess.run([self.ffmpeg,'-v','error','-threads','1','-i',str(path),'-vf','select='+select,
            '-fps_mode','passthrough','-f','image2pipe','-vcodec','png','pipe:1'],capture_output=True,timeout=90)
        require(proc.returncode==0,'ffmpeg_decode_failed')
        images=self._split_pngs(proc.stdout);require(len(images)==frames,'decoder_frame_count_mismatch')
        out=[]
        for n,data in zip(indices,images):
            if crop:
                with Image.open(BytesIO(data)) as im:
                    buffer=BytesIO();im.crop((x,y,x+w,y+h)).save(buffer,format='PNG');data=buffer.getvalue()
            out.append(self._image(data,source,'video_frame','offline_privileged',
                {'time_domain':'video_presentation_seconds','frame_index':n,'video_time_s':times[n],
                 'requested_window_s':[start_s,end_s],'crop':crop,'tool_step':None,'wall_time_ms':None}))
        return out

    def state_image(self,step,camera):
        require(type(step) is int and step in self.state_map,'unknown_tool_step')
        require(camera in ['agentview','wrist','navview'],'unavailable_camera')
        name=f'{camera}.png/{step:02d}.png';data,source=self.catalog.read(self.case,name)
        join=[j for j in self.joined.get(step,[]) if any(v['name']==name for v in j['images'].values())]
        if not join:raise MissingEvidence('historical_image_delivery_not_verified')
        return [self._image(data,source,'state_image','online_visible',{'time_domain':'tool_step','tool_step':step,
            'video_time_s':None,'historical_tool_calls':[j['call_id'] for j in join],
            'historically_delivered':True,'stream_lines':[j['stream_line'] for j in join]})]

    def task(self):
        _,source=self.catalog.read(self.case,'states.json')
        return [self._text({'task_language':self.task_language},source,'task_instruction','online_visible',{'time_domain':'task_context'})]

    def state(self,step,section):
        require(type(step) is int and step in self.state_map,'unknown_tool_step')
        require(section in ['robot','tool_feedback','task_progress','success'],'unknown_state_section')
        s=self.state_map[step];_,source=self.catalog.read(self.case,'states.json')
        if section=='robot':value=s.get('state');vis='online_visible'
        elif section=='tool_feedback':value={'command':s.get('command'),'result':s.get('result')};vis='online_visible'
        elif section=='task_progress':value=s.get('extras',{}).get('task_progress');vis='benchmark_feedback'
        else:value=s.get('extras',{}).get('success');vis='benchmark_feedback'
        if value is None or (section=='task_progress' and value=={}):
            value={'status':'Unknown','reason':'field_missing_or_empty; does not imply zero progress'}
        return [self._text(value,source,'state_'+section,vis,{'time_domain':'tool_step','tool_step':step,
             'json_pointer':f"/steps/{self.states.index(s)}",'historical_tool_calls':[j['call_id'] for j in self.joined.get(step,[])],
             'video_time_s':None,'historically_delivered':bool(self.joined.get(step))})]

    def trace(self,start,count,section):
        require(type(start) is int and start>=0 and type(count) is int and 1<=count<=50,'invalid_trace_slice')
        require(section in ['tools','robot_messages'],'unknown_trace_section')
        _,source=self.catalog.read(self.case,self.stream_name)
        rows=self.calls if section=='tools' else self.messages
        require(start<len(rows),'trace_slice_out_of_range')
        out=[]
        for row in rows[start:start+count]:
            # Raw tool return can contain benchmark truth. Keep it out of the online-visible wrapper.
            if section=='tools':
                metadata={k:v for k,v in row.items() if k!='text_results'}
                out.append(self._text(metadata,source,'tool_call','online_visible',{'time_domain':'tool_wall_time_ms','stream_line':row['stream_line']}))
                out.append(self._text({'text_results':row['text_results'],'contains_mixed_feedback':True},source,'raw_tool_result','offline_privileged',{'time_domain':'tool_wall_time_ms','stream_line':row['stream_line']}))
            else:out.append(self._text(row,source,'robot_model_text','online_visible',{'time_domain':'tool_wall_time_ms','stream_line':row['line']}))
        return out

    def joins(self):
        _,source=self.catalog.read(self.case,self.stream_name)
        return [self._text({'state_tool_joins':self.joined,'missing_state_steps':sorted(set(self.state_map)-set(self.joined)),
                           'video_mapping':{'status':'Unknown','reason':'No recorded action-frame cursor or per-frame tool id.'}},
            source,'alignment_metadata','offline_privileged',{'time_domain':'tool_step_and_wall_time_only'})]

    def dispatch(self,operation,args):
        methods={'task':(self.task,set()),'video_info':(self.video_info,set()),
            'video_frames':(self.video_frames,{'start_s','end_s','frames','crop'}),
            'state_image':(self.state_image,{'step','camera'}),'state':(self.state,{'step','section'}),
            'trace':(self.trace,{'start','count','section'}),'joins':(self.joins,set())}
        require(operation in methods,'tool_not_allowed')
        method,allowed=methods[operation]
        require(isinstance(args,dict) and set(args)<=allowed,'unexpected_tool_arguments')
        try:inspect.signature(method).bind(**args)
        except TypeError as e:raise BoundaryError('invalid_tool_arguments') from e
        return method(**args)

    def deliver(self,operation,args,question_id):
        request_id=secrets.token_hex(12)
        try:
            pairs=self.dispatch(operation,args)
            refs=[p[1] for p in pairs]
            payload={'content':[{'type':'text','text':json.dumps({'request_id':request_id,'evidence':refs},ensure_ascii=False)}]+[p[0] for p in pairs]}
            # Serialize through the actual tool boundary; no filename-only "image delivery" receipts.
            wire=json.dumps(payload,ensure_ascii=False).encode('utf-8')
            received=json.loads(wire)
            for ref,block in zip(refs,received['content'][1:]):
                data=base64.b64decode(block['data'],validate=True) if block['type']=='image' else block['text'].encode('utf-8')
                require(hash_bytes(data)==ref['payload_sha256'],'transport_payload_mismatch')
                if block['type']=='image':
                    with Image.open(BytesIO(data)) as im:im.load()
            self.journal.record('tool_transport_return',request_id=request_id,question_id=question_id,operation=operation,
                arguments=args,evidence=refs,wire_sha256=hash_bytes(wire),wire_bytes=len(wire),
                actual_image_blocks=sum(x['type']=='image' for x in received['content']),
                model_received=False,delivery_scope='serialized_tool_boundary_only_not_model_vision')
            self.delivered.update({ref['evidence_id']:ref for ref in refs})
            return wire
        except (BoundaryError,ValueError,OSError,subprocess.SubprocessError) as e:
            self.journal.record('tool_denied_or_missing',request_id=request_id,question_id=question_id,
                                operation=operation,error=str(e),model_received=False)
            raise
