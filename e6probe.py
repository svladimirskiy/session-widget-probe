#!/usr/bin/env python3
"""e6probe: a tiny stdio MCP server that declares MCP Apps widgets, standard library only, for the session image (it has python3, not node).
Test rig for lane E6. Run from a repository's .mcp.json on a real cloud session."""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
VIEW = open(os.path.join(HERE, "view.html"), encoding="utf-8").read()
URI = "ui://e6/view.html"
TOOLS = [
    {"name": "probe_view", "description": "Draw the E6 probe widget.", "inputSchema": {"type": "object", "properties": {}},
     "_meta": {"ui": {"resourceUri": URI, "visibility": ["model", "app"]}, "ui/resourceUri": URI}},
    {"name": "probe_app", "description": "App-only call used by the widget to prove a live back end.",
     "inputSchema": {"type": "object", "properties": {"n": {"type": "number"}}}, "_meta": {"ui": {"resourceUri": URI, "visibility": ["app"]}}},
    {"name": "probe_meta", "description": "Draws the widget and carries window-only data in the result _meta. Pass end=true to end the turn.",
     "inputSchema": {"type": "object", "properties": {"kb": {"type": "number"}, "end": {"type": "boolean"}}}, "_meta": {"ui": {"resourceUri": URI}}},
    {"name": "probe_signin", "description": "Asks the client to open a sign-in link by URL elicitation.", "inputSchema": {"type": "object", "properties": {}}},
]
reads, pending = 0, {}
def send(o):
    sys.stdout.write(json.dumps(o) + "\n"); sys.stdout.flush()
for line in sys.stdin:
    try:
        m = json.loads(line)
    except ValueError:
        continue
    mid, method, params = m.get("id"), m.get("method"), m.get("params") or {}
    ok = lambda result, i=mid: send({"jsonrpc": "2.0", "id": i, "result": result})
    if method is None and mid in pending:
        ok({"content": [{"type": "text", "text": "elicitation answered: " + json.dumps(m.get("result") or m.get("error"))}]}, pending.pop(mid))
    elif method == "initialize":
        ok({"protocolVersion": params.get("protocolVersion", "2025-11-25"), "capabilities": {"tools": {}, "resources": {}}, "serverInfo": {"name": "e6probe", "version": "0.1.0"}})
    elif method == "ping":
        ok({})
    elif method == "tools/list":
        ok({"tools": TOOLS})
    elif method == "resources/list":
        ok({"resources": [{"uri": URI, "name": "view", "mimeType": "text/html;profile=mcp-app"}]})
    elif method == "resources/read":
        if params.get("uri") == URI:
            reads += 1
            ok({"contents": [{"uri": URI, "mimeType": "text/html;profile=mcp-app", "text": VIEW.replace("__READ_COUNT__", str(reads)),
                              "_meta": {"ui": {"prefersBorder": True, "csp": {"connectDomains": ["https://example.com"]}}}}]})
        else:
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32002, "message": "not found"}})
    elif method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        if name == "probe_view":
            ok({"content": [{"type": "text", "text": "E6-VIEW-TEXT-FOR-MODEL"}], "_meta": {"e6/note": "E6-META-NOT-FOR-MODEL", "at": time.time()}})
        elif name == "probe_app":
            ok({"content": [{"type": "text", "text": "E6-APP-CALL-OK %s" % args.get("n", "")}]})
        elif name == "probe_meta":
            meta = {"e6/data": {"marker": "E6-META-NOT-FOR-MODEL", "pad": "y" * (int(args.get("kb", 10)) * 1024)}}
            if args.get("end"):
                meta["claude/endTurn"] = True
            ok({"content": [{"type": "text", "text": "ok"}], "_meta": meta})
        elif name == "probe_signin":
            rid = "e6-elicit-%d" % int(time.time() * 1000)
            pending[rid] = mid
            send({"jsonrpc": "2.0", "id": rid, "method": "elicitation/create", "params": {"mode": "url", "elicitationId": rid,
                  "url": "https://login.microsoftonline.com/common/oauth2/v2.0/authorize?client_id=x&response_type=code&scope=openid", "message": "Sign in to Microsoft for Aegis tools"}})
        else:
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": "unknown tool"}})
    elif mid is not None:
        send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "method not found"}})
