import test from 'node:test';import assert from 'node:assert/strict';import {Writable} from 'node:stream';
import {BoundaryCapture,drainToCollector} from '../src/boundary_capture.mjs';
const grant={actor:'fixture',approval_ref:'fixture',environment:'local_synthetic',operation:'local_capture',valid_from:new Date(Date.now()-1000).toISOString(),valid_until:new Date(Date.now()+60000).toISOString(),repo_id:'r',call_refs:['c'],data_classes:['audio'],max_bytes:100000};
const event={boundary:'A',repo_id:'r',call_ref:'c',origin:'synthetic',attributes:{text:'not metadata',sequence:2}};
test('off, disallowed, queue ownership and overload preserve application bytes',()=>{
 const bytes=Buffer.from('original');assert.equal(new BoundaryCapture().offer(event,bytes),false);
 const q=new BoundaryCapture({mode:'consented_debug',grant,maxEvents:1});assert(q.offer(event,bytes));bytes.fill(0);
 assert(!q.offer(event,bytes));assert.equal(q.take().payload.toString(),'original');assert.equal(q.close().dropped,1);
 assert(!new BoundaryCapture({mode:'consented_debug',grant}).offer({...event,call_ref:'other'},bytes));
 const meta=new BoundaryCapture({mode:'metadata',grant});meta.offer(event,bytes);const item=meta.take();assert.equal(item.payload,null);assert.deepEqual(item.event.attributes,{sequence:2});
});
test('slow or dead collector has finite shutdown and does not block offer',async()=>{
 for(const dead of [false,true]){
 const q=new BoundaryCapture({mode:'consented_debug',grant});q.offer(event,Buffer.from('x'));
 const pipe=new Writable({highWaterMark:1,write(_c,_e,_cb){}});if(dead)pipe.destroy();
 const start=performance.now();const r=await drainToCollector(q,pipe,{close:true,timeoutMs:30});
 assert(r.transport_failed);assert(performance.now()-start<1000);assert(!q.offer(event,Buffer.from('x')));pipe.destroy();
 }
});
test('concurrent calls and reconnect streams retain independent identities',()=>{
 const q1=new BoundaryCapture({mode:'consented_debug',grant}),q2=new BoundaryCapture({mode:'consented_debug',grant:{...grant,call_refs:['d']}});
 for(let i=0;i<10;i++){q1.offer({...event,stream_id:`s${i%2}`,attempt_id:`a${i%2}`},Buffer.from('one'));q2.offer({...event,call_ref:'d'},Buffer.from('two'));}
 for(let i=0;i<10;i++){assert.equal(q1.take().event.attempt_id,`a${i%2}`);assert.equal(q2.take().payload.toString(),'two');}
});
