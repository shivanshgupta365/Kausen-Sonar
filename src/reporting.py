"""Schema-conformant diagnosis and concise local one-call reports."""
import hashlib,json
from investigate import diagnose
from bundles import validate

def report(bundle):
    result=diagnose(bundle); evidence=[];hypotheses=[]
    for i,f in enumerate(result['findings']):
        ref='finding-'+str(i+1)
        if f['support']: evidence.append({'evidence_id':ref,'event_ids':list(dict.fromkeys(f['support'])),'artifact_id':None,'note':'Normalized events support a scoped boundary observation, not historical provider attribution'})
        hypotheses.append({'hypothesis_id':'h'+str(i+1),'description':f['code'],'status':'PROBABLE' if f['status']=='observed_boundary_divergence' else 'INCONCLUSIVE','support_refs':[ref] if f['support'] else [],'counterevidence_refs':[],'missing_evidence':list(dict.fromkeys(f['missing_evidence'])),'next_test':f['next_test']})
    value={'schema_version':'1.0','diagnosis_id':hashlib.sha256((bundle['bundle_sha256']+'sonar-0.2').encode()).hexdigest()[:24],'bundle_id':bundle['manifest']['bundle_id'],'scope':bundle['manifest']['scope'],'engine':{'kind':'deterministic','name':'sonar-rules','version':'0.2.1','checkpoint_hash':None},'observed_problem':'Boundary divergence in supplied evidence' if result['first_observed_divergence'] else 'Insufficient evidence to establish a defect','first_divergence':result['first_observed_divergence'],'cause_status':'PROBABLE' if result['first_observed_divergence'] else 'INCONCLUSIVE','confidence':{'band':'unassessed','numeric_score':None,'calibration_run':None,'reason':'No calibrated causal confidence; controls and historical linkage require separate verification'},'evidence':evidence,'hypotheses':hypotheses,'verification_status':'NOT_RUN','learning_eligible':False,'limitations':['No historical provider responsibility established','No model inference or external replay','Last confirmed healthy audio boundary unknown']}
    return validate('diagnosis',value)

def markdown(bundle):
    r=report(bundle)
    return '\n\n'.join([
      '**Caller-visible problem:** '+r['observed_problem']+'; scope '+r['scope']+'.',
      '**What is proven:** '+('; '.join(e['evidence_id']+': '+', '.join(e['event_ids']) for e in r['evidence']) or 'No supported failure observation.'),
      '**First observed failure boundary:** '+str(r['first_divergence'] or 'unknown')+'.',
      '**Cause status:** '+r['cause_status']+' for '+r['scope']+'; historical responsibility unconfirmed.',
      '**Competing explanations:** '+'; '.join(h['description']+' ('+h['status']+')' for h in r['hypotheses']),
      '**Exact next test:** '+r['hypotheses'][0]['next_test']+'. Any new content capture or provider replay requires separate scope.',
      '**Code/config involvement:** Deployment revision '+str(bundle['manifest']['deployment_revision'] or 'unavailable')+'; source applicability must be checked.',
      '**Changes performed:** Read supplied local bundle and perform deterministic analysis; no host change.',
      '**Learning status:** Review and independent consent/quarantine gates required. No training label promoted.'
    ])+'\n'
