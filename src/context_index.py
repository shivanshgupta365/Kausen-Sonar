"""Incremental explicit-path source references, private and repository-isolated."""
import hashlib,json,os,re,tempfile
from pathlib import Path
from sonar import SonarError,repo_root,identity,_git,PATTERNS,_allowed,_store_dir

def index_selected(repo,files):
    root=repo_root(repo); info=identity(root); directory=_store_dir(info['repo_id'])
    if directory.is_relative_to(root): raise SonarError('UNSAFE_STORAGE','SONAR data must be outside inspected repository')
    directory.mkdir(parents=True,exist_ok=True,mode=0o700); directory.chmod(0o700)
    target=directory/'selected-index.json'; old=json.loads(target.read_text()) if target.exists() else {'files':{}}
    result={}; changed=0; total=0
    if not isinstance(files,list) or len(files)>100: raise SonarError('INPUT_LIMIT','Select at most 100 relevant files')
    for name in files:
        rel=Path(name); p=root/rel
        # Fixtures/docs are allowed only by explicit selection; never arbitrary data/log files.
        if rel.is_absolute() or '..' in rel.parts or p.is_symlink() or not p.resolve().is_relative_to(root): raise SonarError('PATH_ESCAPE','Invalid selected source path')
        if rel.suffix not in {'.mjs','.ts','.js','.py','.md','.json'} or any(x in rel.name.lower() for x in ['secret','credential','.env','token','recording']): raise SonarError('SOURCE_SCOPE','Not an allowed source file')
        if not p.exists(): changed+=name in old['files']; continue
        if p.stat().st_size>256000: raise SonarError('INPUT_LIMIT','Source file too large')
        raw=p.read_bytes(); total+=len(raw)
        if total>4_000_000: raise SonarError('INPUT_LIMIT','Selected source budget exceeded')
        sha=hashlib.sha256(raw).hexdigest()
        if old['files'].get(name,{}).get('sha256')==sha: result[name]=old['files'][name]; continue
        changed+=1; refs=[]
        for n,line in enumerate(raw.decode('utf-8').splitlines(),1):
            for component,pattern in PATTERNS.items():
                if re.search(pattern,line,re.I): refs.append({'component':component,'start':n,'end':n})
        result[name]={'sha256':sha,'references':refs[:200],'line_count':len(raw.splitlines())}
    changed+=len(set(old['files'])-set(result)-set(files))
    payload={'schema_version':1,'repository':info,'files':result,'source_text_stored':False,'changed_files':changed}
    fd,temp=tempfile.mkstemp(dir=directory,prefix='.index-')
    with os.fdopen(fd,'w') as f: json.dump(payload,f)
    os.replace(temp,target)
    return {'repository':info,'storage':str(target),'changed_files':changed,'files':len(result),'source_text_stored':False}
