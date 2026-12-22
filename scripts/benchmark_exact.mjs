import {monitorEventLoopDelay,performance} from 'node:perf_hooks';
import {setImmediate as tick,setTimeout as delay} from 'node:timers/promises';
import {BoundaryCapture} from '../src/boundary_capture.mjs';
const rows=[];
for(const streams of [1,5,20])for(const mode of ['off','consented_debug'])for(let repetition=0;repetition<3;repetition++){
 const grant={actor:'benchmark',approval_ref:'synthetic-only',environment:'local_synthetic',operation:'local_capture',valid_from:new Date(Date.now()-1000).toISOString(),valid_until:new Date(Date.now()+60000).toISOString(),repo_id:'synthetic',data_classes:['audio'],max_bytes:1000000};
 const queues=Array.from({length:streams},(_,i)=>new BoundaryCapture({mode,grant:{...grant,call_refs:[`call-${i}`]}}));
 const lag=monitorEventLoopDelay({resolution:1});lag.enable();await delay(4);const durations=[],pathTimes=[];const cpu=process.cpuUsage();let bytes=0,frames=0;
 for(let frame=0;frame<500;frame++){
  for(let i=0;i<streams;i++){
   const payload=Buffer.alloc(160,frame%255);const event={schema_version:'1.0',origin:'synthetic',repo_id:'synthetic',call_ref:`call-${i}`,boundary:'A',kind:'provider_rx',event_id:`${i}-${frame}`,attributes:{sequence:frame}};
   const pathStart=performance.now();const start=process.hrtime.bigint();queues[i].offer(event,payload);durations.push(Number(process.hrtime.bigint()-start)/1000);
   // Original synthetic bridge operation is identical off/on. No actual telephony latency claim.
   bytes+=payload.length;frames++;pathTimes.push((performance.now()-pathStart)*1000);
  }
  for(const q of queues)while(q.take());await tick();
 }
 await delay(4);lag.disable();durations.sort((a,b)=>a-b);pathTimes.sort((a,b)=>a-b);const used=process.cpuUsage(cpu);
 rows.push({streams,mode,repetition,frames,bytes,hook_p50_us:durations[Math.floor(frames*.5)],hook_p95_us:durations[Math.floor(frames*.95)],hook_p99_us:durations[Math.floor(frames*.99)],synthetic_audio_callback_p99_us:pathTimes[Math.floor(frames*.99)],event_loop_p99_ms:lag.percentile(99)/1e6,cpu_us:used.user+used.system,rss_bytes:process.memoryUsage().rss,dropped_events:queues.reduce((n,q)=>n+q.health().dropped_events,0)});
}
console.log(JSON.stringify({scope:'synthetic_exact_boundary_callback',rows,threshold_predeclared:false,live_audio_latency:null,limitations:['Same-process synthetic frames; no provider or live capacity claim','Storage measured separately off the media callback']},null,2));
