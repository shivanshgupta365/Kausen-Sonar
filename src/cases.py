"""Repository-scoped case state machine. Not a model trainer."""
import hashlib,json,os,sqlite3
from datetime import datetime,timezone
from pathlib import Path
from sonar import SonarError,identity,repo_root,_store_dir
from bundles import validate,load_bundle
from investigate import diagnose,replay_events

STATES={'RECEIVED':{'INVESTIGATED','QUARANTINED'},'INVESTIGATED':{'REVIEWED','INCONCLUSIVE','DISPROVEN','QUARANTINED'},'REVIEWED':{'VERIFIED','INCONCLUSIVE','DISPROVEN','QUARANTINED'},'VERIFIED':{'APPROVED_FOR_REUSE','QUARANTINED'},'INCONCLUSIVE':{'QUARANTINED'},'DISPROVEN':{'QUARANTINED'},'APPROVED_FOR_REUSE':{'QUARANTINED'},'QUARANTINED':set()}
LABELS={'partial_final_commit','bridge_gate_drop','insufficient_evidence','final_commit_mismatch'}

def now(): return datetime.now(timezone.utc).isoformat()

class Cases:
    def __init__(self,repo):
        self.root=repo_root(repo); self.repo=identity(self.root); directory=_store_dir(self.repo['repo_id'])
        if directory.is_relative_to(self.root): raise SonarError('UNSAFE_STORAGE','Data must stay outside repository')
        directory.mkdir(parents=True,exist_ok=True,mode=0o700); directory.chmod(0o700)
        path=directory/'cases.sqlite3'
        if path.is_symlink(): raise SonarError('UNSAFE_STORAGE','Case-store symlink denied')
        self.db=sqlite3.connect(path); os.chmod(path,0o600); self.db.execute('PRAGMA foreign_keys=ON')
        version=self.db.execute('PRAGMA user_version').fetchone()[0]
        if version>1: raise SonarError('SCHEMA_VERSION','Newer case store unsupported')
        self.db.executescript('''CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY, group_id TEXT NOT NULL, revision TEXT, source_fingerprint TEXT, payload TEXT NOT NULL, captured_at TEXT NOT NULL, reviewed_at TEXT, adjudicated_at TEXT, bundle_path TEXT, bundle_hash TEXT);
        CREATE TABLE IF NOT EXISTS history(case_id TEXT REFERENCES cases(id) ON DELETE CASCADE, at TEXT, state TEXT, reviewer TEXT);
        CREATE VIRTUAL TABLE IF NOT EXISTS case_search USING fts5(case_id UNINDEXED,label);
        PRAGMA user_version=1;''')
    def close(self): self.db.close()
    def fingerprint(self):
        selected=_store_dir(self.repo['repo_id'])/'selected-index.json'
        if selected.is_file():
            from bundles import bounded_json
            hashes={}
            for name in bounded_json(selected)['files']:
                p=self.root/name
                if p.is_symlink() or not p.resolve().is_relative_to(self.root):raise SonarError('PATH_ESCAPE','Selected source escaped root')
                hashes[name]=hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() and p.stat().st_size<=256000 else None
            return hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
        from sonar import scan
        return hashlib.sha256(json.dumps(scan(self.root)['file_hashes'],sort_keys=True).encode()).hexdigest()
    def receive(self,bundle_path,task='root_cause',split='quarantine',private_authorized=False):
        b=load_bundle(bundle_path,private_authorized); m=b['manifest']
        if m['repo_id']!=self.repo['repo_id'] and m['scope']!='synthetic_fixture': raise SonarError('REPO_SCOPE','Bundle belongs to another repository')
        if split not in {'quarantine','development','holdout'}: raise SonarError('SPLIT_SCOPE','Training intake not authorized')
        cid=hashlib.sha256((self.repo['repo_id']+b['bundle_sha256']).encode()).hexdigest()[:24]
        report=diagnose(b); label=report['findings'][0]['code']; label=label if label in LABELS else 'insufficient_evidence'
        value={'schema_version':'1.0','case_id':cid,'incident_group':m['bundle_id'],'origin':'synthetic' if m['scope']=='synthetic_fixture' else 'real_incident','repo_scope':self.repo['repo_id'],'task':task,'causal_status':'INCONCLUSIVE','case_state':'RECEIVED','task_verification':'UNREVIEWED','reuse_approval':'PENDING','training_allowed_by_scope':False,'training_eligible':False,'consent_or_license_reference':m['permission_reference'],'evidence_refs':[b['bundle_sha256']],'verification_refs':[],'reviewer_ref':None,'split':split,'target_summary':label,'excluded_from_general_memory':True}
        validate('verified_case',value)
        self.db.execute('INSERT OR IGNORE INTO cases VALUES(?,?,?,?,?,?,?,?,?,?)',(cid,m['bundle_id'],self.repo['revision'],self.fingerprint(),json.dumps(value),now(),None,None,str(Path(bundle_path).resolve()),b['bundle_sha256']))
        self.db.commit(); return self.get(cid)
    def get(self,cid):
        row=self.db.execute('SELECT payload FROM cases WHERE id=?',(cid,)).fetchone()
        if not row: raise SonarError('CASE_NOT_FOUND','No case in this repository')
        return json.loads(row[0])
    def transition(self,cid,state,reviewer=None,approval=None):
        value=self.get(cid)
        if state not in STATES[value['case_state']]: raise SonarError('STATE_TRANSITION','Invalid case transition')
        row=self.db.execute('SELECT bundle_path,bundle_hash,source_fingerprint FROM cases WHERE id=?',(cid,)).fetchone()
        if state in {'REVIEWED','VERIFIED','APPROVED_FOR_REUSE'}:
            if not reviewer or len(reviewer)>80: raise SonarError('REVIEW_REQUIRED','Explicit reviewer reference required')
            if row[2]!=self.fingerprint(): raise SonarError('STALE_CASE','Source changed since investigation')
            b=load_bundle(row[0],private_authorized=value['origin']=='real_incident')
            if b['bundle_sha256']!=row[1]: raise SonarError('EVIDENCE_CHANGED','Bundle changed since receipt')
        if state=='VERIFIED':
            # A human flag cannot manufacture historical cause. Only actual local synthetic control is supported.
            if value['origin']!='synthetic': raise SonarError('REAL_VERIFICATION_UNAVAILABLE','Real causal verification needs independent runtime evidence and review workflow')
            original=replay_events(b,False); correction=replay_events(b,True); result=diagnose(b)
            if result['findings'][0]['code']!='partial_final_commit' or original['committed_event_ids']==correction['committed_event_ids'] or result['cause_status']!='observed_boundary_divergence': raise SonarError('PROOF_REQUIRED','Supported replay with discriminating control required')
            value['verification_refs']=[hashlib.sha256(json.dumps([original,correction],sort_keys=True).encode()).hexdigest()]
            value['causal_status']='CONFIRMED'; value['task_verification']='VERIFIED_FOR_TASK'
        if state=='APPROVED_FOR_REUSE':
            if not approval or value['split'] in {'holdout','quarantine'}: raise SonarError('REUSE_DENIED','Explicit approval and non-held-out/non-quarantined split required')
            value['reuse_approval']='APPROVED'
        if state=='QUARANTINED': value['reuse_approval']='REVOKED'; value['training_eligible']=False
        if state in {'INCONCLUSIVE','DISPROVEN'}: value['causal_status']=state
        value['case_state']=state; value['reviewer_ref']=reviewer or value['reviewer_ref']; validate('verified_case',value)
        self.db.execute('UPDATE cases SET payload=?,reviewed_at=CASE WHEN ?="REVIEWED" THEN ? ELSE reviewed_at END, adjudicated_at=CASE WHEN ? IN ("VERIFIED","INCONCLUSIVE","DISPROVEN") THEN ? ELSE adjudicated_at END WHERE id=?',(json.dumps(value),state,now(),state,now(),cid))
        self.db.execute('INSERT INTO history VALUES(?,?,?,?)',(cid,now(),state,reviewer))
        self.db.execute('DELETE FROM case_search WHERE case_id=?',(cid,))
        if state=='APPROVED_FOR_REUSE': self.db.execute('INSERT INTO case_search VALUES(?,?)',(cid,value['target_summary']))
        self.db.commit(); return value
    def retrieve(self):
        fingerprint=self.fingerprint(); result=[]
        for payload,revision,fp,bundle_path,bundle_hash in self.db.execute('SELECT payload,revision,source_fingerprint,bundle_path,bundle_hash FROM cases'):
            c=json.loads(payload)
            if c['case_state']=='APPROVED_FOR_REUSE' and c['split'] not in {'holdout','quarantine'} and c['reuse_approval']=='APPROVED' and revision==self.repo['revision'] and fp==fingerprint:
                try: current=load_bundle(bundle_path,private_authorized=c['origin']=='real_incident')
                except (SonarError,OSError,ValueError): continue
                if current['bundle_sha256']==bundle_hash: result.append(c)
        return result
    def delete(self,cid):
        self.db.execute('DELETE FROM case_search WHERE case_id=?',(cid,)); self.db.execute('DELETE FROM cases WHERE id=?',(cid,)); self.db.commit()
        return {'deleted':cid,'derived_case_indexes_deleted':True,'original_bundle_deleted':False,'trained_weights_erased':False}
