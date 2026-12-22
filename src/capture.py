"""Bounded opt-in capture queue and encrypted local spool. No live wiring."""
import base64, hashlib, json, os, queue, threading, time
from datetime import datetime, timezone
from pathlib import Path
from bundles import validate
from sonar import SonarError

# Only these typed values can survive metadata capture. Arbitrary strings never do.
METRICS={'queued_bytes','dropped_bytes','sample_count','sequence','is_final','cancelled','speculative','capture_gap','format_valid'}

def permission_valid(grant, repo, call, now=None):
    now=now or datetime.now(timezone.utc)
    try:
        start=datetime.fromisoformat(grant['valid_from'].replace('Z','+00:00')); end=datetime.fromisoformat(grant['valid_until'].replace('Z','+00:00'))
        return start.tzinfo is not None and end.tzinfo is not None and start<=now<end and grant['repo_id']==repo and call in grant['call_refs'] and grant['operation']=='local_capture' and grant['environment']=='local_synthetic' and grant['actor'] and grant['approval_ref'] and grant['max_bytes']>0
    except (KeyError,TypeError,ValueError): return False

class CaptureQueue:
    def __init__(self, mode='off', grant=None, max_events=256, max_bytes=1_000_000):
        if mode not in {'off','metadata','consented_debug'}: raise ValueError('Unknown capture mode')
        self.mode=mode; self.grant=grant; self.queue=queue.Queue(max_events); self.max_bytes=max_bytes
        self.bytes=0; self.dropped_events=0; self.dropped_bytes=0; self.lock=threading.Lock(); self.sequence=0; self.attempted={b:0 for b in 'ABCDE'}; self.accepted={b:0 for b in 'ABCDE'}; self.closed=False
    def offer(self,event,payload=None):
        """Never wait on queue, locks, network or disk. Own bytes before returning."""
        if self.mode=='off' or self.closed: return False
        if not self.lock.acquire(blocking=False):
            self.dropped_events+=1
            return False
        try:
            if not isinstance(event,dict) or not permission_valid(self.grant,event.get('repo_id'),event.get('call_ref')): return False
            if event.get('boundary') not in self.attempted: return False
            self.attempted[event['boundary']]+=1
            sequence=self.sequence; self.sequence+=1
            # Copy bounded JSON plus payload; producer-owned mutable buffers cannot mutate evidence.
            raw=json.dumps(event,separators=(',',':')).encode()
            if len(raw)>64000 or (payload is not None and len(payload)>64000): self.dropped_events+=1; return False
            e=json.loads(raw)
            if self.mode=='metadata':
                e['attributes']={k:v for k,v in e.get('attributes',{}).items() if k in METRICS and isinstance(v,(int,float,bool))}
                payload=None
            if self.mode=='consented_debug' and 'audio' not in self.grant.get('data_classes',[]): return False
            item={'event':e,'payload':bytes(payload) if payload is not None else None,'producer_sequence':sequence,'producer_id':'python-queue'}
            size=len(raw)+(len(payload) if payload is not None else 0)
            if self.bytes+size>min(self.max_bytes,self.grant['max_bytes']) or self.queue.full():
                self.dropped_events+=1; self.dropped_bytes+=size; return False
            self.accepted[e['boundary']]+=1; self.bytes+=size; self.queue.put_nowait((item,size)); return True
        except (TypeError,ValueError,queue.Full): self.dropped_events+=1; return False
        finally: self.lock.release()
    def close_receipt(self):
        self.closed=True
        return {'version':1,'closed':True,'unaccounted_loss':self.dropped_events>sum(self.attempted.values())-sum(self.accepted.values()),'producer_id':'python-queue','repo_id':self.grant['repo_id'],'call_ref':self.grant['call_refs'][0],'attempted':sum(self.attempted.values()),'accepted':sum(self.accepted.values()),'dropped':sum(self.attempted.values())-sum(self.accepted.values()),'boundaries':{b:{'applicability':'instrumented','reason':'Explicit local queue capture scope','attempted':self.attempted[b],'accepted':self.accepted[b],'dropped':self.attempted[b]-self.accepted[b]} for b in 'ABCDE'}}
    def take(self):
        try: item,size=self.queue.get_nowait()
        except queue.Empty: return None
        with self.lock: self.bytes-=size
        return item
    def health(self):
        return {'queued_events':self.queue.qsize(),'queued_bytes':self.bytes,'dropped_events':self.dropped_events,'dropped_bytes':self.dropped_bytes,'complete':self.dropped_events==0}

class EncryptedSpool:
    """Append-only Fernet records; key supplied by caller, never persisted here."""
    def __init__(self,path,key,quota=8_000_000):
        from cryptography.fernet import Fernet
        self.cipher=Fernet(key); self.path=Path(path); self.quota=quota
        self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        if self.path.is_symlink(): raise SonarError('PATH_ESCAPE','Spool symlink denied')
    def append(self,item):
        validate('event',item['event'])
        value={**item,'payload':base64.b64encode(item['payload']).decode() if item['payload'] is not None else None}
        token=self.cipher.encrypt(json.dumps(value,separators=(',',':')).encode())+b'\n'
        if (self.path.stat().st_size if self.path.exists() else 0)+len(token)>self.quota: raise SonarError('SPOOL_FULL','Diagnostic spool quota reached')
        fd=os.open(self.path,os.O_WRONLY|os.O_CREAT|os.O_APPEND|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'ab') as f: f.write(token); f.flush(); os.fsync(f.fileno())
    def append_close(self,receipt):
        from finalization import validate_receipt
        token=self.cipher.encrypt(json.dumps({'close':validate_receipt(receipt)},allow_nan=False).encode())+b'\n'
        if (self.path.stat().st_size if self.path.exists() else 0)+len(token)>self.quota: raise SonarError('SPOOL_FULL','Diagnostic spool quota reached')
        fd=os.open(self.path,os.O_WRONLY|os.O_CREAT|os.O_APPEND|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'ab') as f: f.write(token);f.flush();os.fsync(f.fileno())
    def recover(self):
        from retention import check_managed
        check_managed(self.path)
        if self.path.stat().st_size>self.quota: raise SonarError('SPOOL_FULL','Spool exceeds budget')
        result=[]; closes=[]; closed=set(); corrupt=False
        for line in self.path.read_bytes().splitlines(keepends=True):
            try:
                if not line.endswith(b'\n'): raise ValueError('Partial append')
                v=json.loads(self.cipher.decrypt(line.strip()))
                if 'close' in v:
                    from finalization import validate_receipt
                    receipt=validate_receipt(v['close'])
                    if receipt['producer_id'] in closed:corrupt=True
                    closed.add(receipt['producer_id']);closes.append(receipt); continue
                validate('event',v['event'])
                if v.get('producer_id','legacy') in closed:corrupt=True
                v['payload']=base64.b64decode(v['payload'],validate=True) if v['payload'] is not None else None
                result.append(v)
            except Exception: corrupt=True
        return {'records':result,'receipts':closes,'complete':not corrupt,'corrupt_or_partial':corrupt}

def drain(capture,spool):
    written=failed=0
    while (item:=capture.take()) is not None:
        try: spool.append(item); written+=1
        except Exception: failed+=1
    return {'written':written,'failed':failed,'complete':failed==0 and capture.health()['complete']}
