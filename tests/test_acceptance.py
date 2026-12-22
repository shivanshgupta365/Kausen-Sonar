import importlib.util,json,os,subprocess,sys,tempfile,unittest,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from sonar import SonarError
from bundles import load_bundle
ROOT=Path(__file__).resolve().parents[1];FIXTURE=ROOT/'tests/fixtures/synthetic_event_only'
class Acceptance(unittest.TestCase):
    def test_cli_mcp_and_no_content_leak(self):
        p=subprocess.run([sys.executable,str(ROOT/'src/cli.py'),'diagnose',str(FIXTURE)],capture_output=True,text=True,check=True)
        self.assertEqual(json.loads(p.stdout)['historical_cause'],'UNCONFIRMED')
        requests=[{'jsonrpc':'2.0','id':1,'method':'initialize'},{'jsonrpc':'2.0','id':2,'method':'tools/list'},{'jsonrpc':'2.0','id':3,'method':'tools/call','params':{'name':'sonar_investigate_bundle','arguments':{'directory':str(FIXTURE)}}},{'jsonrpc':'2.0','id':4,'method':'tools/call','params':{'name':'sonar_analyze_audio','arguments':{'file':'private-patient.wav','authorized':True}}}]
        proc=subprocess.run([sys.executable,str(ROOT/'src/mcp.py')],input='\n'.join(map(json.dumps,requests))+'\n',capture_output=True,text=True,check=True,timeout=10)
        replies=[json.loads(x) for x in proc.stdout.splitlines()]
        self.assertEqual(replies[0]['result']['serverInfo']['version'],'0.2.1')
        self.assertGreaterEqual(len(replies[1]['result']['tools']),11)
        self.assertNotIn('evt-1',proc.stdout);self.assertNotIn('private-patient',proc.stdout)
        self.assertTrue(replies[-1]['result']['isError'])
    def test_traversal_symlink_and_wrong_coverage(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bundle';shutil.copytree(FIXTURE,p)
            manifest=json.loads((p/'manifest.json').read_text());manifest['artifacts'][0]['relative_path']='../elsewhere';(p/'manifest.json').write_text(json.dumps(manifest))
            with self.assertRaises(SonarError):load_bundle(p)
            manifest['artifacts'][0]['relative_path']='raw_synthetic_messages.json';manifest['coverage']['C']['expected_events']=100;(p/'manifest.json').write_text(json.dumps(manifest))
            with self.assertRaises(SonarError):load_bundle(p)
            manifest['coverage']['C']['expected_events']=2;(p/'manifest.json').write_text(json.dumps(manifest));(p/'events.jsonl').unlink();(p/'events.jsonl').symlink_to(FIXTURE/'events.jsonl')
            with self.assertRaises(SonarError):load_bundle(p)
    def test_install_fresh_upgrade_preserves_other_identity(self):
        spec=importlib.util.spec_from_file_location('installer',ROOT/'scripts/install.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
        with tempfile.TemporaryDirectory() as d:
            home=Path(d);market=home/'.agents/plugins/marketplace.json';market.parent.mkdir(parents=True)
            other={'name':'kausen-crew','source':{'path':'untouched'}};market.write_text(json.dumps({'name':'personal','plugins':[other]}))
            receipt=m.install(ROOT,home);m.install(ROOT,home)
            values=json.loads(market.read_text())['plugins'];self.assertEqual(values[0],other);self.assertEqual(sum(x['name']=='kausen-sonar' for x in values),1)
            self.assertTrue((home/'.kausen-sonar/runtime.json').exists())
            m.rollback(Path(receipt['receipt'])/'receipt.json',home)
            self.assertEqual(json.loads(market.read_text())['plugins'],[other])
            self.assertTrue((home/'.kausen-sonar/runtime.json').exists())
    def test_readonly_profile_blocks_write_on_temporary_reference(self):
        with tempfile.TemporaryDirectory() as d:
            root=(Path(d)/'reference').resolve();root.mkdir();target=root/'must-not-exist'
            profile='(version 1)(allow default)(deny network*)(deny file-write* (subpath '+json.dumps(str(root))+'))'
            proc=subprocess.run(['/usr/bin/sandbox-exec','-p',profile,sys.executable,'-c','from pathlib import Path; Path('+repr(str(target))+').write_text("forbidden")'],capture_output=True)
            self.assertNotEqual(proc.returncode,0);self.assertFalse(target.exists())
