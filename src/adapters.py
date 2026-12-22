"""Optional local comparators; never download weights or call a provider."""
import hashlib
import json
import os
from pathlib import Path
import selectors
import shutil
import subprocess
import time
import unicodedata
from sonar import SonarError


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''): h.update(chunk)
    return h.hexdigest()


def local_file(path, limit=32_000_000):
    p = Path(path).expanduser().resolve(strict=True)
    from retention import check_managed
    check_managed(p)
    if not p.is_file() or p.stat().st_size > limit:
        raise SonarError('INPUT_LIMIT', 'Expected a bounded local regular file')
    return p


def run_local(argv, timeout=30, cancel=None, output_limit=1_000_000):
    """Bound both output pipes and time; kill on cancellation/overflow. No shell."""
    if cancel and cancel.is_set(): raise SonarError('CANCELLED', 'Cancelled')
    if not shutil.which(argv[0]): raise SonarError('MISSING_BINARY', 'Local backend is unavailable')
    if os.uname().sysname != 'Darwin':
        raise SonarError('SANDBOX_UNAVAILABLE', 'This execution profile requires a verified network-denying sandbox')
    argv = ['/usr/bin/sandbox-exec', '-p', '(version 1)(allow default)(deny network*)', *map(str, argv)]
    p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
    selector = selectors.DefaultSelector()
    for stream in (p.stdout, p.stderr): selector.register(stream, selectors.EVENT_READ)
    output = {p.stdout: bytearray(), p.stderr: bytearray()}; deadline = time.monotonic()+timeout
    try:
        while selector.get_map():
            if cancel and cancel.is_set(): raise SonarError('CANCELLED', 'Cancelled')
            if time.monotonic() > deadline: raise SonarError('TIMEOUT', 'Backend time budget exceeded')
            for key, _ in selector.select(0.05):
                chunk = os.read(key.fileobj.fileno(), 8192)
                if not chunk: selector.unregister(key.fileobj); continue
                output[key.fileobj].extend(chunk)
                if sum(map(len, output.values())) > output_limit: raise SonarError('OUTPUT_LIMIT', 'Backend output budget exceeded')
        if p.wait(timeout=1): raise SonarError('BACKEND_FAILED', 'Local backend failed; raw diagnostics withheld')
        return bytes(output[p.stdout]).decode('utf-8')
    finally:
        if p.poll() is None: p.kill()
        p.wait(); selector.close(); p.stdout.close(); p.stderr.close()


def probe(path, authorized=False, cancel=None):
    if authorized is not True: raise SonarError('AUTHORIZATION_REQUIRED', 'Recording access needs authorization')
    p = local_file(path)
    argv = ['ffprobe','-v','error','-protocol_whitelist','file,pipe','-show_entries','format=duration,format_name:stream=codec_name,sample_rate,channels','-of','json',str(p)]
    return {'engine':'ffprobe', 'input_sha256':digest(p), 'metadata':json.loads(run_local(argv,cancel=cancel)), 'version':run_local(['ffprobe','-version']).splitlines()[0]}


def derive(path, destination, authorized=False, cancel=None):
    if authorized is not True: raise SonarError('AUTHORIZATION_REQUIRED', 'Recording access needs authorization')
    p = local_file(path); out = Path(destination).expanduser().resolve()
    if out.exists() or out == p: raise SonarError('OUTPUT_EXISTS', 'Originals and existing outputs are immutable')
    out.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    argv=['ffmpeg','-nostdin','-v','error','-n','-protocol_whitelist','file,pipe','-i',str(p),'-t','600','-map','0:a:0','-ac','1','-ar','16000','-c:a','pcm_s16le','-fs','20000000',str(out)]
    try:
        run_local(argv,timeout=45,cancel=cancel); out.chmod(0o600)
        return {'engine':'ffmpeg','original_sha256':digest(p),'derived_sha256':digest(out),'transform':argv[1:],'original_unchanged':True,'is_original_capture':False}
    except Exception:
        if out.exists(): out.unlink()
        raise


def transcribe(path, model, authorized=False, cancel=None):
    if authorized is not True: raise SonarError('AUTHORIZATION_REQUIRED','Recording access needs authorization')
    audio=local_file(path); weights=local_file(model,2_000_000_000)
    if '.en.' in weights.name or weights.name.endswith('.en.bin'): raise SonarError('MODEL_PROFILE','Select a multilingual checkpoint')
    text=run_local(['whisper-cli','-m',str(weights),'-f',str(audio),'-l','auto','-ng','-nt'],timeout=180,cancel=cancel)
    return {'engine':'whisper.cpp','backend_sha256':digest(shutil.which('whisper-cli')),'model_sha256':digest(weights),'input_sha256':digest(audio),'language':'auto','gpu':False,'text':text,'reviewed':False,'ground_truth':False}


def compare(reference, hypothesis, reviewer, language='und'):
    if not reviewer or not isinstance(reference,str) or not isinstance(hypothesis,str) or max(len(reference),len(hypothesis))>20000:
        raise SonarError('REVIEW_REQUIRED','Bounded text and reference reviewer required')
    try: import jiwer
    except ImportError: raise SonarError('MISSING_DEPENDENCY','Install locked JiWER environment')
    norm=lambda s: ' '.join(unicodedata.normalize('NFC',s).split())
    ref,hyp=norm(reference),norm(hypothesis)
    words=jiwer.process_words(ref,hyp); chars=jiwer.process_characters(ref,hyp)
    return {'engine':'jiwer','normalizer':'nfc-whitespace-v1','language':language,'reviewer':reviewer,'reference':reference,'hypothesis':hypothesis,'normalized_reference':ref,'normalized_hypothesis':hyp,'wer':words.wer,'cer':chars.cer,'alignment':[[vars(a) for a in row] for row in words.alignments], 'transliteration':False}


def vad(path, model, authorized=False, disabled=False, cancel=None):
    if disabled: return {'engine':'vad_disabled','intervals':[],'audio_filtered':False}
    if authorized is not True: raise SonarError('AUTHORIZATION_REQUIRED','Recording access needs authorization')
    if cancel and cancel.is_set(): raise SonarError('CANCELLED','Cancelled')
    deadline=time.monotonic()+60
    import wave
    import array
    audio=local_file(path); weights=local_file(model,20_000_000)
    try:
        import numpy as np
        import onnxruntime as ort
    except ImportError: raise SonarError('MISSING_DEPENDENCY','Optional ONNX runtime and NumPy required')
    with wave.open(str(audio),'rb') as wav:
        rate=wav.getframerate()
        if rate not in (8000,16000) or wav.getnchannels()!=1 or wav.getsampwidth()!=2:
            raise SonarError('AUDIO_PROFILE','Silero comparator requires mono PCM16 at 8 or 16 kHz')
        raw=wav.readframes(wav.getnframes())
    session=ort.InferenceSession(str(weights),providers=['CPUExecutionProvider'])
    if {x.name for x in session.get_inputs()} != {'input','state','sr'}:
        raise SonarError('MODEL_PROFILE','Expected Silero v5/v6 ONNX input/state/sr contract')
    samples=np.frombuffer(raw,dtype='<i2').astype(np.float32)/32768
    window=512 if rate==16000 else 256; context_size=64 if rate==16000 else 32
    state=np.zeros((2,1,128),dtype=np.float32); context=np.zeros((1,context_size),dtype=np.float32)
    intervals=[]
    for start in range(0,len(samples),window):
        if cancel and cancel.is_set(): raise SonarError('CANCELLED','Cancelled')
        if time.monotonic()>deadline: raise SonarError('TIMEOUT','VAD time budget exceeded')
        chunk=np.pad(samples[start:start+window],(0,max(0,window-len(samples[start:start+window])))).reshape(1,-1)
        probability,state=session.run(None,{'input':np.concatenate((context,chunk),axis=1),'state':state,'sr':np.array(rate,dtype=np.int64)})
        context=chunk[:,-context_size:]
        if float(probability[0][0])>=0.5: intervals.append({'start_ms':start/rate*1000,'end_ms':min(start+window,len(samples))/rate*1000})
    return {'engine':'silero_onnx_comparator','model_sha256':digest(weights),'input_sha256':digest(audio),'intervals':intervals,'audio_filtered':False,'threshold':0.5}
