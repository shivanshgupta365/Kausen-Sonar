#!/usr/bin/env python3
"""Existing SONAR commands plus explicit local investigation workflows."""
import argparse,json,sys
from sonar import SonarError,inspect,index,status,analyze,audio

def main(argv=None):
    parser=argparse.ArgumentParser(prog='kausen-sonar');sub=parser.add_subparsers(dest='command',required=True)
    for name in ('inspect','index','status','memory-list','training-plan'):
        p=sub.add_parser(name);p.add_argument('repo')
    p=sub.add_parser('onboard');p.add_argument('repo');p.add_argument('--files',nargs='+',required=True)
    p=sub.add_parser('analyze');p.add_argument('repo');p.add_argument('events');p.add_argument('--call-id',required=True)
    for name in ('audio','probe'):
        p=sub.add_parser(name);p.add_argument('file');p.add_argument('--authorized',action='store_true')
    p=sub.add_parser('decode');p.add_argument('file');p.add_argument('output');p.add_argument('--authorized',action='store_true')
    p=sub.add_parser('transcribe');p.add_argument('file');p.add_argument('--model',required=True);p.add_argument('--authorized',action='store_true')
    p=sub.add_parser('vad');p.add_argument('file');p.add_argument('--model');p.add_argument('--disabled',action='store_true');p.add_argument('--authorized',action='store_true')
    p=sub.add_parser('compare');p.add_argument('input',help='Local JSON with reference, hypothesis, reviewer, language')
    for name in ('bundle','diagnose','replay','report','timeline'):
        p=sub.add_parser(name);p.add_argument('directory');p.add_argument('--authorized-private',action='store_true')
        if name=='report':p.add_argument('--markdown',action='store_true')
    p=sub.add_parser('check-payload');p.add_argument('file');p.add_argument('--encoding',required=True);p.add_argument('--rate',type=int,required=True);p.add_argument('--authorized',action='store_true')
    p=sub.add_parser('compare-ranges');p.add_argument('input')
    p=sub.add_parser('replay-payload');p.add_argument('spool');p.add_argument('--key-file',required=True);p.add_argument('--boundary',choices=['A','B'],default='B');p.add_argument('--timing',choices=['original','accelerated'],default='accelerated');p.add_argument('--authorized',action='store_true')
    p=sub.add_parser('normalize');p.add_argument('protocol');p.add_argument('file')
    p=sub.add_parser('memory-add');p.add_argument('repo');p.add_argument('bundle');p.add_argument('--split',choices=['quarantine','development','holdout'],default='quarantine');p.add_argument('--authorized-private',action='store_true')
    p=sub.add_parser('memory-review');p.add_argument('repo');p.add_argument('case_id');p.add_argument('state');p.add_argument('--reviewer');p.add_argument('--approval')
    p=sub.add_parser('memory-delete');p.add_argument('repo');p.add_argument('case_id')
    p=sub.add_parser('dataset-prepare');p.add_argument('request');p.add_argument('--output',required=True);p.add_argument('--policy',required=True)
    p=sub.add_parser('experiment');p.add_argument('manifest')
    p=sub.add_parser('program');p.add_argument('task');p.add_argument('directory')
    p=sub.add_parser('retention-register');p.add_argument('root');p.add_argument('path');p.add_argument('--expires',required=True);p.add_argument('--kind',default='artifact');p.add_argument('--parents',nargs='*',default=[])
    p=sub.add_parser('retention-plan');p.add_argument('root');p.add_argument('--revoke',nargs='*',default=[])
    p=sub.add_parser('retention-apply');p.add_argument('root');p.add_argument('--plan-sha256',required=True);p.add_argument('--revoke',nargs='*',default=[])
    for name in ('doctor','benchmark','matrix','pbm-status'):sub.add_parser(name)
    a=parser.parse_args(argv)
    try:
        from bundles import bounded_json
        if a.command=='inspect':r=inspect(a.repo)
        elif a.command=='index':r=index(a.repo)
        elif a.command=='status':r=status(a.repo)
        elif a.command=='onboard':
            from context_index import index_selected
            r=index_selected(a.repo,a.files)
        elif a.command=='analyze':r=analyze(a.repo,bounded_json(a.events),a.call_id)
        elif a.command=='audio':r=audio(a.file,a.authorized)
        elif a.command=='probe':
            from adapters import probe
            r=probe(a.file,a.authorized)
        elif a.command=='decode':
            from adapters import derive
            r=derive(a.file,a.output,a.authorized)
        elif a.command=='transcribe':
            from adapters import transcribe
            r=transcribe(a.file,a.model,a.authorized)
        elif a.command=='vad':
            from adapters import vad
            r=vad(a.file,a.model,a.authorized,a.disabled)
        elif a.command=='compare':
            from adapters import compare
            r=compare(**bounded_json(a.input))
        elif a.command in ('bundle','diagnose','replay','report','timeline'):
            from bundles import load_bundle,summary
            from investigate import diagnose,replay_events
            b=load_bundle(a.directory,a.authorized_private)
            if a.command=='timeline':
                r={'scope':b['manifest']['scope'],'coverage':summary(b)['coverage'],'events':[{k:e[k] for k in ('event_id','boundary','kind','clock','parent_event_ids')} for e in b['events']],'raw_content_returned':False}
            elif a.command=='report':
                from reporting import report,markdown
                if a.markdown:print(markdown(b));return 0
                r=report(b)
            else:r=summary(b) if a.command=='bundle' else diagnose(b) if a.command=='diagnose' else replay_events(b)
        elif a.command=='check-payload':
            if not a.authorized:raise SonarError('AUTHORIZATION_REQUIRED','Explicit local payload authorization required')
            from adapters import local_file
            from audio_checks import inspect_pcm
            r=inspect_pcm(local_file(a.file).read_bytes(),a.encoding,a.rate)
        elif a.command=='compare-ranges':
            from audio_checks import compare_ranges
            r=compare_ranges(**bounded_json(a.input))
        elif a.command=='replay-payload':
            if not a.authorized:raise SonarError('AUTHORIZATION_REQUIRED','Explicit local payload authorization required')
            from pathlib import Path
            from capture import EncryptedSpool
            from investigate import replay_payload
            key=Path(a.key_file)
            if key.is_symlink() or key.stat().st_mode&0o077:raise SonarError('KEY_PERMISSIONS','Owner-only key file required')
            recovered=EncryptedSpool(a.spool,key.read_bytes()).recover()
            r={**replay_payload(recovered['records'],a.boundary,a.timing),'capture_complete':recovered['complete']}
        elif a.command=='normalize':
            from protocols import normalize
            r=normalize(a.protocol,bounded_json(a.file))
        elif a.command.startswith('memory-'):
            from cases import Cases
            c=Cases(a.repo)
            try:
                if a.command=='memory-add':r=c.receive(a.bundle,split=a.split,private_authorized=a.authorized_private)
                elif a.command=='memory-review':r=c.transition(a.case_id,a.state,a.reviewer,a.approval)
                elif a.command=='memory-delete':r=c.delete(a.case_id)
                else:r={'cases':c.retrieve()}
            finally:c.close()
        elif a.command.startswith('retention-'):
            from retention import Retention
            store=Retention(a.root)
            try:
                if a.command=='retention-register':r=store.register(a.path,a.expires,a.kind,a.parents)
                elif a.command=='retention-plan':r=store.plan(a.revoke)
                else:r=store.apply(a.plan_sha256,a.revoke)
            finally:store.close()
        elif a.command=='dataset-prepare':
            from dataset import export_dataset
            r=export_dataset(a.request,a.output,a.policy)
        elif a.command=='experiment':
            from experiments import run_experiment
            r=run_experiment(bounded_json(a.manifest))
        elif a.command=='program':
            from pbm import program
            from bundles import load_bundle
            r=program(a.task,load_bundle(a.directory))
        elif a.command=='matrix':
            from scenario_matrix import run_matrix
            r=run_matrix()
        elif a.command=='benchmark':
            from evaluate import benchmark
            r=benchmark()
        elif a.command=='training-plan':
            from pbm import training_harness
            r=training_harness(a.repo)
        elif a.command=='pbm-status':
            from pbm import readiness
            r=readiness()
        else:
            import importlib.metadata,shutil,platform
            deps={}
            for name in ['jsonschema','cryptography','jiwer','onnxruntime']:
                try:deps[name]=importlib.metadata.version(name)
                except importlib.metadata.PackageNotFoundError:deps[name]='unavailable'
            r={'plugin':'kausen-sonar','version':'0.2.1','platform':platform.platform(),'optional_binaries':{n:bool(shutil.which(n)) for n in ['ffmpeg','ffprobe','whisper-cli']},'dependencies':deps,'live_validation':False,'default_capture':'off','external_replay':'unsupported','weight_training':'disabled'}
        print(json.dumps(r,indent=2));return (1 if a.command=='matrix' and r['passed']!=r['checks'] else 0)
    except (SonarError,OSError,ValueError,TypeError,KeyError,ImportError) as exc:
        print(json.dumps({'error':getattr(exc,'code','INPUT_ERROR'),'message':str(exc)}),file=sys.stderr);return 2

if __name__=='__main__':raise SystemExit(main())
