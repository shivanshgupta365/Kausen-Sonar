"""Reviewed dataset export. Saved scope and all quarantine checks precede any write.
Never invokes a trainer or changes a checkpoint. Inputs are already reviewed case records.
"""
import hashlib,json,os
from pathlib import Path
from datetime import datetime,timezone
from bundles import bounded_json
from pbm import prepare
from retention import timestamp,check_managed,Retention
from sonar import SonarError

def export_dataset(request_file,output,policy_file):
    request_path=Path(request_file).resolve(strict=True);check_managed(request_path)
    request=bounded_json(request_path);policy_path=Path(policy_file)
    if policy_path.is_symlink() or policy_path.stat().st_mode&0o077:raise SonarError('POLICY_PERMISSIONS','Saved policy must be owner-only')
    policy=bounded_json(policy_path);out=Path(output).resolve();now=datetime.now(timezone.utc)
    corpus_sha=hashlib.sha256(request_path.read_bytes()).hexdigest()
    if policy.get('operation')!='dataset_preparation' or not policy.get('approval_ref') or policy.get('input_sha256')!=corpus_sha or policy.get('output_directory')!=str(out):raise SonarError('PREPARATION_SCOPE','Saved approval must bind exact corpus hash and output directory')
    if timestamp(policy.get('expires_at'))<=now:raise SonarError('EXPIRED','Preparation approval expired')
    if out.exists():raise SonarError('OUTPUT_EXISTS','Export requires a new destination')
    if any((p/'.git').exists() for p in (out,*out.parents)):raise SonarError('UNSAFE_STORAGE','Datasets must remain outside repositories')
    if not request_path.is_relative_to(out.parent):raise SonarError('LINEAGE_SCOPE','Request must be in the same private managed data root')
    if out.parent.stat().st_mode&0o077:raise SonarError('STORAGE_PERMISSIONS','Private managed parent must be owner-only')
    result=prepare(request['cases'],policy,request['lineages'])
    if not result['rows']:return {**result,'exported':False,'dataset_count':0}
    if result['blocked']:raise SonarError('PARTIAL_DATASET','Resolve all blocked cases before reviewed export')
    # Fixed typed patterns only. Never export arbitrary evidence IDs or reviewed free text.
    for row in result['rows']:
        row['input']['evidence_refs']=[hashlib.sha256(x.encode()).hexdigest() for x in row['input']['evidence_refs']]
        cid=next(c['case_id'] for c in request['cases'] if hashlib.sha256(c['case_id'].encode()).hexdigest()==row['id'])
        features=request.get('features',{}).get(cid,{})
        allowed={'partial_count','final_count','missing_boundaries','capture_complete','reconciled','committed_final_matches','sample_loss_count'}
        if set(features)-allowed or any(type(v) not in (int,bool) or v<0 or v>10000 for v in features.values()):raise SonarError('UNSAFE_FEATURE','Only bounded reviewed numeric/Boolean technical features allowed')
        row['input']['features']=features
    raw=''.join(json.dumps(r,sort_keys=True,allow_nan=False)+'\n' for r in result['rows']).encode();data_sha=hashlib.sha256(raw).hexdigest()
    out.mkdir(parents=True,mode=0o700)
    fd=os.open(out/'train.jsonl',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f:f.write(raw)
    card={'schema_version':1,'scope':'approved_preparation_only','source_sha256':corpus_sha,'dataset_sha256':data_sha,'records':len(result['rows']),'split':'train','captured_at':now.isoformat(),'hold_hours':36,'approval_ref_sha256':hashlib.sha256(policy['approval_ref'].encode()).hexdigest(),'weights_modified':False,'promotion_allowed':False,'model_status':'READY_FOR_DATA','limitations':['Prepared technical patterns are not evidence of generalization','No training executor or compatible voice MIND API invoked']}
    (out/'manifest.json').write_text(json.dumps(card,indent=2));(out/'manifest.json').chmod(0o600)
    # Register derivatives with the original request lineage for revocation and expiry.
    managed=Retention(out.parent)
    try:
        if not request_path.is_relative_to(out.parent):raise SonarError('LINEAGE_SCOPE','Request must be in the same private managed data root')
        parent=managed.register(str(request_path.relative_to(out.parent)),policy['expires_at'],kind='training_candidate')
        a=managed.register(str((out/'train.jsonl').relative_to(out.parent)),policy['expires_at'],kind='training_candidate',parents=[parent['id']])
        managed.register(str((out/'manifest.json').relative_to(out.parent)),policy['expires_at'],kind='derived_report',parents=[a['id']])
    finally:managed.close()
    return {**card,'exported':True,'output':str(out),'dataset_count':len(result['rows'])}
