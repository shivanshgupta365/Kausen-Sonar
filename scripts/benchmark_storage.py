"""Temporary encrypted spool throughput, not live bridge latency."""
import sys,json,time,tempfile,resource,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from capture import EncryptedSpool
from cryptography.fernet import Fernet
root=Path(__file__).resolve().parents[1];template=json.loads((root/'tests/fixtures/synthetic_event_only/events.jsonl').read_text().splitlines()[0]);rows=[]
with tempfile.TemporaryDirectory(prefix='sonar-storage-bench-') as d:
 for streams in (1,5,20):
  spools=[EncryptedSpool(Path(d)/f'{streams}-{i}',Fernet.generate_key()) for i in range(streams)];start=time.perf_counter();cpu=time.process_time()
  for n in range(25):
   for i,s in enumerate(spools):
    e=copy.deepcopy(template);e.update(event_id=f'{n}',call_ref=f'synthetic-{i}',artifact_refs=[],parent_event_ids=[])
    s.append({'event':e,'payload':b'\xff'*160,'producer_sequence':n,'producer_id':f'p{i}'})
  elapsed=time.perf_counter()-start;size=sum(s.path.stat().st_size for s in spools)
  rows.append({'streams':streams,'records':streams*25,'disk_bytes':size,'disk_bytes_per_second':size/elapsed,'elapsed_seconds':elapsed,'cpu_seconds':time.process_time()-cpu,'rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'recoverable_records':sum(len(s.recover()['records']) for s in spools)})
print(json.dumps({'scope':'synthetic_encrypted_spool_fsync','rows':rows,'live_capacity_verified':False},indent=2))
