#!/usr/bin/env python3
"""Reproducible SONAR-only suite; never runs reference application code."""
import hashlib,json,os,subprocess,sys,time
from pathlib import Path
root=Path(__file__).resolve().parents[1];audit=root/'audit';audit.mkdir(exist_ok=True)
commands=[['.venv/bin/python','-m','unittest','discover','-s','tests','-v'],['/usr/bin/sandbox-exec','-p','(version 1)(allow default)(deny network*)','node','--test','tests/capture.test.mjs','tests/boundary_capture.test.mjs'],['.venv/bin/python','src/cli.py','doctor'],['.venv/bin/python','src/cli.py','report','tests/fixtures/synthetic_event_only','--markdown'],['.venv/bin/python','src/cli.py','benchmark'],['.venv/bin/python','src/cli.py','matrix']]
results=[]
for i,command in enumerate(commands):
    start=time.monotonic();p=subprocess.run(command,cwd=root,capture_output=True,text=True,timeout=90,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'})
    (audit/f'acceptance-{i+1}.log').write_text(p.stdout+p.stderr)
    results.append({'command':command,'exit_code':p.returncode,'elapsed_seconds':time.monotonic()-start,'log':f'acceptance-{i+1}.log'})
    if i==5 and p.returncode==0:(audit/'scenario-matrix.json').write_text(p.stdout)
    if i==4 and p.returncode==0:(audit/'evaluation.json').write_text(p.stdout)
report={'scope':'local_synthetic_only','results':results,'passed':all(r['exit_code']==0 for r in results),'live_validation':False,'host_scripts_run':False}
(audit/'acceptance.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
raise SystemExit(0 if report['passed'] else 1)
