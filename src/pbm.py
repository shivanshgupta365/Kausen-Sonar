"""Proposed SONAR programs and fail-closed preparation; no weight execution."""
import hashlib,json,time
from pathlib import Path
from sonar import SonarError
from bundles import validate

TASKS=('first_boundary','evidence_sufficiency','rank_hypotheses','next_test','applicability','resolution_verification','learning_eligibility')

def readiness():
    return {'identity':'KAUSEN MIND','kind':'Programmable Brain Model','status':'unavailable','diagnostic_inference':'unsupported','audio_input':'unsupported','inferenceUsed':False,'engine':'deterministic_rule','training_status':'NOT_ELIGIBLE','reason':'Inspected Kausen readiness contract provides status only; no evaluated voice inference API or model supplied'}

def program(task,evidence):
    if task not in TASKS: raise SonarError('TASK_UNSUPPORTED','Unknown diagnostic program')
    if not isinstance(evidence,dict) or len(json.dumps(evidence))>64000: raise SonarError('INPUT_LIMIT','Bounded structured evidence required')
    from investigate import diagnose,replay_events
    if 'manifest' not in evidence or 'events' not in evidence:
        result={'status':'INCONCLUSIVE','required_evidence':['correlated boundary observations'],'allowed_actions':['request_local_evidence']}
    else:
        report=diagnose(evidence)
        ids={e['event_id'] for e in evidence['events']}
        if any(ref not in ids for f in report['findings'] for ref in f['support']): raise SonarError('INVALID_EVIDENCE','Unsupported citation')
        if task=='first_boundary': result={'boundary':report['first_observed_divergence'],'status':report['cause_status']}
        elif task=='evidence_sufficiency': result={'status':report['cause_status'],'missing':report['unobserved_boundaries']}
        elif task=='rank_hypotheses': result={'hypotheses':report['findings']}
        elif task=='next_test': result={'tests':[f['next_test'] for f in report['findings']]}
        elif task=='applicability': result={'source_revision':evidence['manifest']['deployment_revision'],'historical_applicability':'unverified'}
        elif task=='resolution_verification':
            if evidence['manifest']['scope']=='synthetic_fixture':
                baseline=replay_events(evidence,False); candidate=replay_events(evidence,True)
                result={'scope':'synthetic_mock','changed_commits':baseline['committed_event_ids']!=candidate['committed_event_ids'],'historical_resolution_verified':False}
            else: result={'status':'INCONCLUSIVE','reason':'Independent controls required'}
        else: result={'training_eligible':False,'reason':'Reviewed consent, rights, lineage and independent 36-hour holds required'}
    return {'program_version':'1.0','task':task,'engine':'deterministic_rule','inferenceUsed':False,'result':result,'pbm':readiness()}


def shared_quarantine():
    # This repository vendors the unchanged Kausen policy beside the caller.
    # Never depend on another checkout or a user's installed plugin state.
    path=Path(__file__).resolve().with_name('quarantine_policy.py')
    if not path.is_file(): raise SonarError('QUARANTINE_UNAVAILABLE','Canonical Kausen quarantine module required; no fallback duration')
    import types
    module=types.ModuleType('sonar_shared_quarantine')
    exec(compile(path.read_text(),str(path),'exec'),module.__dict__)
    return module

def eligibility(case,lineage,policy,at=None):
    validate('verified_case',case); reasons=[]
    hold=shared_quarantine()
    if not hold.hold_elapsed(lineage.get('capturedAt'),lineage.get('reviewedAt'),lineage.get('adjudicatedAt'),now=time.time() if at is None else at): reasons.append('36_hour_hold_incomplete_or_invalid')
    required=('preparation_authorized','consent_current','rights_current','sanitized','second_privacy_scan_passed','lineage_valid','claims_reviewed')
    for key in required:
        if policy.get(key) is not True: reasons.append(key)
    if policy.get('paused',True) or policy.get('revoked',False): reasons.append('paused_or_revoked')
    if case['split']!='train': reasons.append('not_training_split')
    if case['case_state']!='APPROVED_FOR_REUSE' or case['reuse_approval']!='APPROVED' or case['task_verification']!='VERIFIED_FOR_TASK': reasons.append('unverified_or_unapproved')
    if not case['training_allowed_by_scope']: reasons.append('training_scope_not_authorized')
    if case['task']=='root_cause' and case['causal_status']!='CONFIRMED': reasons.append('unconfirmed_causal_label')
    if not case['reviewer_ref'] or not case['consent_or_license_reference'] or not case['verification_refs']: reasons.append('missing_provenance')
    if policy.get('repo_scope')!=case['repo_scope']: reasons.append('policy_repo_mismatch')
    return {'eligible':not reasons,'reasons':reasons,'hold_hours':hold.HOLD_HOURS,'weight_training_started':False}

def prepare(cases,policy,lineages):
    """Pure builder. Caller must persist only after independent saved-policy validation."""
    rows=[];blocked=[];groups={}
    for c in cases:
        group=c['incident_group']; split=c['split']
        if group in groups and groups[group]!=split: raise SonarError('SPLIT_LEAKAGE','Incident lineage crosses split')
        groups[group]=split
        result=eligibility(c,lineages.get(c['case_id'],{}),policy)
        if not result['eligible']: blocked.append({'case_id':c['case_id'],'reasons':result['reasons']}); continue
        # No source text, customer text, voice, arbitrary summaries or paths in model input.
        if c['target_summary'] not in {'partial_final_commit','bridge_gate_drop','insufficient_evidence','final_commit_mismatch'}: raise SonarError('UNSAFE_LABEL','Target outside reviewed technical vocabulary')
        rows.append({'id':hashlib.sha256(c['case_id'].encode()).hexdigest(),'task':c['task'],'input':{'evidence_refs':c['evidence_refs']},'target':{'label':c['target_summary'],'scope':c['origin']},'lineage':lineages[c['case_id']]})
    return {'status':'READY_FOR_APPROVED_EXPERIMENT' if rows else 'READY_FOR_DATA','rows':rows,'blocked':blocked,'weight_training_started':False,'promotion_allowed':False}

def training_harness(repo):
    from cases import Cases
    c=Cases(repo)
    try:
        policy_path=Path(c.db.execute('PRAGMA database_list').fetchone()[2]).parent/'training-policy.json'
        if not policy_path.exists(): return {'status':'NOT_ELIGIBLE','reason':'No separate SONAR preparation/training authorization saved','dataset_count':0,'weights_modified':False,'pbm':readiness()}
        from bundles import bounded_json
        policy=bounded_json(policy_path)
        records=[];lineage={}
        for payload,captured,reviewed,adjudicated in c.db.execute('SELECT payload,captured_at,reviewed_at,adjudicated_at FROM cases'):
            value=json.loads(payload); records.append(value);lineage[value['case_id']]={'capturedAt':captured,'reviewedAt':reviewed,'adjudicatedAt':adjudicated}
        result=prepare(records,policy,lineage)
        # Inspection only. Dataset export and trainers are intentionally not invoked here.
        count=len(result.pop('rows'))
        return {**result,'rows_prepared':count,'exported':False,'weights_modified':False,'pbm':readiness()}
    finally:c.close()
