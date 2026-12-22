"""Explicit local synthetic collector process. No daemon, sockets or production hooks."""
import argparse,base64,hashlib,json,os,sys
from datetime import datetime,timezone
from pathlib import Path
from bundles import bounded_json,validate
from capture import permission_valid,EncryptedSpool
from sonar import SonarError

def finalize(spool,directory,grant):
    """Finalize a bounded recovered spool. Corruption degrades coverage, never hides it."""
    recovered=spool.recover();records=recovered['records']
    if not records: raise SonarError('EMPTY_CAPTURE','No valid records')
    if len({r['event']['event_id'] for r in records})!=len(records):raise SonarError('DUPLICATE_EVENT','Capture event identifiers must be unique')
    first=records[0]['event']; pairs={(r['event']['repo_id'],r['event']['call_ref']) for r in records}
    if len(pairs)!=1: raise SonarError('CORRELATION_MISMATCH','Finalize one repository/call per bundle')
    if not permission_valid(grant,first['repo_id'],first['call_ref']): raise SonarError('AUTHORIZATION_REQUIRED','Capture grant expired or mismatched')
    if any(r['event']['origin']!='synthetic' for r in records): raise SonarError('CAPTURE_SCOPE','This collector profile accepts synthetic captures only')
    out=Path(directory).resolve()
    if out.exists(): raise SonarError('OUTPUT_EXISTS','Bundle output must be new')
    out.mkdir(parents=True,mode=0o700)
    event_bytes=b''.join((json.dumps(r['event'],separators=(',',':'))+'\n').encode() for r in records)
    (out/'events.jsonl').write_bytes(event_bytes);(out/'originals.fernet').write_bytes(spool.path.read_bytes())
    artifacts=[]
    for name,kind,encrypted in [('events.jsonl','normalized_events',False),('originals.fernet','encrypted_capture_records',True)]:
        p=out/name;p.chmod(0o600);raw=p.read_bytes();artifacts.append({'artifact_id':name,'relative_path':name,'sha256':hashlib.sha256(raw).hexdigest(),'size_bytes':len(raw),'kind':kind,'sensitivity':'synthetic','encrypted':encrypted,'parent_artifact_ids':[],'transform_description':None})
    # Producers must supply references for this collector's two artifacts, not unrelated paths.
    for r in records:
        if not set(r['event']['artifact_refs']).issubset({'events.jsonl','originals.fernet'}): raise SonarError('MISSING_ARTIFACT','Producer references an artifact outside this capture')
    from finalization import account
    coverage,problems=account(records,recovered.get('receipts',[]),recovered['complete'])
    manifest={'schema_version':'1.0','bundle_id':hashlib.sha256(event_bytes).hexdigest()[:24],'repo_id':first['repo_id'],'call_ref':first['call_ref'],'scope':'synthetic_fixture','deployment_revision':first['deployment_revision'],'protocols':sorted({r['event']['adapter']['provider_protocol'] for r in records if r['event']['adapter']['provider_protocol']}),'capture_provenance':'Local synthetic producer and encrypted collector; no live calls','contains_raw_audio':any(r['payload'] is not None for r in records),'coverage':coverage,'artifacts':artifacts,'event_file':'events.jsonl','limitations':problems+['Coverage attests local capture only, never provider receipt or caller hearing'],'permission_reference':grant['approval_ref'],'retention_expires_at':grant['valid_until']}
    validate('bundle',manifest);(out/'manifest.json').write_text(json.dumps(manifest,indent=2));(out/'manifest.json').chmod(0o600)
    return {'bundle':str(out),'events':len(records),'complete':all(v['status'] in ('complete','not_applicable') for v in coverage.values()),'problems':problems}

def main():
    p=argparse.ArgumentParser();p.add_argument('--grant',required=True);p.add_argument('--key-file',required=True);p.add_argument('--spool',required=True);p.add_argument('--finalize');a=p.parse_args()
    keyfile=Path(a.key_file)
    if keyfile.is_symlink() or keyfile.stat().st_mode&0o077: raise SonarError('KEY_PERMISSIONS','Key file must be owner-only and not a symlink')
    grant=bounded_json(a.grant);spool=EncryptedSpool(a.spool,keyfile.read_bytes(),quota=min(grant['max_bytes'],32_000_000))
    count=0;closed=set()
    while True:
        line=sys.stdin.readline(128001)
        if not line:break
        if len(line)>128000:raise SonarError('INPUT_LIMIT','Collector record too large')
        item=json.loads(line)
        if 'close' in item:
            from finalization import validate_receipt
            r=validate_receipt(item['close'])
            if not permission_valid(grant,r['repo_id'],r['call_ref']) or r['producer_id'] in closed: raise SonarError('CLOSE_INVALID','Unauthorized or duplicate close')
            spool.append_close(r);closed.add(r['producer_id']);continue
        if item.get('producer_id','legacy') in closed:raise SonarError('CLOSE_INVALID','Event after producer close')
        if type(item.get('producer_sequence')) is not int or item['producer_sequence']<0:raise SonarError('SEQUENCE_INVALID','Producer sequence required')
        e=validate('event',item['event'])
        if e['origin']!='synthetic' or not permission_valid(grant,e['repo_id'],e['call_ref']): raise SonarError('AUTHORIZATION_REQUIRED','Collector synthetic scope mismatch')
        item['payload']=base64.b64decode(item['payload'],validate=True) if item.get('payload') else None
        if item['payload'] is not None:
            digest=hashlib.sha256(item['payload']).hexdigest()
            if e.get('media'):
                if e['media'].get('payload_sha256') not in (None,digest):raise SonarError('CHECKSUM_FAILED','Boundary payload hash differs')
                e['media']['payload_sha256']=digest
        spool.append(item);count+=1
    print(json.dumps(finalize(spool,a.finalize,grant) if a.finalize else {'records':count,'finalized':False}))
if __name__=='__main__':
    try:main()
    except (SonarError,OSError,ValueError,KeyError) as e:
        print(json.dumps({'error':getattr(e,'code','INPUT_ERROR')}),file=sys.stderr);raise SystemExit(2)
