#!/usr/bin/env python3
"""Read exact selected source and write only a private, UNAPPLIED patch."""
import difflib,hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from sonar import repo_root,identity,_store_dir
repo=repo_root(sys.argv[1]); info=identity(repo); out=_store_dir(info['repo_id'])/'proposals'; out.mkdir(parents=True,exist_ok=True,mode=0o700)
changes={
 'services/phone-bridge/src/engines/sarvam.mjs':[
 ('  onAudio(payload) {','  onAudio(payload) {\n    observe(this, "B", "speech_tx_attempt", { ready: this.sttReady, bytes: typeof payload === "string" ? payload.length : 0 });'),
 ('    if (this.closed || this.ending) return;\n    if (event.event', '    observe(this, "C", "speech_event", { isFinal: event.event === "transcript.final" });\n    if (this.closed || this.ending) return;\n    if (event.event'),
 ('    this.conversation.push({ role: "user", content: transcript });','    observe(this, "D", "turn_commit", { generation });\n    this.conversation.push({ role: "user", content: transcript });'),
 ('      audioBytes += pcm.length;','      observe(this, "E", "tts_chunk", { bytes: pcm.length });\n      audioBytes += pcm.length;')],
 'services/phone-bridge/src/carriers/vobiz.mjs':[
 ("      if (event.event === 'media'", "      if (event.event === 'media') observe(this, 'A', 'provider_rx', { bytes: typeof event.media?.payload === 'string' ? event.media.payload.length : 0 });\n      if (event.event === 'media'")],
 'services/phone-bridge/src/carriers/twilio.mjs':[
 ("      if (event.event === 'media'", "      if (event.event === 'media') observe(this, 'A', 'provider_rx', { bytes: typeof event.media?.payload === 'string' ? event.media.payload.length : 0 });\n      if (event.event === 'media'")],
}
patch=[]; hashes={}
for name,replacements in changes.items():
 old=(repo/name).read_text(); new=old; hashes[name]=hashlib.sha256(old.encode()).hexdigest()
 for before,after in replacements:
  if new.count(before)!=1: raise SystemExit('Source drift: '+name)
  new=new.replace(before,after,1)
 new="import { observe } from '../sonar-observer.mjs';\n"+new
 patch.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='a/'+name,tofile='b/'+name))
module=(Path(__file__).resolve().parents[1]/'src/capture.mjs').read_text()
patch.extend(difflib.unified_diff([],module.splitlines(True),fromfile='/dev/null',tofile='b/services/phone-bridge/src/sonar-observer.mjs'))
p=out/'instrumentation.UNAPPLIED.patch'; p.write_text(''.join(patch)); p.chmod(0o600)
receipt={'status':'UNAPPLIED','repository':info,'source_hashes':hashes,'patch_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'scope':'dormant metadata observer only','activation':'No owners bound. Separate approved integration needed.','limitations':['B hook is send-attempt metadata, not exact payload or provider receipt','No content capture enabled','No deployment identity established','xAI independent D remains opaque']}
(out/'proposal.json').write_text(json.dumps(receipt,indent=2)); (out/'proposal.json').chmod(0o600)
print(json.dumps({'patch':str(p),'sha256':receipt['patch_sha256'],'status':'UNAPPLIED'}))
