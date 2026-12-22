#!/usr/bin/env python3
"""Minimal MCP stdio server with bounded, typed local tools."""
import json
import sys
import hashlib, hmac, os
from jsonschema import Draft202012Validator
_KEY=os.urandom(32)
def pseudonym(value): return hmac.new(_KEY,str(value).encode(),hashlib.sha256).hexdigest()[:20]
from sonar import SonarError, inspect, index, status, analyze, audio

REPO = {"type": "object", "properties": {"repo": {"type": "string", "description": "Explicit path inside the active Git repository"}}, "required": ["repo"], "additionalProperties": False}
EVENTS = {"type": "object", "properties": {"repo": {"type": "string"}, "call_id": {"type": "string"}, "events": {"type": "array", "maxItems": 500, "items": {"type": "object", "properties": {"call_id": {"type": "string"}, "stage": {"type": "string", "enum": ["scheduler", "telephony", "media", "asr", "inference", "tts", "post_call"]}, "outcome": {"type": "string", "enum": ["ok", "failed", "missing"]}, "timestamp": {"type": "string"}, "evidence_id": {"type": "string"}}, "required": ["call_id", "stage", "outcome", "evidence_id"]}}}, "required": ["repo", "call_id", "events"], "additionalProperties": False}
AUDIO = {"type": "object", "properties": {"file": {"type": "string"}, "authorized": {"type": "boolean"}}, "required": ["file", "authorized"], "additionalProperties": False}
TOOLS = {
    "sonar_inspect_repo": ("Inspect bounded source references and Git identity without storing source text.", REPO, lambda a: inspect(a["repo"])),
    "sonar_detect_voice_stack": ("Detect candidate voice technologies with exact file and line references.", REPO, lambda a: inspect(a["repo"])),
    "sonar_index_evidence": ("Explicitly save local source hashes and references outside the host repository.", REPO, lambda a: index(a["repo"])),
    "sonar_repo_status": ("Check local index existence and staleness against current files.", REPO, lambda a: status(a["repo"])),
    "sonar_analyze_call": ("Reconstruct one call from explicitly supplied normalized metadata events.", EVENTS, lambda a: analyze(a["repo"], a["events"], a["call_id"])),
    "sonar_diagnose_failure": ("Return a conservative stage-level candidate or request missing proof.", EVENTS, lambda a: analyze(a["repo"], a["events"], a["call_id"])),
    "sonar_analyze_audio": ("Compute local PCM WAV signal statistics for an explicitly authorized recording.", AUDIO, lambda a: audio(a["file"], a["authorized"])),
}


EMPTY={"type":"object","properties":{},"required":[],"additionalProperties":False}
BUNDLE={"type":"object","properties":{"directory":{"type":"string","maxLength":4096}},"required":["directory"],"additionalProperties":False}
def bundle_tool(args,diagnosis=False):
    from bundles import load_bundle,summary
    from investigate import diagnose
    b=load_bundle(args["directory"]) # MCP default never opens private content.
    if not diagnosis:return summary(b)
    r=diagnose(b)
    for finding in r['findings']:
        finding['support']=[pseudonym(x) for x in finding['support']]
    return r

def pbm_status(args):
    from pbm import readiness
    return readiness()

def memory_status(args):
    from cases import Cases
    c=Cases(args['repo'])
    try:return {'applicable_cases':len(c.retrieve()),'raw_content_returned':False}
    finally:c.close()

TOOLS.update({
 'sonar_validate_bundle':('Validate a synthetic bundle, hashes and coverage; private import is CLI-only.',BUNDLE,lambda a:bundle_tool(a)),
 'sonar_investigate_bundle':('Deterministic evidence-linked synthetic diagnosis; cannot access providers.',BUNDLE,lambda a:bundle_tool(a,True)),
 'sonar_pbm_status':('Report actual PBM availability without loading weights or inferring capabilities.',EMPTY,pbm_status),
 'sonar_memory_status':('Count applicable reviewed cases; does not expose case content.',REPO,memory_status),
})


def response(request):
    method = request.get("method")
    if method == "initialize":
        return {"protocolVersion": "2025-06-18", "capabilities": {"tools": {"listChanged": False}}, "serverInfo": {"name": "kausen-sonar", "version": "0.2.1"}}
    if method == "ping": return {}
    if method == "tools/list":
        return {"tools": [{"name": n, "description": desc, "inputSchema": schema} for n, (desc, schema, _) in TOOLS.items()]}
    if method == "tools/call":
        params = request.get("params") or {}
        if not isinstance(params, dict): raise SonarError("INVALID_ARGUMENTS", "params must be an object")
        name, args = params.get("name"), params.get("arguments") or {}
        if name not in TOOLS: raise SonarError("UNKNOWN_TOOL", "Tool is not implemented")
        _, schema, fn = TOOLS[name]
        if not isinstance(args, dict) or any(k not in schema["properties"] for k in args) or any(k not in args for k in schema["required"]):
            raise SonarError("INVALID_ARGUMENTS", "Arguments do not match tool schema")
        if list(Draft202012Validator(schema).iter_errors(args)):
            raise SonarError("INVALID_ARGUMENTS", "Arguments do not match tool schema")
        if name == 'sonar_analyze_audio':
            raise SonarError('LOCAL_AUTHORIZATION_REQUIRED','Use the local CLI for separately authorized recording analysis')
        result = fn(args)
        if name in {'sonar_analyze_call','sonar_diagnose_failure'}:
            result['call_id']=pseudonym(result['call_id'])
            for item in result.get('timeline',[]): item['evidence_id']=pseudonym(item['evidence_id'])
            for key in ['last_confirmed_healthy','first_observed_failure']:
                if result.get(key): result[key]['evidence_id']=pseudonym(result[key]['evidence_id'])
            if result.get('candidate'): result['candidate']['supporting_evidence']=[pseudonym(x) for x in result['candidate']['supporting_evidence']]
        if len(json.dumps(result))>256000: raise SonarError('OUTPUT_LIMIT','Response budget exceeded')
        return {"content": [{"type": "text", "text": json.dumps(result, separators=(",", ":"))}], "structuredContent": result, "isError": False}
    raise SonarError("METHOD_NOT_FOUND", "Unsupported MCP method")


def main():
    while True:
        line=sys.stdin.readline(1_048_577)
        if not line: break
        if len(line)>1_048_576:
            while line and not line.endswith('\n'): line=sys.stdin.readline(65536)
            print(json.dumps({'jsonrpc':'2.0','id':None,'error':{'code':-32600,'message':'Request too large'}}),flush=True)
            continue
        try:
            request = json.loads(line)
            if not isinstance(request, dict): continue
            if "id" not in request: continue
            try:
                result = response(request)
                reply = {"jsonrpc": "2.0", "id": request["id"], "result": result}
            except (SonarError, KeyError, OSError, ValueError, TypeError, AttributeError) as exc:
                code = getattr(exc, "code", "INPUT_ERROR")
                if request.get("method") == "tools/call":
                    error = {"error": code, "message": "Request rejected; inspect local CLI diagnostics"}
                    reply = {"jsonrpc": "2.0", "id": request["id"], "result": {"content": [{"type": "text", "text": json.dumps(error)}], "structuredContent": error, "isError": True}}
                else:
                    reply = {"jsonrpc": "2.0", "id": request["id"], "error": {"code": -32601 if code == "METHOD_NOT_FOUND" else -32602, "message": "Request rejected; inspect local CLI diagnostics"}}
            except Exception:
                reply = {"jsonrpc": "2.0", "id": request["id"], "error": {"code": -32603, "message": "Internal server error"}}
            print(json.dumps(reply, separators=(",", ":")), flush=True)
        except (json.JSONDecodeError, UnicodeError):
            print(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}), flush=True)


if __name__ == "__main__": main()
