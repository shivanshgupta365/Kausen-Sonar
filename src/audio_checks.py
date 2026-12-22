"""Deterministic original-byte checks. Observations, never provider responsibility."""
import base64,hashlib,struct
from sonar import SonarError

def inspect_pcm(payload,encoding,rate,channels=1,expected_duration_ms=None):
    if not isinstance(payload,bytes) or len(payload)>32_000_000 or rate not in (8000,16000,24000,48000) or channels not in (1,2):raise SonarError('AUDIO_PROFILE','Bounded known raw audio profile required')
    findings=[]
    if payload.startswith((b'RIFF',b'ID3',b'OggS',b'fLaC')):findings.append('container_header_in_raw_stream')
    widths={'pcm_s16le':2,'pcm_s16be':2,'mulaw':1,'alaw':1}
    if encoding not in widths:raise SonarError('UNSUPPORTED_CODEC','Decoder profile is not known')
    width=widths[encoding];unit=width*channels
    if len(payload)%unit:findings.append('unaligned_sample_bytes')
    samples=len(payload)//unit;duration=samples/rate*1000
    if expected_duration_ms is not None and abs(duration-expected_duration_ms)>1000/rate:findings.append('declared_rate_or_sample_count_mismatch')
    return {'payload_sha256':hashlib.sha256(payload).hexdigest(),'encoding':encoding,'samples_per_channel':samples,'duration_ms':duration,'findings':findings,'provider_responsibility':'unknown'}

def compare_ranges(a_ranges,b_ranges,transform):
    """Integer sample intervals at a shared source rate, not wall-clock guesses."""
    if transform not in {'identity','documented_resample'}:raise SonarError('UNKNOWN_LINEAGE','Explicit source-sample mapping required')
    def normalize(ranges):
        if len(ranges)>10000:raise SonarError('INPUT_LIMIT','Too many sample ranges')
        result=[]
        for start,end in sorted(ranges):
            if type(start)!=int or type(end)!=int or start<0 or end<start:raise SonarError('RANGE_INVALID','Invalid source sample interval')
            if result and start<=result[-1][1]:result[-1][1]=max(end,result[-1][1])
            else:result.append([start,end])
        return result
    source=normalize(a_ranges);submitted=normalize(b_ranges);missing=[]
    for start,end in source:
        cursor=start
        for lo,hi in submitted:
            if hi<=cursor or lo>=end:continue
            if lo>cursor:missing.append([cursor,min(lo,end)])
            cursor=max(cursor,min(hi,end))
        if cursor<end:missing.append([cursor,end])
    return {'missing_source_sample_ranges':missing,'missing_samples':sum(hi-lo for lo,hi in missing),'transform':transform,'byte_equality_meaningful':transform=='identity','delivery_acknowledged':False}

def signal_metrics(payload,encoding='pcm_s16le'):
    """Raw PCM measurements, no speech truth or demographic inference."""
    import math
    if encoding not in ('pcm_s16le','pcm_s16be') or len(payload)%2 or len(payload)>32_000_000:raise SonarError('AUDIO_PROFILE','Bounded 16-bit PCM required')
    count=len(payload)//2
    if not count:return {'samples':0,'rms':0.0,'clipped_fraction':0.0,'silence_fraction':1.0}
    fmt='<h' if encoding=='pcm_s16le' else '>h';energy=clipped=quiet=0
    for (sample,) in struct.iter_unpack(fmt,payload):
        energy+=(sample/32768)**2;clipped+=abs(sample)>=32760;quiet+=abs(sample)<32
    return {'samples':count,'rms':math.sqrt(energy/count),'clipped_fraction':clipped/count,'silence_fraction':quiet/count,'speech_truth':'unknown'}
