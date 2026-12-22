#!/usr/bin/env python3
"""Register existing SONAR identity at its canonical source; preserve data/cache."""
import argparse,json,os,shutil,tempfile
from datetime import datetime,timezone
from pathlib import Path

def install(source,home):
    source=Path(source).resolve(); home=Path(home).resolve()
    if json.loads((source/'plugin.json').read_text())['name']!='kausen-sonar': raise ValueError('Wrong plugin identity')
    interpreter=source/'.venv/bin/python'
    if not interpreter.exists(): raise ValueError('First create the dedicated .venv and install requirements.lock')
    marketplace=home/'.agents/plugins/marketplace.json';marketplace.parent.mkdir(parents=True,exist_ok=True)
    data=json.loads(marketplace.read_text()) if marketplace.exists() else {'name':'personal','plugins':[]}
    private=home/'.kausen-sonar'; private.mkdir(parents=True,exist_ok=True,mode=0o700)
    receipt_dir=private/'installation'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ');receipt_dir.mkdir(parents=True,mode=0o700)
    previous=[x for x in data['plugins'] if x.get('name')=='kausen-sonar']
    receipt={'previous_sonar_entries':previous,'source':str(source),'data_preserved':True,'cache_modified':False}
    (receipt_dir/'receipt.json').write_text(json.dumps(receipt,indent=2))
    path='./'+str(source.relative_to(home)) if source.is_relative_to(home) else str(source)
    entry={'name':'kausen-sonar','source':{'source':'local','path':path},'policy':{'installation':'AVAILABLE','authentication':'ON_INSTALL'},'category':'Productivity'}
    data['plugins']=[x for x in data['plugins'] if x.get('name')!='kausen-sonar']+[entry]
    fd,temp=tempfile.mkstemp(dir=marketplace.parent,prefix='.sonar-register-')
    with os.fdopen(fd,'w') as f: json.dump(data,f,indent=2);f.write('\n')
    os.replace(temp,marketplace)
    runtime=private/'runtime.json';runtime.write_text(json.dumps({'python':str(interpreter),'source':str(source)}));runtime.chmod(0o600)
    return {'plugin':'kausen-sonar','source':str(source),'marketplace':str(marketplace),'receipt':str(receipt_dir),'next':'codex plugin add kausen-sonar@personal','old_distribution_preserved':True}

def rollback(receipt_path,home):
    receipt=json.loads(Path(receipt_path).read_text());home=Path(home)
    marketplace=home/'.agents/plugins/marketplace.json';data=json.loads(marketplace.read_text())
    previous=receipt['previous_sonar_entries']
    if any(x.get('name')!='kausen-sonar' for x in previous):raise ValueError('Receipt contains another plugin')
    current=[x for x in data['plugins'] if x.get('name')=='kausen-sonar']
    expected=Path(receipt['source']).resolve()
    for entry in current:
        path=Path(entry['source']['path']);actual=(home/path).resolve() if not path.is_absolute() else path.resolve()
        if actual!=expected:raise ValueError('SONAR registration changed after this receipt; preserve it')
    data['plugins']=[x for x in data['plugins'] if x.get('name')!='kausen-sonar']+previous
    fd,temp=tempfile.mkstemp(dir=marketplace.parent,prefix='.sonar-rollback-')
    with os.fdopen(fd,'w') as f:json.dump(data,f,indent=2)
    os.replace(temp,marketplace)
    return {'registration_restored':True,'private_data_deleted':False,'other_plugins_changed':False}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--upgrade',action='store_true');p.add_argument('--rollback');a=p.parse_args()
    print(json.dumps(rollback(a.rollback,Path.home()) if a.rollback else install(Path(__file__).resolve().parents[1],Path.home()),indent=2))
