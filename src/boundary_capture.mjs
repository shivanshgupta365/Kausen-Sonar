// Exact-boundary local synthetic adapter. The hot path only makes bounded owned copies.
// No automatic host binding, model calls, disk, sockets, provider control or secret access.
import { once } from 'node:events';
const boundaries=['A','B','C','D','E'];
const fields=['schema_version','event_id','repo_id','deployment_revision','call_ref','attempt_id','stream_id','turn_id','boundary','kind','origin','clock','adapter','artifact_refs','parent_event_ids','attributes','media'];
export class BoundaryCapture {
  constructor({mode='off', grant, producerId='node-producer', maxEvents=256, maxBytes=1_000_000, scope={}}={}) {
    if (!['off','metadata','consented_debug'].includes(mode) || !Number.isInteger(maxEvents) || maxEvents<1 || !Number.isInteger(maxBytes) || maxBytes<1) throw Error('Invalid capture configuration');
    Object.assign(this,{mode,grant:grant?structuredClone(grant):null,producerId,maxEvents,maxBytes,scope:structuredClone(scope)});
    this.items=[];this.bytes=0;this.sequence=0;this.closed=false;this.transportFailed=false;this.rejected=0;
    this.counts=Object.fromEntries(boundaries.map(b=>[b,{attempted:0,accepted:0,dropped:0}]));
  }
  allowed(event) {
    const g=this.grant,now=Date.now();
    return g && g.environment==='local_synthetic' && g.operation==='local_capture' && g.actor && g.approval_ref &&
      /(?:Z|[+-]\d\d:\d\d)$/.test(g.valid_from) && /(?:Z|[+-]\d\d:\d\d)$/.test(g.valid_until) &&
      Date.parse(g.valid_from)<=now && now<Date.parse(g.valid_until) && g.repo_id===event.repo_id && g.call_refs?.length===1 && g.call_refs[0]===event.call_ref &&
      event.origin==='synthetic' && g.max_bytes>0;
  }
  offer(event,payload=null) {
    if (this.mode==='off' || this.closed) return false;
    let c;
    try {
      if (!this.allowed(event) || !boundaries.includes(event.boundary) || this.scope[event.boundary]==='not_applicable' || this.scope[event.boundary]==='unknown') {this.rejected++;return false;}
      c=this.counts[event.boundary];c.attempted++; const seq=this.sequence++;
      if (payload!==null && (!Buffer.isBuffer(payload) || payload.length>64000)) throw Error('Bounded Buffer required');
      // Data objects supplied by a trusted adapter; raw provider objects are payload bytes, not attributes.
      const copy={};for(const key of fields)if(key in event)copy[key]=event[key];
      let raw=JSON.stringify(copy);if(raw.length>64000)throw Error('Event budget');
      const owned=JSON.parse(raw);
      if(this.mode==='metadata') {
        owned.attributes=Object.fromEntries(Object.entries(owned.attributes||{}).filter(([k,v])=>['sample_count','sequence','queued_bytes','dropped_bytes','is_final','cancelled','format_valid'].includes(k) && (typeof v==='boolean'||(typeof v==='number'&&Number.isFinite(v)))));
        payload=null;
      } else if (!this.grant.data_classes?.includes('audio')) throw Error('Content scope required');
      const size=Buffer.byteLength(raw)+(payload?.length||0);
      if(this.transportFailed || this.items.length>=this.maxEvents || this.bytes+size>Math.min(this.maxBytes,this.grant.max_bytes))throw Error('Queue unavailable');
      this.items.push({item:{event:owned,payload:payload===null?null:Buffer.from(payload),producer_sequence:seq,producer_id:this.producerId},size});
      this.bytes+=size;c.accepted++;return true;
    } catch {if(c)c.dropped++;return false;}
  }
  take(){const x=this.items.shift();if(!x)return null;this.bytes-=x.size;return x.item;}
  close(){
    this.closed=true;const values=Object.values(this.counts),sum=k=>values.reduce((n,c)=>n+c[k],0);
    return {version:1,closed:true,producer_id:this.producerId,repo_id:this.grant.repo_id,call_ref:this.grant.call_refs[0],attempted:sum('attempted'),accepted:sum('accepted'),dropped:sum('dropped'),boundaries:Object.fromEntries(boundaries.map(b=>[b,{...this.counts[b],applicability:this.scope[b]||'instrumented',reason:'Explicit synthetic boundary instrumentation scope'}]))};
  }
  health(){return {queued_events:this.items.length,queued_bytes:this.bytes,dropped_events:Object.values(this.counts).reduce((n,c)=>n+c.dropped,0),transport_failed:this.transportFailed,rejected:this.rejected};}
}
// Call outside the media callback. Backpressure is awaited only by this diagnostic task.
// Finite drain timeout prevents shutdown from waiting on a lost/slow collector.
export async function drainToCollector(capture,writable,{timeoutMs=1000,close=false}={}) {
  const deadline=Date.now()+timeoutMs;let written=0;
  async function write(value){
    if(writable.destroyed)throw Error('Collector down');
    if(!writable.write(JSON.stringify(value)+'\n')) {
      const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),Math.max(1,deadline-Date.now()));
      try{await once(writable,'drain',{signal:controller.signal});}finally{clearTimeout(timer);}
    }
    if(Date.now()>deadline)throw Error('Drain deadline');
  }
  // Catch asynchronous pipe errors even when write() initially returned true.
  const onError=()=>{capture.transportFailed=true;};writable.on('error',onError);
  try {
    let item;while((item=capture.take())!==null){await write({...item,payload:item.payload?.toString('base64')??null});written++;}
    if(close){await write({close:capture.close()});writable.end();}
    return {written,transport_failed:capture.transportFailed};
  }catch{capture.transportFailed=true;return {written,transport_failed:true};}
  finally { // Keep a harmless listener until the pipe closes; an EPIPE must not crash the bridge.
    writable.once('close',()=>writable.removeListener('error',onError));
  }
}
