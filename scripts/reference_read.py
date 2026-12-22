#!/usr/bin/env python3
"""Run this SONAR reader with enforced host write denial and no network (macOS)."""
import argparse,json,os,subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser(); p.add_argument('repo'); p.add_argument('--files',nargs='+',required=True); p.add_argument('--inside',action='store_true'); a=p.parse_args()
root=Path(a.repo).resolve(strict=True)
if not a.inside:
    if sys.platform!='darwin': raise SystemExit('No verified read-only execution profile on this OS')
    profile='(version 1)(allow default)(deny network*)(deny file-write* (subpath '+json.dumps(str(root))+'))'
    result=subprocess.run(['/usr/bin/sandbox-exec','-p',profile,sys.executable,str(Path(__file__).resolve()),str(root),'--inside','--files',*a.files],env={**os.environ,'GIT_OPTIONAL_LOCKS':'0','PYTHONDONTWRITEBYTECODE':'1'})
    raise SystemExit(result.returncode)
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from context_index import index_selected
print(json.dumps(index_selected(str(root),a.files),indent=2))
