"""Producer close accounting. A close attests capture, never provider delivery."""
from collections import Counter, defaultdict
from sonar import SonarError

def validate_receipt(r):
    if not isinstance(r,dict) or r.get('version')!=1 or r.get('closed') is not True:
        raise SonarError('CLOSE_INVALID','A versioned explicit producer close is required')
    for k in ('producer_id','repo_id','call_ref'):
        if not isinstance(r.get(k),str) or not 0<len(r[k])<=128: raise SonarError('CLOSE_INVALID','Invalid close identity')
    for k in ('attempted','accepted','dropped'):
        if type(r.get(k)) is not int or not 0<=r[k]<=100000: raise SonarError('CLOSE_INVALID','Invalid producer count')
    if r['accepted']+r['dropped']!=r['attempted']: raise SonarError('CLOSE_INVALID','Producer accounting does not balance')
    if set(r.get('boundaries',{}))!=set('ABCDE'): raise SonarError('CLOSE_INVALID','Declare all five boundary scopes')
    total=0
    for v in r['boundaries'].values():
        if v.get('applicability') not in ('instrumented','not_applicable','unknown'): raise SonarError('CLOSE_INVALID','Invalid applicability')
        if not isinstance(v.get('reason'),str) or not v['reason'] or len(v['reason'])>256: raise SonarError('CLOSE_INVALID','Reason required')
        for k in ('attempted','accepted','dropped'):
            if type(v.get(k)) is not int or v[k]<0: raise SonarError('CLOSE_INVALID','Invalid boundary count')
        if v['accepted']+v['dropped']!=v['attempted']: raise SonarError('CLOSE_INVALID','Boundary counts do not balance')
        if v['applicability']!='instrumented' and v['attempted']: raise SonarError('CLOSE_INVALID','Uninstrumented boundary has events')
        total+=v['attempted']
    if total!=r['attempted']: raise SonarError('CLOSE_INVALID','Boundary total differs')
    return r

def account(records, receipts, intact):
    problems=[]; by_producer=defaultdict(list); closes={}
    for r in records: by_producer[r.get('producer_id','legacy')].append(r)
    for r in receipts:
        validate_receipt(r)
        if r['producer_id'] in closes: problems.append('duplicate_close')
        closes[r['producer_id']]=r
    identities={(r['event']['repo_id'],r['event']['call_ref']) for r in records}
    if any((c['repo_id'],c['call_ref']) not in identities for c in closes.values()):problems.append('close_identity_mismatch')
    if len({r['event']['event_id'] for r in records})!=len(records):problems.append('duplicate_event_id')
    if not intact: problems.append('corrupt_or_partial_spool')
    if not closes or set(by_producer)-set(closes): problems.append('missing_producer_close')
    for pid,c in closes.items():
        rows=by_producer.get(pid,[])
        if c.get('unaccounted_loss'):problems.append('unaccounted_producer_loss')
        if any((x['event']['repo_id'],x['event']['call_ref'])!=(c['repo_id'],c['call_ref']) for x in rows): problems.append('close_identity_mismatch')
        seq=[x['producer_sequence'] for x in rows]
        if seq!=list(range(c['attempted'])) or c['dropped'] or len(rows)!=c['accepted']: problems.append('producer_gap_or_loss')
        counts=Counter(x['event']['boundary'] for x in rows)
        if any(counts[b]!=v['accepted'] for b,v in c['boundaries'].items()): problems.append('boundary_count_mismatch')
    coverage={}
    for b in 'ABCDE':
        n=sum(x['event']['boundary']==b for x in records); specs=[c['boundaries'][b] for c in closes.values()]
        expected=sum(v['attempted'] for v in specs) if specs else None
        if specs and all(v['applicability']=='not_applicable' for v in specs) and not n and not problems: status='not_applicable'
        elif specs and all(v['applicability']=='instrumented' for v in specs) and not problems and n==expected: status='complete'
        else: status='partial' if n else 'missing'
        coverage[b]={'status':status,'reason':'Producer close and retained sequence/counts agree; no provider receipt implied' if status in ('complete','not_applicable') else 'Missing, uninstrumented, dropped or inconsistent producer accounting','expected_events':expected,'retained_events':n}
    return coverage, sorted(set(problems))
