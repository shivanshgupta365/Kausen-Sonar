#!/usr/bin/env python3
import json,sys,time,statistics,resource
from pathlib import Path
from datetime import datetime,timedelta,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from capture import CaptureQueue
base=Path(__file__).resolve().parents[1]
e=json.loads((base/'tests/fixtures/synthetic_event_only/events.jsonl').read_text().splitlines()[0])
results=[]
for streams in [1,5,20]:
 for mode in ['off','metadata','consented_debug']:
  now=datetime.now(timezone.utc); grant={'actor':'benchmark','approval_ref':'synthetic-test','operation':'local_capture','environment':'local_synthetic','repo_id':e['repo_id'],'call_refs':[e['call_ref']],'valid_from':(now-timedelta(seconds=1)).isoformat(),'valid_until':(now+timedelta(minutes=2)).isoformat(),'max_bytes':1000000,'data_classes':['audio']}
  q=CaptureQueue(mode,grant); durations=[];cpu=time.process_time();start=time.perf_counter()
  for n in range(500*streams):
   t=time.perf_counter_ns();q.offer(e,b'\0'*160);durations.append((time.perf_counter_ns()-t)/1000)
   if n%8==0:
    while q.take() is not None: pass
  ordered=sorted(durations)
  results.append({'synthetic_streams':streams,'mode':mode,'events':len(durations),'p50_us':statistics.median(durations),'p95_us':ordered[int(.95*len(ordered))],'p99_us':ordered[int(.99*len(ordered))],'cpu_seconds':time.process_time()-cpu,'elapsed_seconds':time.perf_counter()-start,'rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,**q.health(),'event_loop_lag':None,'live_audio_path_latency':None,'disk_rate':None})
print(json.dumps({'scope':'synthetic_producer_loop','rows':results,'limitations':['Interleaved producers, not live calls or provider capacity','No event loop/audio pipeline/disk consumer in this microbenchmark']},indent=2))
