import copy,json,sys,tempfile,unittest
from pathlib import Path
from datetime import datetime,timedelta,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from bundles import load_bundle
from capture import CaptureQueue,EncryptedSpool,drain
from sonar import SonarError
FIXTURE=Path(__file__).parent/'fixtures/synthetic_event_only'

def event(): return json.loads((FIXTURE/'events.jsonl').read_text().splitlines()[0])
def grant():
    now=datetime.now(timezone.utc)
    return {'actor':'synthetic-test','approval_ref':'isolated-fixture','operation':'local_capture','environment':'local_synthetic','repo_id':'synthetic-project-01','call_refs':['synthetic-call-01'],'valid_from':(now-timedelta(seconds=1)).isoformat(),'valid_until':(now+timedelta(minutes=1)).isoformat(),'max_bytes':100000,'data_classes':['audio']}

class Capture(unittest.TestCase):
    def test_bundle_integrity(self):
        self.assertEqual(len(load_bundle(FIXTURE)['events']),4)
        import shutil
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bundle'; shutil.copytree(FIXTURE,p)
            with (p/'events.jsonl').open('a') as f: f.write('{}')
            with self.assertRaises(SonarError): load_bundle(p)
    def test_queue_ownership_quota_privacy(self):
        q=CaptureQueue('consented_debug',grant(),max_events=1)
        data=bytearray(b'original'); e=event()
        self.assertTrue(q.offer(e,data)); data[:]=b'mutated!'; e['kind']='changed'
        self.assertFalse(q.offer(event(),b'x')); self.assertFalse(q.health()['complete'])
        item=q.take(); self.assertEqual(item['payload'],b'original'); self.assertEqual(item['event']['kind'],'partial_observed')
        q=CaptureQueue('metadata',grant()); e=event(); e['attributes']={'text':'patient secret','queued_bytes':3}
        self.assertTrue(q.offer(e,b'private')); item=q.take()
        self.assertIsNone(item['payload']); self.assertNotIn('secret',json.dumps(item))
        self.assertFalse(CaptureQueue().offer(event()))
        self.assertFalse(CaptureQueue('metadata').offer(event()))
    def test_encryption_crash_disk_full(self):
        from cryptography.fernet import Fernet
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'spool'; key=Fernet.generate_key(); spool=EncryptedSpool(p,key)
            q=CaptureQueue('consented_debug',grant()); q.offer(event(),b'secret-audio')
            self.assertTrue(drain(q,spool)['complete']); self.assertNotIn(b'secret-audio',p.read_bytes())
            self.assertEqual(spool.recover()['records'][0]['payload'],b'secret-audio')
            with p.open('ab') as f: f.write(b'partial')
            self.assertFalse(spool.recover()['complete'])
            self.assertFalse(EncryptedSpool(p,Fernet.generate_key()).recover()['complete'])
            q.offer(event(),b'data'); self.assertFalse(drain(q,EncryptedSpool(Path(d)/'full',key,quota=1))['complete'])

class CollectorProcess(unittest.TestCase):
    def test_process_bundle_and_payload_replay(self):
        import subprocess,base64
        from cryptography.fernet import Fernet
        from investigate import replay_payload
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);key=d/'key';key.write_bytes(Fernet.generate_key());key.chmod(0o600)
            g=grant();g['max_bytes']=1000000;(d/'grant.json').write_text(json.dumps(g))
            e=event();e.update(boundary='B',artifact_refs=[])
            record={'event':e,'payload':base64.b64encode(b'exact bytes').decode(),'producer_sequence':0}
            proc=subprocess.run([sys.executable,str(Path(__file__).resolve().parents[1]/'src/collector.py'),'--grant',str(d/'grant.json'),'--key-file',str(key),'--spool',str(d/'spool'),'--finalize',str(d/'bundle')],input=json.dumps(record)+'\n',text=True,capture_output=True,check=True,timeout=10)
            b=load_bundle(d/'bundle');self.assertEqual(b['manifest']['coverage']['B']['status'],'partial')
            original=EncryptedSpool(d/'spool',key.read_bytes()).recover()['records']
            self.assertEqual(replay_payload(original)['chunks'][0]['size'],11)
