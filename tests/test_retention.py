import json,sys,tempfile,unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from retention import Retention,check_managed
from sonar import SonarError
class RetentionTests(unittest.TestCase):
    def test_revocation_propagates_and_purge_is_exact(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();r=Retention(root);future=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()
            for n in ('original','view','candidate','unrelated'):(root/n).write_text(n)
            a=r.register('original',future,kind='encrypted_original');b=r.register('view',future,parents=[a['id']],kind='derived_report');c=r.register('candidate',future,parents=[b['id']],kind='training_candidate')
            plan=r.plan([a['id']]);self.assertEqual(len(plan['entries']),3);self.assertTrue((root/'view').exists())
            with self.assertRaises(SonarError):r.apply('incorrect',[a['id']])
            output=r.apply(plan['plan_sha256'],[a['id']]);self.assertEqual(len(output['deleted']),3);self.assertTrue((root/'unrelated').exists())
            with self.assertRaises(SonarError):check_managed(root/'candidate')
            self.assertEqual(r.apply(plan['plan_sha256'])['failed'],[]);r.close()
    def test_expiry_changed_file_and_symlink_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();r=Retention(root);p=root/'x';p.write_text('original');expiry=(datetime.now(timezone.utc)+timedelta(hours=1)).isoformat();a=r.register('x',expiry)
            self.assertEqual(len(r.plan(now=datetime.now(timezone.utc)+timedelta(hours=2))['entries']),1)
            p.write_text('changed');plan=r.plan([a['id']])
            with self.assertRaises(SonarError):r.apply(plan['plan_sha256'],[a['id']])
            p.unlink();p.symlink_to(root/'outside')
            with self.assertRaises(SonarError):r.apply(plan['plan_sha256'],[a['id']])
            with self.assertRaises(SonarError):r.register('../escape',expiry)
            r.close()
