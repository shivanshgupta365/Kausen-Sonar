import { monitorEventLoopDelay, performance } from 'node:perf_hooks';
import {setTimeout as delay,setImmediate as tick} from 'node:timers/promises';
import {MetadataQueue,bindObserver,observe} from '../src/capture.mjs';
const rows=[];
for(const streams of [1,5,20])for(const enabled of [false,true])for(let repeat=0;repeat<3;repeat++){
 const owners=Array.from({length:streams},()=>({}));const queues=owners.map(()=>new MetadataQueue(256));
 if(enabled)owners.forEach((owner,i)=>bindObserver(owner,queues[i]));
 const lag=monitorEventLoopDelay({resolution:1});lag.enable();await delay(5);
 const durations=[];const cpu=process.cpuUsage();const start=performance.now();
 for(let frame=0;frame<200;frame++){
  for(const owner of owners){const t=process.hrtime.bigint();observe(owner,'A','provider_rx',{bytes:160});durations.push(Number(process.hrtime.bigint()-t)/1000);}
  for(const q of queues)while(q.take());
  await tick();
 }
 await delay(5);lag.disable();durations.sort((a,b)=>a-b);
 const used=process.cpuUsage(cpu);
 rows.push({streams,enabled,repeat,events:durations.length,p50_us:durations[Math.floor(durations.length*.5)],p95_us:durations[Math.floor(durations.length*.95)],p99_us:durations[Math.floor(durations.length*.99)],event_loop_p99_ms:lag.percentile(99)/1e6,cpu_us:used.user+used.system,rss_bytes:process.memoryUsage().rss,elapsed_ms:performance.now()-start,dropped:queues.reduce((n,q)=>n+q.dropped,0),live_audio_latency:null,disk_rate:null});
}
console.log(JSON.stringify({scope:'synthetic_node_metadata_observer',rows,limitations:['No live provider/audio pipeline','No storage consumer in hot-path benchmark','No live capacity claim']},null,2));
