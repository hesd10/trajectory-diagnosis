"""Thin official Windows Codex stdio transport. No API key or token handling."""
import json
import os
from pathlib import Path
import queue
import subprocess
import threading
import time

CODEX = Path(r"<USER_HOME>\.vscode\extensions\openai.chatgpt-26.1007.21434-win32-x64\bin\windows-x86_64\codex.exe")

def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)

class OfficialCodex:
    def __init__(self, output, cwd):
        self.output, self.cwd = Path(output), Path(cwd)
        self.seq = 0
        self.events = []
        self.usage = {}
        self.pending = queue.Queue()
        self.started = time.monotonic()
        self.log = (self.output/"app_server.jsonl").open("x", encoding="utf-8")
        self.stderr = (self.output/"app_server.stderr.txt").open("x", encoding="utf-8")
        cfg = {
            "model": "gpt-6-astra", "model_provider": "openai",
            "model_reasoning_effort": "high", "forced_login_method": "chatgpt",
            "web_search": "disabled", "project_doc_max_bytes": 0,
            "approval_policy": "never", "approvals_reviewer": "user",
            "sandbox_mode": "read-only", "developer_instructions": "",
            "memories.use_memories": False, "memories.generate_memories": False,
        }
        for feature in ["shell_tool", "unified_exec", "view_image", "apps", "plugins",
                        "multi_agent", "multi_agent_v2", "memories", "hooks", "browser_use",
                        "computer_use", "image_generation", "goals", "skill_search",
                        "skill_mcp_dependency_install", "unbounded_connection_retries"]:
            cfg["features."+feature] = False
        cfg["agents.enabled"] = False
        cfg["features.multi_agent_v2_dynamic_tools"] = False
        args = [str(CODEX)]
        for k,v in cfg.items():
            args += ["-c", k+"="+json.dumps(v)]
        args += ["app-server", "--listen", "stdio://"]
        env = dict(os.environ)
        for k in list(env):
            if (k.startswith("CODEX_") and k != "CODEX_HOME") or k in (
                "OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_ORG_ID", "OPENAI_PROJECT_ID"):
                env.pop(k)
        write_json(self.output/"requested_config.json", cfg)
        self.proc = subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=self.stderr, text=True, encoding="utf-8")
        def reader():
            for line in self.proc.stdout:
                try: self.pending.put(json.loads(line))
                except json.JSONDecodeError: self.pending.put({"invalid_json": line})
        threading.Thread(target=reader, daemon=True).start()
        self.rpc("initialize", {"clientInfo":{"name":"s1b_exploratory_pilot","version":"1"},
                               "capabilities":{"experimentalApi":True}})
        self.send({"method":"initialized"})
        account = self.rpc("account/read", {"refreshToken":False}, private=True)
        a = account.get("account") or {}
        write_json(self.output/"account_type.json", {"type":a.get("type"), "planType":a.get("planType")})
        if a.get("type") != "chatgpt": raise RuntimeError("ChatGPT subscription login required")

    def record(self, direction, obj):
        self.log.write(json.dumps({"elapsed_s":time.monotonic()-self.started,
                                  "direction":direction,"message":obj},ensure_ascii=False)+"\n")
        self.log.flush()

    def send(self, obj):
        self.record("send", obj)
        self.proc.stdin.write(json.dumps(obj)+"\n")
        self.proc.stdin.flush()

    def receive(self, timeout=1, private=False):
        obj = self.pending.get(timeout=timeout)
        if not private: self.record("receive", obj)
        if obj.get("method")=="thread/tokenUsage/updated":
            p=obj["params"];self.usage[p["threadId"]]=p["tokenUsage"]
        return obj

    def rpc(self, method, params, private=False):
        self.seq += 1
        rid = self.seq
        self.send({"id":rid,"method":method,"params":params})
        until = time.monotonic()+60
        while time.monotonic()<until:
            try: obj=self.receive(private=private)
            except queue.Empty:
                if self.proc.poll() is not None: raise RuntimeError("Official Codex process exited")
                continue
            if obj.get("id")==rid:
                if "error" in obj: raise RuntimeError(json.dumps(obj["error"]))
                return obj["result"]
            self.events.append(obj)
        raise TimeoutError(method)

    def new_thread(self, instructions, tools):
        result=self.rpc("thread/start", {
            "model":"gpt-6-astra","modelProvider":"openai","allowProviderModelFallback":False,
            "cwd":str(self.cwd),"environments":[],"runtimeWorkspaceRoots":[],
            "selectedCapabilityRoots":[],"ephemeral":True,"dynamicTools":tools,
            "baseInstructions":instructions,"developerInstructions":"",
            "approvalPolicy":"never","approvalsReviewer":"user","sandbox":"read-only",
            "config":{"model_reasoning_effort":"high"},"experimentalRawEvents":False})
        if result["model"]!="gpt-6-astra" or result["reasoningEffort"]!="high":
            raise RuntimeError("Unexpected model or effort")
        write_json(self.output/"thread_start.json", result)
        return result["thread"]["id"]

    def turn(self, tid, inputs, tool_handler=None, timeout_s=900):
        write_json(self.output/f"turn_input_{self.seq+1}.json", {"threadId":tid,"input":inputs})
        result = self.rpc("turn/start", {"threadId":tid,"input":inputs,
                         "model":"gpt-6-astra","effort":"high","environments":[]})
        turnid = result["turn"]["id"]
        until=time.monotonic()+timeout_s
        while time.monotonic()<until:
            if self.events: obj=self.events.pop(0)
            else:
                try: obj=self.receive()
                except queue.Empty:
                    if self.proc.poll() is not None: raise RuntimeError("Codex exited during Turn")
                    continue
            method=obj.get("method","")
            if method=="model/rerouted": raise RuntimeError("Model rerouted; stop")
            if "id" in obj and "method" in obj:
                if method=="item/tool/call" and tool_handler is not None:
                    response=tool_handler(obj["params"])
                    self.send({"id":obj["id"],"result":response})
                else:
                    self.send({"id":obj["id"],"error":{"code":-32601,
                        "message":"This pilot only permits its registered evidence tool."}})
            if method=="turn/completed" and obj["params"]["turn"]["id"]==turnid:
                write_json(self.output/f"turn_completed_{turnid}.json",obj["params"])
                return obj["params"]
        self.rpc("turn/interrupt",{"threadId":tid,"turnId":turnid})
        raise TimeoutError("Turn timeout; interrupted, no retry")

    def close(self):
        self.proc.terminate()
        try: self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired: self.proc.kill()
        self.stderr.close()
        self.log.close()
