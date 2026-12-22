"""Small blinded synthetic regression benchmark, not production accuracy."""
import copy,hashlib,json,platform,resource,time
from pathlib import Path
from bundles import load_bundle
from investigate import diagnose

FIXTURE=Path(__file__).resolve().parents[1]/'tests/fixtures/synthetic_event_only'

def scenarios():
    base=load_bundle(FIXTURE); cases=[]
    def add(bundle,gold,group,split='development'):
        # Gold and group live only in evaluator, never passed to diagnose.
        cases.append((bundle,gold,group,split))
    add(copy.deepcopy(base),'partial_final_commit','reconciliation')
    b=copy.deepcopy(base); fix=copy.deepcopy(b['events'][0]);fix.update(event_id='e5',kind='turn_corrected',parent_event_ids=['evt-4']);b['events'].append(fix)
    add(b,'insufficient_evidence','reconciliation')
    b=copy.deepcopy(base); b['events']=[]
    for boundary in b['manifest']['coverage']: b['manifest']['coverage'][boundary]['status']='missing'
    add(b,'insufficient_evidence','absence','holdout')
    b=copy.deepcopy(base); a=copy.deepcopy(b['events'][0]);a.update(event_id='a',kind='provider_rx',boundary='A',media={'sample_count':160}); drop=copy.deepcopy(a);drop.update(event_id='b',kind='gate_drop',boundary='B',parent_event_ids=['a'],media=None)
    b['events']=[a,drop]
    for k in ('A','B'):b['manifest']['coverage'][k]['status']='complete'
    add(copy.deepcopy(b),'bridge_gate_drop','gating')
    b['events'][1]['kind']='client_submitted';add(copy.deepcopy(b),'insufficient_evidence','gating')
    b['events'][1]['kind']='gate_drop';b['events'][1]['attempt_id']='other';add(b,'insufficient_evidence','gating')
    b=copy.deepcopy(base);b['events']=[copy.deepcopy(b['events'][2])];b['events'][0]['attributes']['text_hash']='a'*64
    d=copy.deepcopy(b['events'][0]);d.update(event_id='d',kind='turn_finalized',boundary='D',parent_event_ids=['evt-3']);d['attributes']['text_hash']='b'*64;b['events'].append(d)
    add(copy.deepcopy(b),'final_commit_mismatch','commit-integrity','holdout')
    b['events'][1]['attributes']['text_hash']='a'*64;add(b,'insufficient_evidence','commit-integrity','holdout')
    # Distinct groups are fixed before evaluation, unavailable to case retrieval.
    return cases

def benchmark():
    results=[]; start=time.perf_counter(); claims=correct=answerable=abstentions=unanswerable=valid=refs=0
    for i,(b,gold,group,split) in enumerate(scenarios()):
        r=diagnose(b); pred=r['findings'][0]['code']; claim=r['cause_status']=='observed_boundary_divergence'
        ids={e['event_id'] for e in b['events']}
        for f in r['findings']:
            refs+=len(f['support']);valid+=sum(x in ids for x in f['support'])
        if gold!='insufficient_evidence': answerable+=1
        else: unanswerable+=1;abstentions+=not claim
        claims+=claim;correct+=claim and pred==gold
        results.append({'case':hashlib.sha256(str(i).encode()).hexdigest()[:12],'split':split,'group':group,'expected':gold,'actual':pred,'pass':pred==gold,'scope':'synthetic_fixture'})
    return {'engine':'deterministic_rule','timestamp':__import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat(),'cases':results,'passed':sum(x['pass'] for x in results),'total':len(results),'claim_precision':{'numerator':correct,'denominator':claims},'cause_recall':{'numerator':correct,'denominator':answerable},'unanswerable_abstention':{'numerator':abstentions,'denominator':unanswerable},'citation_validity':{'numerator':valid,'denominator':refs},'elapsed_ms':(time.perf_counter()-start)*1000,'peak_rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'platform':platform.platform(),'retrieval_comparison':None,'pbm_comparison':None,'limitations':['Eight synthetic controls; not production accuracy','Holdout groups exercise harness isolation, not an independently blinded development process','No private data, ASR model, provider replay or weight training','S01-S36 synthetic coverage is in the separate matrix command; no live acoustic/runtime validation']}
