#!/usr/bin/env python3
"""Resolve an explicitly installed SONAR runtime; never installs anything on launch."""
import json,os,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
local=root/'.venv/bin/python'
runtime=Path.home()/'.kausen-sonar/runtime.json'
if local.exists(): interpreter=local
elif runtime.exists(): interpreter=Path(json.loads(runtime.read_text())['python'])
else: interpreter=Path(sys.executable)
os.execv(str(interpreter),[str(interpreter),str(root/'src/mcp.py')])
