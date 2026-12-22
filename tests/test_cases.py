import sys,tempfile,os,subprocess,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from cases import Cases
from sonar import SonarError
FIXTURE=Path(__file__).parent/'fixtures/synthetic_event_only'

class Memory(unittest.TestCase):
    def test_persistence_review_isolation_stale_revoke(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'KAUSEN_SONAR_DATA':str(Path(d)/'data')}):
            repo=Path(d)/'repo';repo.mkdir();subprocess.run(['git','init','-q',repo],check=True)
            c=Cases(repo); item=c.receive(FIXTURE,split='development'); cid=item['case_id']
            with self.assertRaises(SonarError): c.transition(cid,'APPROVED_FOR_REUSE','r','a')
            for state in ['INVESTIGATED','REVIEWED','VERIFIED','APPROVED_FOR_REUSE']: c.transition(cid,state,'test-reviewer','fixture-reuse')
            c.close(); c=Cases(repo); self.assertEqual(len(c.retrieve()),1)
            other=Path(d)/'other';other.mkdir();subprocess.run(['git','init','-q',other],check=True)
            other_cases=Cases(other);self.assertEqual(other_cases.retrieve(),[]);other_cases.close()
            (repo/'new.py').write_text('changed=True')
            self.assertEqual(c.retrieve(),[])
            c.transition(cid,'QUARANTINED'); self.assertFalse(c.get(cid)['training_eligible'])
            c.delete(cid)
            with self.assertRaises(SonarError): c.get(cid)
            self.assertEqual(c.db.execute('SELECT count(*) FROM history').fetchone()[0],0); c.close()
    def test_holdout_never_retrieved(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'KAUSEN_SONAR_DATA':str(Path(d)/'data')}):
            r=Path(d)/'repo';r.mkdir();subprocess.run(['git','init','-q',r],check=True)
            c=Cases(r); cid=c.receive(FIXTURE,split='holdout')['case_id']
            for s in ['INVESTIGATED','REVIEWED','VERIFIED']: c.transition(cid,s,'test')
            with self.assertRaises(SonarError): c.transition(cid,'APPROVED_FOR_REUSE','test','yes')
            self.assertEqual(c.retrieve(),[]); c.close()
    def test_selected_scope_avoids_generic_scan_and_stales(self):
        from context_index import index_selected
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'KAUSEN_SONAR_DATA':str(Path(d)/'data')}):
            repo=Path(d)/'repo';repo.mkdir();subprocess.run(['git','init','-q',repo],check=True)
            (repo/'voice.py').write_text('voice=True');(repo/'unrelated.py').write_text('unrelated=True')
            index_selected(repo,['voice.py']);c=Cases(repo)
            with patch('sonar.scan',side_effect=AssertionError('Generic scan outside selected scope')):
                first=c.fingerprint();(repo/'unrelated.py').write_text('changed=True');self.assertEqual(first,c.fingerprint());(repo/'voice.py').write_text('voice=False');self.assertNotEqual(first,c.fingerprint())
            c.close()
