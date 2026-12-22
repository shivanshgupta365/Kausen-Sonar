"""Bounded paired local experiment. No providers or host application execution."""
import hashlib,json,random,time
from bundles import load_bundle
from investigate import replay_events
from sonar import SonarError

def run_experiment(manifest):
    allowed={'version','bundle','bundle_sha256','target','variable','baseline','candidate','repetitions','seed','stop_after_seconds'}
    if set(manifest)!=allowed or manifest['version']!=1 or manifest['target']!='synthetic_state_harness' or manifest['variable']!='final_only':raise SonarError('EXPERIMENT_SCOPE','Supported target is local final-only state replay')
    if type(manifest['baseline']) is not bool or type(manifest['candidate']) is not bool or manifest['baseline']==manifest['candidate']:raise SonarError('EXPERIMENT_VARIABLE','Change exactly one Boolean variable')
    reps=manifest['repetitions'];budget=manifest['stop_after_seconds']
    if type(reps) is not int or not 1<=reps<=20 or type(budget) not in (int,float) or not 0<budget<=10 or type(manifest['seed']) is not int:raise SonarError('EXPERIMENT_BUDGET','Finite repetitions, seed and runtime required')
    b=load_bundle(manifest['bundle'])
    if b['bundle_sha256']!=manifest['bundle_sha256']:raise SonarError('EVIDENCE_CHANGED','Pinned input manifest differs')
    randomizer=random.Random(manifest['seed']);start=time.monotonic();trials=[]
    for i in range(reps):
        order=['baseline','candidate'];randomizer.shuffle(order);results={}
        for arm in order:
            if time.monotonic()-start>=budget:return {'status':'stopped_budget','trials':trials,'weights_modified':False}
            results[arm]=replay_events(b,manifest[arm])
        trials.append({'repetition':i,'order':order,'results':results,'commits_differ':results['baseline']['committed_event_ids']!=results['candidate']['committed_event_ids']})
    return {'version':1,'scope':'synthetic_fixture','engine':'synthetic_state_harness','input_sha256':b['bundle_sha256'],'experiment_sha256':hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest(),'status':'completed','variable':manifest['variable'],'trials':trials,'historical_resolution_verified':False,'external_calls':0,'weights_modified':False}
