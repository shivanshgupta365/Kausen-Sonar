"""Explicit managed-artifact retention with descendant tombstones and bounded deletion.
Only registered, hash-matched files below an owner-only SONAR data root may be purged.
No background deletion, source traversal, secure-erasure or trained-weight claims.
"""
import hashlib,json,os,sqlite3
from datetime import datetime,timezone
from pathlib import Path
from sonar import SonarError

def timestamp(value):
    try:
        t=datetime.fromisoformat(value.replace('Z','+00:00'))
        if t.tzinfo is None:raise ValueError()
        return t
    except (ValueError,TypeError,AttributeError):raise SonarError('RETENTION_INVALID','Timezone-qualified expiry required')

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

class Retention:
    def __init__(self,root):
        raw=Path(root).expanduser()
        if any(p.is_symlink() for p in (raw,*raw.parents)):raise SonarError('PATH_ESCAPE','Managed storage cannot use symlinks')
        self.root=raw.resolve();self.root.mkdir(parents=True,exist_ok=True,mode=0o700)
        if self.root.stat().st_mode&0o077:raise SonarError('STORAGE_PERMISSIONS','Managed root must be owner-only')
        if any((p/'.git').exists() for p in (self.root,*self.root.parents)):raise SonarError('UNSAFE_STORAGE','Managed evidence must be outside source repositories')
        path=self.root/'.sonar-retention.sqlite'
        if path.is_symlink():raise SonarError('PATH_ESCAPE','Registry symlink denied')
        self.db=sqlite3.connect(path);path.chmod(0o600)
        self.db.executescript('CREATE TABLE IF NOT EXISTS artifacts(id TEXT PRIMARY KEY,path TEXT UNIQUE NOT NULL,sha TEXT NOT NULL,expires TEXT NOT NULL,state TEXT NOT NULL,kind TEXT NOT NULL); CREATE TABLE IF NOT EXISTS edges(parent TEXT NOT NULL,child TEXT NOT NULL,PRIMARY KEY(parent,child));')
    def close(self):self.db.close()
    def path(self,relative):
        r=Path(relative)
        if r.is_absolute() or '..' in r.parts or r.name.startswith('.sonar-retention'):raise SonarError('PATH_ESCAPE','Invalid managed artifact path')
        p=self.root/r
        if any(x.is_symlink() for x in (p,*p.parents)):raise SonarError('PATH_ESCAPE','Artifact symlink denied')
        if not p.resolve().is_relative_to(self.root):raise SonarError('PATH_ESCAPE','Artifact outside storage')
        return p
    def register(self,relative,expires,kind='artifact',parents=()):
        expiry=timestamp(expires);p=self.path(relative)
        if not p.is_file() or p.stat().st_size>32_000_000:raise SonarError('INPUT_LIMIT','Bounded file required')
        if expiry<=datetime.now(timezone.utc):raise SonarError('EXPIRED','Cannot register expired evidence')
        if kind not in {'artifact','bundle_manifest','derived_report','case_export','training_candidate','encrypted_original','key'}:raise SonarError('RETENTION_INVALID','Unknown artifact kind')
        for parent in parents:
            row=self.db.execute('SELECT expires,state FROM artifacts WHERE id=?',(parent,)).fetchone()
            if not row or row[1]!='active' or timestamp(row[0])<=datetime.now(timezone.utc):raise SonarError('REVOKED','Parent unavailable')
            expiry=min(expiry,timestamp(row[0]))
        sha=digest(p);aid=hashlib.sha256((str(p.relative_to(self.root))+'\0'+sha).encode()).hexdigest()
        old=self.db.execute('SELECT id,state FROM artifacts WHERE path=?',(str(p.relative_to(self.root)),)).fetchone()
        if old and (old[0]!=aid or old[1]!='active'):raise SonarError('LINEAGE_CONFLICT','Do not replace or revive registered artifacts')
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO artifacts VALUES(?,?,?,?,?,?)',(aid,str(p.relative_to(self.root)),sha,expiry.isoformat(),'active',kind))
            for parent in parents:self.db.execute('INSERT OR IGNORE INTO edges VALUES(?,?)',(parent,aid))
        return {'id':aid,'expires':expiry.isoformat(),'kind':kind}
    def plan(self,revoke=(),now=None):
        now=now or datetime.now(timezone.utc);rows=self.db.execute('SELECT id,path,sha,expires,state,kind FROM artifacts').fetchall();ids={r[0] for r in rows}
        if not set(revoke)<=ids:raise SonarError('ARTIFACT_NOT_FOUND','Revocation references unknown artifact')
        affected=set(revoke)|{r[0] for r in rows if timestamp(r[3])<=now or r[4]!='active'}
        edges=self.db.execute('SELECT parent,child FROM edges').fetchall()
        while True:
            added={c for p,c in edges if p in affected}-affected
            if not added:break
            affected|=added
        entries=[{'id':r[0],'path':r[1],'sha256':r[2],'kind':r[5]} for r in rows if r[0] in affected];entries.sort(key=lambda x:x['id'])
        return {'entries':entries,'plan_sha256':hashlib.sha256(json.dumps(entries,sort_keys=True).encode()).hexdigest(),'revocations':list(revoke),'trained_weights_erased':False}
    def apply(self,plan_hash,revoke=()):
        plan=self.plan(revoke)
        if plan['plan_sha256']!=plan_hash:raise SonarError('PLAN_CHANGED','Review current retention plan')
        # Validate ALL paths before tombstoning/deletion. Changed data is never removed.
        for row in plan['entries']:
            p=self.path(row['path'])
            if p.exists() and (not p.is_file() or digest(p)!=row['sha256']):raise SonarError('EVIDENCE_CHANGED','Refuse to delete changed artifact')
        with self.db:
            for row in plan['entries']:self.db.execute("UPDATE artifacts SET state='revoked' WHERE id=?",(row['id'],))
        deleted=[];failed=[]
        for row in plan['entries']:
            try:
                p=self.path(row['path'])
                if p.exists():
                    if digest(p)!=row['sha256']:raise OSError('Changed during purge')
                    p.unlink()
                deleted.append(row['id'])
            except (OSError,SonarError):failed.append(row['id'])
        return {'deleted':deleted,'failed':failed,'tombstoned':len(plan['entries']),'trained_weights_erased':False,'secure_erasure_claimed':False}

def check_managed(path):
    """Read-only gate shared by bundle loading and derived-data consumers."""
    p=Path(path).resolve()
    for root in p.parents:
        dbpath=root/'.sonar-retention.sqlite'
        if not dbpath.exists():continue
        if dbpath.is_symlink():raise SonarError('PATH_ESCAPE','Registry symlink denied')
        db=sqlite3.connect(dbpath.as_uri()+'?mode=ro',uri=True)
        try:row=db.execute('SELECT state,expires,sha FROM artifacts WHERE path=?',(str(p.relative_to(root)),)).fetchone()
        finally:db.close()
        if row:
            if row[0]!='active':raise SonarError('REVOKED','Evidence lineage revoked')
            if timestamp(row[1])<=datetime.now(timezone.utc):raise SonarError('EXPIRED','Evidence lineage expired')
            if not p.is_file() or digest(p)!=row[2]:raise SonarError('EVIDENCE_CHANGED','Managed evidence differs')
        return
