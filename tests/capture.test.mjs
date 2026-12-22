import test from 'node:test';
import assert from 'node:assert/strict';
import {observe,bindObserver,MetadataQueue} from '../src/capture.mjs';
test('disabled, unavailable/full observers preserve synthetic bridge output',()=>{
 const a={}, b={}, q=new MetadataQueue(1), payload=Buffer.from([1,2,3]);
 const forward=(owner,data)=>{observe(owner,'A','provider_rx',{bytes:data.length}); return Buffer.from(data);};
 assert.deepEqual(forward(a,payload),payload);
 bindObserver(a,q); assert.deepEqual(forward(a,payload),payload);
 assert.deepEqual(forward(a,payload),payload); assert.equal(q.dropped,1);
 bindObserver(b,{offer(){throw Error('collector down');}}); assert.deepEqual(forward(b,payload),payload);
 assert.equal(q.items.length,1);
});
test('metadata minimization and independent sessions',()=>{
 const a={},b={},qa=new MetadataQueue(),qb=new MetadataQueue(); bindObserver(a,qa);bindObserver(b,qb);
 observe(a,'D','turn_commit',{bytes:2,text:'private'});observe(b,'A','provider_rx',{bytes:3});
 assert.equal(qa.take().metrics.bytes,2);assert.equal(qb.take().metrics.bytes,3);
 assert.equal(observe({},'C','event',{text:'private'}),false);
});
