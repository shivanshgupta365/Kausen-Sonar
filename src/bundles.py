"""Strict local v1 evidence importer. All content stays local by default."""
import hashlib, json, math
from pathlib import Path
from datetime import datetime, timezone
from functools import lru_cache
from sonar import SonarError

ROOT=Path(__file__).resolve().parents[1]
MAX_BYTES=32_000_000

def bounded_json(path, limit=2_000_000):
    p=Path(path)
    if p.is_symlink() or not p.is_file() or p.stat().st_size>limit: raise SonarError('INPUT_LIMIT','Invalid file or size limit')
    return json.loads(p.read_text(),parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))

@lru_cache(maxsize=8)
def validator(name):
    from jsonschema import Draft202012Validator, FormatChecker
    return Draft202012Validator(json.loads((ROOT/'contracts'/f'{name}.schema.json').read_text()),format_checker=FormatChecker())

def validate(name,value):
    try: json.dumps(value,allow_nan=False)
    except (ValueError,TypeError): raise SonarError('SCHEMA_INVALID','Nonfinite or non-JSON contract')
    errors=list(validator(name).iter_errors(value))
    if errors: raise SonarError('SCHEMA_INVALID',f'{name}: invalid contract at '+'.'.join(map(str,errors[0].path)))
    return value

def child(root, name):
    rel=Path(name)
    if rel.is_absolute() or '..' in rel.parts: raise SonarError('PATH_ESCAPE','Bundle path must stay inside bundle')
    p=root/rel
    if any(x.is_symlink() for x in [p,*p.parents] if x!=root.parent): raise SonarError('PATH_ESCAPE','Symlink paths are not accepted')
    if not p.resolve().is_relative_to(root): raise SonarError('PATH_ESCAPE','Bundle path escaped')
    return p

def load_bundle(path, private_authorized=False):
    root=Path(path).expanduser().resolve(strict=True)
    from retention import check_managed
    check_managed(root/'manifest.json')
    manifest=validate('bundle',bounded_json(root/'manifest.json'))
    synthetic=manifest['scope']=='synthetic_fixture'
    if not synthetic and private_authorized is not True: raise SonarError('AUTHORIZATION_REQUIRED','Private evidence import needs scoped local authorization')
    expiry=manifest['retention_expires_at']
    if expiry and datetime.fromisoformat(expiry.replace('Z','+00:00'))<=datetime.now(timezone.utc): raise SonarError('EXPIRED','Evidence retention expired')
    if not synthetic:
        if not expiry or not manifest['permission_reference']: raise SonarError('RETENTION_REQUIRED','Non-synthetic bundles need authorization reference and expiry')
        if datetime.fromisoformat(expiry.replace('Z','+00:00'))<=datetime.now(timezone.utc): raise SonarError('EXPIRED','Evidence retention expired')
    ids=set(); paths=set(); total=0
    for artifact in manifest['artifacts']:
        aid=artifact['artifact_id']; name=artifact['relative_path']
        if aid in ids or name in paths: raise SonarError('DUPLICATE_ARTIFACT','Duplicate artifact')
        ids.add(aid); paths.add(name)
        if synthetic and artifact['sensitivity']!='synthetic': raise SonarError('SCOPE_CONFLICT','Synthetic bundle includes private data declaration')
        if artifact['sensitivity']=='private_content' and not artifact['encrypted']: raise SonarError('ENCRYPTION_REQUIRED','Private content must be encrypted at rest')
        p=child(root,name); check_managed(p); total+=artifact['size_bytes']
        if total>MAX_BYTES or not p.is_file() or p.stat().st_size!=artifact['size_bytes']: raise SonarError('SIZE_MISMATCH','Artifact size mismatch or quota exceeded')
        if hashlib.sha256(p.read_bytes()).hexdigest()!=artifact['sha256']: raise SonarError('CHECKSUM_FAILED','Artifact checksum mismatch')
    if manifest['event_file'] not in paths: raise SonarError('UNHASHED_EVENTS','Event file must be a hashed artifact')
    events=[]; event_ids=set()
    ep=child(root,manifest['event_file'])
    with ep.open() as f:
        for line in f:
            if len(line)>128000 or len(events)>=10000: raise SonarError('INPUT_LIMIT','Event budget exceeded')
            e=validate('event',json.loads(line))
            if e['repo_id']!=manifest['repo_id'] or e['call_ref']!=manifest['call_ref']: raise SonarError('IDENTITY_MISMATCH','Cross-repository or cross-call event')
            if e['event_id'] in event_ids: raise SonarError('DUPLICATE_EVENT','Duplicate event id')
            if not set(e['artifact_refs']).issubset(ids): raise SonarError('MISSING_ARTIFACT','Broken evidence reference')
            if synthetic and e['origin']!='synthetic': raise SonarError('SCOPE_CONFLICT','Synthetic scope cannot relabel captured events')
            event_ids.add(e['event_id']); events.append(e)
    gaps=[]
    for b,c in manifest['coverage'].items():
        n=sum(e['boundary']==b for e in events)
        if c['retained_events'] is not None and c['retained_events']!=n: raise SonarError('COVERAGE_MISMATCH','Retained count disagrees with event file')
        if c['status']=='complete' and (c['expected_events'] is None or c['expected_events']!=n): raise SonarError('COVERAGE_MISMATCH','Complete coverage requires matching expected count')
        if c['status'] in {'missing','unknown','partial'}: gaps.append(b)
    # Parent links cannot cross call/attempt/stream/turn, even when timestamps overlap.
    by_id={e['event_id']:e for e in events}
    for e in events:
        for parent in e['parent_event_ids']:
            p=by_id.get(parent)
            if p is None: gaps.append('missing_parent'); continue
            if any(e[k]!=p[k] for k in ('repo_id','call_ref','attempt_id','stream_id','turn_id')): raise SonarError('CORRELATION_MISMATCH','Cross-session parent link')
    return {'manifest':manifest,'events':events,'root':str(root),'gaps':sorted(set(gaps)),'bundle_sha256':hashlib.sha256((root/'manifest.json').read_bytes()).hexdigest()}

def summary(bundle):
    return {'schema_version':'1.0','scope':bundle['manifest']['scope'],'event_count':len(bundle['events']),'coverage':{b:c['status'] for b,c in bundle['manifest']['coverage'].items()},'gaps':bundle['gaps'],'bundle_sha256':bundle['bundle_sha256'],'raw_content_returned':False}
