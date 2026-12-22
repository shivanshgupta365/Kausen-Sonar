import sys,unittest,copy,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from scenario_matrix import run_matrix,fixture,write_bundle
from experiments import run_experiment
from bundles import load_bundle
from sonar import SonarError
class Matrix(unittest.TestCase):
    def test_all_36_scenarios_with_controls_and_missing_evidence(self):
        r=run_matrix();self.assertEqual(r['scenario_count'],36);self.assertEqual(r['passed'],r['checks'],[x for x in r['results'] if not x['pass']])
        groups={}
        for x in r['results']:groups.setdefault(x['family'],set()).add(x['split'])
        self.assertTrue(all(len(x)==1 for x in groups.values()))
    def test_paired_manifest_and_negative_trials(self):
        path=Path(__file__).parent/'fixtures/synthetic_event_only';b=load_bundle(path)
        m={'version':1,'bundle':str(path),'bundle_sha256':b['bundle_sha256'],'target':'synthetic_state_harness','variable':'final_only','baseline':False,'candidate':True,'repetitions':3,'seed':12,'stop_after_seconds':2}
        r=run_experiment(m);self.assertTrue(all(t['commits_differ'] for t in r['trials']));self.assertEqual(r['external_calls'],0)
        with self.assertRaises(SonarError):run_experiment({**m,'target':'external_provider'})
        with self.assertRaises(SonarError):run_experiment({**m,'bundle_sha256':'wrong'})
        with tempfile.TemporaryDirectory() as d:
            healthy,_,raw=fixture(33);p=Path(d)/'healthy';healthy=write_bundle(healthy,raw,p)
            result=run_experiment({**m,'bundle':str(p),'bundle_sha256':healthy['bundle_sha256']})
            self.assertFalse(any(t['commits_differ'] for t in result['trials']))
