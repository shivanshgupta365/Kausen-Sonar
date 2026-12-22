"""Deterministic competing hypotheses with conservative causal status."""
from collections import defaultdict
import hashlib,time
from sonar import SonarError

def group_key(e): return tuple(e[k] for k in ('repo_id','call_ref','attempt_id','stream_id','turn_id'))

def diagnose(bundle):
    events=bundle['events']; manifest=bundle['manifest']; groups=defaultdict(list)
    for e in events: groups[group_key(e)].append(e)
    findings=[]; contradictions=[]
    complete=lambda *bs: all(manifest['coverage'][b]['status']=='complete' for b in bs)
    def add(code, boundary, support, missing, test, counter=None):
        clocks=[e['clock'] for e in support]
        if support and (len({c['clock_domain'] for c in clocks})!=1 or any(c['monotonic_ns'] is None for c in clocks) or [c['monotonic_ns'] for c in clocks]!=sorted(c['monotonic_ns'] for c in clocks)):
            missing=[*missing,'resolve clock/order ambiguity']
        if bundle.get('gaps'): missing=[*missing,'resolve capture gaps']
        findings.append({'code':code,'boundary':boundary,'support':[e['event_id'] for e in support],'counterevidence':counter or [],'missing_evidence':missing,'next_test':test,'engine':'deterministic_rule','status':'observed_boundary_divergence' if not missing else 'hypothesis'})
    for key, group in groups.items():
        lookup={e['event_id']:e for e in group}
        kinds={e['kind'] for e in group}
        for e in group:
            parents=[lookup[x] for x in e['parent_event_ids'] if x in lookup]
            if e['kind']=='final_ignored':
                finals=[p for p in parents if p['kind']=='final_observed']
                commits=[p for p in parents if p['kind']=='turn_finalized']
                partials=[lookup[p] for c in commits for p in c['parent_event_ids'] if p in lookup and lookup[p]['kind']=='partial_observed']
                repaired=any(x['kind'] in {'turn_corrected','turn_cancelled'} and e['event_id'] in x['parent_event_ids'] for x in group)
                if finals and commits and partials and not repaired:
                    committed=commits[0]['attributes'].get('text_hash');final=finals[0]['attributes'].get('text_hash')
                    if committed and final and committed==final:continue # Identical final is not a lost correction.
                    missing=[] if complete('C','D') else ['complete C/D capture']
                    if not committed or not final:missing.append('actual committed and final text hashes')
                    if e['attributes'].get('requires_final_reconciliation') is not True:missing.append('application final-reconciliation contract')
                    add('partial_final_commit','D',partials+commits+finals+[e],missing,'Replay delayed final with final-only commit control')
            if e['kind']=='gate_drop':
                inbound=[p for p in parents if p['boundary']=='A' and p['media'] and p['media']['sample_count']]
                if inbound: add('bridge_gate_drop','B',inbound+[e],[] if complete('A','B') else ['complete A/B capture'],'Replay same short reply with gate disabled; compare sample lineage')
            if e['kind']=='format_mismatch' and e['attributes'].get('format_valid') is False:
                add('declared_format_mismatch',e['boundary'],[e],['independent payload decoder'],'Decode original payload using declared and inspected format')
            if e['kind']=='turn_finalized' and e['attributes'].get('text_hash'):
                finals=[p for p in parents if p['kind']=='final_observed' and p['attributes'].get('text_hash')]
                if finals and e['attributes']['text_hash']!=finals[0]['attributes']['text_hash']:
                    add('final_commit_mismatch','D',finals+[e],[] if complete('C','D') else ['complete C/D capture'],'Compare actual model input and persisted transcript with provider final')
            if e['kind']=='recognition_mismatch':
                add('recognition_mismatch','C',[e],['reviewed reference','B payload lineage','delivery/config evidence'],'Compare exact B with reviewed transcription; vary one configuration')
        from boundary_rules import additional_findings
        additional_findings(group,complete,add)
        final_hashes={e['attributes'].get('text_hash') for e in group if e['kind']=='final_observed' and e['attributes'].get('text_hash')}
        if len(final_hashes)>1: contradictions.append('multiple_distinct_finals')
    if contradictions:
        for f in findings: f['missing_evidence'].append('resolve contradictory finals'); f['status']='hypothesis'
    missing=[b for b,c in manifest['coverage'].items() if c['status'] in {'unknown','missing','partial'}]
    if not findings:
        findings=[{'code':'insufficient_evidence','boundary':None,'support':[],'counterevidence':[],'missing_evidence':missing or ['independently verified defect'],'next_test':'Capture correlated A/B/C/D and compare healthy controls','engine':'deterministic_rule','status':'abstain'}]
    for f in findings:
        if f['code']=='cleared_playback_not_heard' and f['status']=='observed_boundary_divergence': f['status']='observed_semantic_limit'
    observed=[f for f in findings if f['status']=='observed_boundary_divergence']
    return {'scope':manifest['scope'],'engine':'deterministic_rule','inference_used':False,'historical_cause':'UNCONFIRMED','cause_status':'observed_boundary_divergence' if observed else 'NEEDS_MORE_EVIDENCE','findings':findings,'unobserved_boundaries':missing,'contradictions':contradictions,'first_observed_divergence':observed[0]['boundary'] if observed else None,'last_confirmed_good':None,'last_good_limitation':'Event presence or successful send alone does not prove healthy media','sessions':len(groups),'training_label_confirmed':False,'bundle_sha256':bundle['bundle_sha256']}

def replay_events(bundle, final_only=True):
    """Isolated synthetic state machine, never imports or executes host code."""
    if bundle['manifest']['scope']!='synthetic_fixture': raise SonarError('REPLAY_SCOPE','State harness accepts synthetic fixtures only')
    state={}; commits=[]
    for e in bundle['events']:
        key=group_key(e)
        if e['kind']=='partial_observed' and not final_only and key not in state:
            state[key]=e['event_id']; commits.append(e['event_id'])
        if e['kind']=='final_observed' and key not in state:
            state[key]=e['event_id']; commits.append(e['event_id'])
    return {'mode':'event_only_mock','final_only':final_only,'committed_event_ids':commits,'host_code_executed':False,'external_calls':0}

def replay_payload(records,boundary='B',timing='accelerated',cancel=None):
    if boundary not in ('A','B') or timing not in ('original','accelerated'): raise SonarError('REPLAY_MODE','Unsupported replay mode')
    selected=[r for r in records if r['event']['boundary']==boundary and r['payload'] is not None]
    groups={group_key(r['event'])[:4] for r in selected}; domains={r['event']['clock']['clock_domain'] for r in selected}
    if len(groups)>1 or len(domains)>1: raise SonarError('CLOCK_AMBIGUOUS','Replay one attempt/stream and monotonic clock domain')
    times=[r['event']['clock']['monotonic_ns'] for r in selected]
    if any(t is None for t in times) or times!=sorted(times): raise SonarError('CLOCK_AMBIGUOUS','Monotonic timestamps required')
    if times and (times[-1]-times[0])>60_000_000_000: raise SonarError('REPLAY_BUDGET','Replay limited to 60 seconds')
    start=time.monotonic_ns(); chunks=[]
    for i,r in enumerate(selected):
        if cancel and cancel.is_set(): raise SonarError('CANCELLED','Cancelled replay')
        due=start+times[i]-times[0]
        if timing=='original':
            while time.monotonic_ns()<due:
                if cancel and cancel.is_set(): raise SonarError('CANCELLED','Cancelled replay')
                time.sleep(max(0,min(.01,(due-time.monotonic_ns())/1e9)))
        sha=hashlib.sha256(r['payload']).hexdigest()
        expected=(r['event'].get('media') or {}).get('payload_sha256')
        if expected and sha!=expected: raise SonarError('CHECKSUM_FAILED','Payload differs from recorded boundary')
        chunks.append({'sha256':sha,'size':len(r['payload']),'offset_ns':times[i]-times[0],'scheduling_error_ns':time.monotonic_ns()-due if timing=='original' else None})
    return {'mode':'local_mock_payload','boundary':boundary,'timing':timing,'chunks':chunks,'external_calls':0,'server_state_reproduced':False}
