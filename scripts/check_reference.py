#!/usr/bin/env python3
"""Compare selected source hashes with private index; do not refresh evidence."""
import hashlib,json,sys,subprocess,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from sonar import repo_root,identity,_store_dir
r=repo_root(sys.argv[1]);info=identity(r);store=_store_dir(info['repo_id']);saved=json.loads((store/'selected-index.json').read_text())
changed=[p for p,v in saved['files'].items() if not (r/p).exists() or hashlib.sha256((r/p).read_bytes()).hexdigest()!=v['sha256']]
status=subprocess.run(['git','-C',str(r),'status','--porcelain=v1','-z'],capture_output=True,check=True,env={**os.environ,'GIT_OPTIONAL_LOCKS':'0'}).stdout
receipt={'repository':info,'selected_files':len(saved['files']),'changed_selected_files':changed,'revision_unchanged':info['revision']==saved['repository']['revision'],'working_tree_status_sha256':hashlib.sha256(status).hexdigest(),'working_tree_entries':len([x for x in status.split(b'\0') if x]),'host_scripts_executed':False}
print(json.dumps(receipt,indent=2))
