import {spawn} from 'node:child_process';
import {readFileSync} from 'node:fs';
import {BoundaryCapture,drainToCollector} from '../src/boundary_capture.mjs';
const [python,collector,dir,eventFile]=process.argv.slice(2);
const grant=JSON.parse(readFileSync(`${dir}/grant.json`)),template=JSON.parse(readFileSync(eventFile,'utf8').split('\n')[0]);
const proc=spawn(python,[collector,'--grant',`${dir}/grant.json`,'--key-file',`${dir}/key`,'--spool',`${dir}/spool`,'--finalize',`${dir}/bundle`],{stdio:['pipe','pipe','pipe']});
let stdout='',stderr='';proc.stdout.on('data',x=>stdout+=x);proc.stderr.on('data',x=>stderr+=x);
const done=new Promise(resolve=>proc.on('close',code=>resolve(code)));
const q=new BoundaryCapture({mode:'consented_debug',grant});
for(const [i,b] of [...'ABCDE'].entries()){
 const e=structuredClone(template);Object.assign(e,{event_id:`event-${i}`,boundary:b,kind:['provider_rx','client_submitted','final_observed','turn_finalized','audio_generated'][i],artifact_refs:['originals.fernet'],parent_event_ids:[]});
 const data=Buffer.from(`exact-${b}`);if(!q.offer(e,data))throw Error('Offer failed');data.fill(0);e.kind='mutated';
}
const health=await drainToCollector(q,proc.stdin,{close:true,timeoutMs:5000});
const code=await done;if(code!==0)throw Error(stderr);
process.stdout.write(JSON.stringify({health,collector:JSON.parse(stdout)}));
