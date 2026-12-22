import copy,json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from test_capture import event,grant
from capture import CaptureQueue,EncryptedSpool,drain
from collector import finalize
from bundles import load_bundle,validate
from sonar import SonarError
from cryptography.fernet import Fernet
class Finalization(unittest.TestCase):
    def test_complete_close_and_exact_payloads(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);s=EncryptedSpool(d/'spool',Fernet.generate_key());q=CaptureQueue('consented_debug',grant())
            for i,b in enumerate('ABCDE'):
                e=event();e.update(event_id=str(i),boundary=b,artifact_refs=[],parent_event_ids=[])
                data=bytearray(bytes([i])*8);q.offer(e,data);data[:]=b'changed!'
            receipt=q.close_receipt();self.assertFalse(q.offer(event()));drain(q,s);s.append_close(receipt)
            result=finalize(s,d/'bundle',grant());self.assertTrue(result['complete'])
            bundle=load_bundle(d/'bundle');self.assertEqual(bundle['gaps'],[])
            self.assertEqual(s.recover()['records'][2]['payload'],bytes([2])*8)
    def test_loss_missing_close_and_corruption_never_complete(self):
        for mode in ('overflow','crash','corrupt','wrong_count','duplicate_close'):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as d:
                d=Path(d);s=EncryptedSpool(d/'s',Fernet.generate_key());q=CaptureQueue('consented_debug',grant(),max_events=1)
                e=event();e['artifact_refs']=[];q.offer(e,b'x')
                if mode=='overflow':q.offer(e,b'y')
                drain(q,s);r=q.close_receipt()
                if mode=='wrong_count':r['producer_id']='different'
                if mode!='crash':s.append_close(r)
                if mode=='duplicate_close':s.append_close(r)
                if mode=='corrupt':
                    with s.path.open('ab') as f:f.write(b'partial')
                self.assertFalse(finalize(s,d/'b',grant())['complete'])
    def test_nonfinite_contract_rejected(self):
        e=event();e['attributes']['x']=float('nan')
        with self.assertRaises(SonarError):validate('event',e)
    def test_node_to_python_exact_boundary_pipeline(self):
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);key=Fernet.generate_key();(d/'key').write_bytes(key);(d/'key').chmod(0o600);(d/'grant.json').write_text(json.dumps(grant()))
            root=Path(__file__).resolve().parents[1]
            p=subprocess.run(['/usr/bin/sandbox-exec','-p','(version 1)(allow default)(deny network*)','node',str(root/'tests/exact-producer.mjs'),sys.executable,str(root/'src/collector.py'),str(d),str(root/'tests/fixtures/synthetic_event_only/events.jsonl')],capture_output=True,text=True,timeout=15)
            self.assertEqual(p.returncode,0,p.stderr);self.assertTrue(json.loads(p.stdout)['collector']['complete'])
            records=EncryptedSpool(d/'spool',key).recover()['records']
            self.assertEqual([r['payload'] for r in records],[f'exact-{b}'.encode() for b in 'ABCDE'])
            self.assertFalse(load_bundle(d/'bundle')['gaps'])
    def test_killed_collector_recovers_without_clean_close(self):
        import subprocess,base64,time
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);key=Fernet.generate_key();(d/'key').write_bytes(key);(d/'key').chmod(0o600);g=grant();(d/'grant.json').write_text(json.dumps(g))
            collector=Path(__file__).resolve().parents[1]/'src/collector.py'
            p=subprocess.Popen([sys.executable,str(collector),'--grant',str(d/'grant.json'),'--key-file',str(d/'key'),'--spool',str(d/'spool')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
            try:
                e=event();e.update(artifact_refs=[],parent_event_ids=[])
                p.stdin.write(json.dumps({'event':e,'payload':base64.b64encode(b'chunk').decode(),'producer_sequence':0,'producer_id':'killed'})+'\n');p.stdin.flush()
                end=time.monotonic()+3
                while not (d/'spool').exists() and time.monotonic()<end:time.sleep(.01)
                self.assertTrue((d/'spool').exists());p.kill();p.wait(timeout=2)
                self.assertFalse(finalize(EncryptedSpool(d/'spool',key),d/'bundle',g)['complete'])
            finally:
                if p.poll() is None:p.kill();p.wait(timeout=2)
                p.stdin.close();p.stdout.close();p.stderr.close()
