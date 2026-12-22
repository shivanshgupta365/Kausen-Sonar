import hashlib,json,sys,tempfile,unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from dataset import export_dataset
from retention import Retention,check_managed
from sonar import SonarError
class Dataset(unittest.TestCase):
    def test_scoped_export_quarantine_pause_leakage_revocation(self):
        # Simulated old timestamps exist only in this isolated temporary synthetic fixture.
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();now=datetime.now(timezone.utc);old=(now-timedelta(hours=37)).isoformat()
            c=json.loads((Path(__file__).parent/'fixtures/synthetic_event_only/learning_case.example.json').read_text())
            c.update(case_state='APPROVED_FOR_REUSE',task_verification='VERIFIED_FOR_TASK',reuse_approval='APPROVED',training_allowed_by_scope=True,training_eligible=False,split='train',causal_status='CONFIRMED',reviewer_ref='test',consent_or_license_reference='synthetic-test',verification_refs=['proof'],target_summary='partial_final_commit')
            request={'cases':[c],'lineages':{c['case_id']:{'capturedAt':old,'reviewedAt':old,'adjudicatedAt':old}},'features':{c['case_id']:{'partial_count':1,'final_count':1,'reconciled':False}}}
            inp=root/'input.json';inp.write_text(json.dumps(request));out=root/'dataset'
            p={k:True for k in ['preparation_authorized','consent_current','rights_current','sanitized','second_privacy_scan_passed','lineage_valid','claims_reviewed']};p.update(paused=False,repo_scope=c['repo_scope'],operation='dataset_preparation',approval_ref='isolated-test-only',input_sha256=hashlib.sha256(inp.read_bytes()).hexdigest(),output_directory=str(out),expires_at=(now+timedelta(hours=1)).isoformat())
            policy=root/'policy.json';policy.write_text(json.dumps({**p,'paused':True}));policy.chmod(0o600)
            self.assertFalse(export_dataset(inp,out,policy)['exported']);self.assertFalse(out.exists())
            policy.write_text(json.dumps(p));r=export_dataset(inp,out,policy);self.assertEqual(r['dataset_count'],1);self.assertFalse(r['weights_modified']);check_managed(out/'train.jsonl')
            store=Retention(root);aid=store.db.execute("select id from artifacts where path='input.json'").fetchone()[0];plan=store.plan([aid]);store.apply(plan['plan_sha256'],[aid]);store.close()
            self.assertFalse((out/'train.jsonl').exists())
            with self.assertRaises(SonarError):check_managed(out/'manifest.json')
