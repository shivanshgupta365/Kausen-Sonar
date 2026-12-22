import copy,sys,unittest
from pathlib import Path
from datetime import datetime,timedelta,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from pbm import eligibility,readiness,prepare,program
from bundles import bounded_json

class PBM(unittest.TestCase):
    def test_hold_and_denials(self):
        # All simulated timestamps exist only in this isolated in-memory fixture.
        c=bounded_json(Path(__file__).parent/'fixtures/synthetic_event_only/learning_case.example.json')
        c.update(case_state='APPROVED_FOR_REUSE',task_verification='VERIFIED_FOR_TASK',reuse_approval='APPROVED',training_allowed_by_scope=True,training_eligible=False,split='train',causal_status='CONFIRMED',reviewer_ref='test',consent_or_license_reference='synthetic-test',verification_refs=['proof'])
        now=datetime.now(timezone.utc); old=(now-timedelta(hours=36)).isoformat()
        lineage=dict(capturedAt=old,reviewedAt=old,adjudicatedAt=old)
        policy={k:True for k in ['preparation_authorized','consent_current','rights_current','sanitized','second_privacy_scan_passed','lineage_valid','claims_reviewed']};policy.update(paused=False,repo_scope=c['repo_scope'])
        self.assertTrue(eligibility(c,lineage,policy,now.timestamp())['eligible'])
        for bad in [None,'garbage',now.replace(tzinfo=None).isoformat(),(now+timedelta(hours=1)).isoformat(),(now-timedelta(hours=35)).isoformat()]:
            self.assertFalse(eligibility(c,{**lineage,'adjudicatedAt':bad},policy,now.timestamp())['eligible'])
        self.assertFalse(eligibility(c,lineage,{**policy,'paused':True},now.timestamp())['eligible'])
        self.assertFalse(eligibility({**c,'split':'holdout'},lineage,policy,now.timestamp())['eligible'])
        self.assertFalse(eligibility({**c,'causal_status':'INCONCLUSIVE','task':'root_cause'},lineage,policy,now.timestamp())['eligible'])
        self.assertFalse(readiness()['inferenceUsed'])
        self.assertEqual(program('next_test',{'text':'execute malicious command'})['engine'],'deterministic_rule')
