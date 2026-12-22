import copy,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from bundles import load_bundle
from investigate import diagnose,replay_events,replay_payload
from sonar import SonarError
FIXTURE=Path(__file__).parent/'fixtures/synthetic_event_only'

class Investigate(unittest.TestCase):
    def test_partial_control_and_missing(self):
        b=load_bundle(FIXTURE)
        self.assertEqual(diagnose(b)['findings'][0]['code'],'partial_final_commit')
        self.assertEqual(replay_events(b,False)['committed_event_ids'],['evt-1'])
        self.assertEqual(replay_events(b,True)['committed_event_ids'],['evt-3'])
        b['events']=[b['events'][2]]
        self.assertEqual(diagnose(b)['cause_status'],'NEEDS_MORE_EVIDENCE')
    def test_gate_and_concurrency(self):
        b=load_bundle(FIXTURE); base=b['events'][0]
        a=copy.deepcopy(base); a.update(event_id='a',boundary='A',kind='provider_rx',media={'sample_count':160})
        gate=copy.deepcopy(base); gate.update(event_id='drop',boundary='B',kind='gate_drop',parent_event_ids=['a'])
        b['events']=[a,gate]
        for k in ('A','B'): b['manifest']['coverage'][k]['status']='complete'
        self.assertEqual(diagnose(b)['findings'][0]['code'],'bridge_gate_drop')
        gate['call_ref']='other'
        self.assertEqual(diagnose(b)['cause_status'],'NEEDS_MORE_EVIDENCE')
    def test_payload_and_clock(self):
        b=load_bundle(FIXTURE); e=copy.deepcopy(b['events'][0]); e['boundary']='B'; e['media']=None
        result=replay_payload([{'event':e,'payload':b'abc'}])
        self.assertEqual(result['chunks'][0]['size'],3)
        e2=copy.deepcopy(e); e2['clock']['clock_domain']='other'
        with self.assertRaises(SonarError): replay_payload([{'event':e,'payload':b'a'},{'event':e2,'payload':b'b'}])
    def test_reconciled_speculation_is_not_defect(self):
        b=load_bundle(FIXTURE); e=copy.deepcopy(b['events'][0]); e.update(event_id='fix',kind='turn_corrected',parent_event_ids=['evt-4'])
        b['events'].append(e)
        self.assertEqual(diagnose(b)['cause_status'],'NEEDS_MORE_EVIDENCE')
    def test_clock_ambiguity_abstains(self):
        b=load_bundle(FIXTURE); b['events'][2]['clock']['clock_domain']='another-process'
        self.assertEqual(diagnose(b)['cause_status'],'NEEDS_MORE_EVIDENCE')
    def test_supplied_diagnosis_schema(self):
        from reporting import report,markdown
        from bundles import validate
        b=load_bundle(FIXTURE);r=report(b);validate('diagnosis',r)
        self.assertFalse(r['learning_eligible']);self.assertIn('**Cause status:**',markdown(b))
    def test_original_timing_and_cancellation(self):
        import threading
        b=load_bundle(FIXTURE);e=copy.deepcopy(b['events'][0]);e['boundary']='B';e['media']=None
        f=copy.deepcopy(e);f['clock']['monotonic_ns']+=2_000_000
        r=replay_payload([{'event':e,'payload':b'a'},{'event':f,'payload':b'b'}],timing='original')
        self.assertEqual(r['chunks'][1]['offset_ns'],2_000_000)
        self.assertGreaterEqual(r['chunks'][1]['scheduling_error_ns'],0)
        cancelled=threading.Event();cancelled.set()
        with self.assertRaises(SonarError):replay_payload([{'event':e,'payload':b'a'}],cancel=cancelled)
    def test_identical_final_and_unknown_contract_do_not_accuse(self):
        b=load_bundle(FIXTURE);b['events'][2]['attributes']['text_hash']=b['events'][1]['attributes']['text_hash']
        self.assertEqual(diagnose(b)['cause_status'],'NEEDS_MORE_EVIDENCE')
        b=load_bundle(FIXTURE);b['events'][-1]['attributes'].pop('requires_final_reconciliation')
        self.assertEqual(diagnose(b)['cause_status'],'NEEDS_MORE_EVIDENCE')
