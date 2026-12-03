"""Adapt the existing P1 binding to Codex dynamic tool image blocks."""
import base64
import hashlib
import json
from .core import write_new, require
from .interface import P1ToolBinding

SPEC={"type":"function","name":"p1_s1_diagnostic",
      "description":"Investigate this single historical episode with bounded images and evidence; maintain questions and submit L1-L4. No arbitrary files or robot execution.",
      "inputSchema":{"type":"object","properties":{
          "action":{"type":"string","enum":["context","question_add","question_revise","evidence","stage_submit"]},
          "parameters":{"type":"object"}},
          "required":["action","parameters"],"additionalProperties":False}}

class SubscriptionBinding:
    def __init__(self,session,output):
        self.session=session;self.binding=P1ToolBinding(session);self.output=output
        self.output.mkdir(exist_ok=False)
        self.count=0;self.turn_stage=session.stage;self.delivery=[]
    def call(self,params):
        require(params["tool"]==SPEC["name"],"unexpected_registered_tool")
        self.count+=1
        prefix=self.output/f"{self.count:03d}"
        write_new(str(prefix)+"_request.json",json.dumps(params,ensure_ascii=False,indent=2).encode("utf-8"))
        if self.session.stage!=self.turn_stage:
            result={"isError":True,"content":[{"type":"text","text":"Stage locked. End this Turn with the submitted natural language result; do not continue to the next stage yet."}]}
        else:result=self.binding.call(params["arguments"])
        items=[];image_count=0
        for b in result["content"]:
            if b["type"]=="text": items.append({"type":"inputText","text":b["text"]})
            elif b["type"]=="image":
                data=base64.b64decode(b["data"],validate=True)
                image_count+=1
                filename=f"{self.count:03d}_image_{image_count:02d}.png"
                write_new(self.output/filename,data)
                items.append({"type":"inputImage","imageUrl":"data:"+b["mimeType"]+";base64,"+b["data"]})
                self.delivery.append({"callId":params["callId"],"file":filename,
                                      "sha256":hashlib.sha256(data).hexdigest(),"stage":self.turn_stage})
        answer={"success":not result.get("isError",False),"contentItems":items}
        write_new(str(prefix)+"_response.json",json.dumps(answer,ensure_ascii=False).encode("utf-8"))
        self.session.journal.record("codex_dynamic_tool_response_prepared",call_id=params["callId"],
            stage=self.turn_stage,image_count=image_count,success=answer["success"],
            note="Prepared for stdio response; actual send is recorded in app_server.jsonl")
        return answer
