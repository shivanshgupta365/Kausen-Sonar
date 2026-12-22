"""Versioned structural adapters. Raw envelopes stay local; unknowns stay unknown."""
import base64, hashlib, json
from sonar import SonarError

PROTOCOLS={'sarvam-realtime-2026-11','sarvam-legacy-v3','twilio-media-v1','vobiz-stream-v1','xai-realtime-v1'}

def normalize(protocol, message):
    if not isinstance(message,dict) or len(json.dumps(message))>256000: raise SonarError('INVALID_ENVELOPE','Bounded object required')
    if protocol not in PROTOCOLS: return {'status':'UNSUPPORTED_PROTOCOL','protocol':protocol}
    kind=message.get('event',message.get('type')); out={'protocol':protocol,'raw_type':kind,'status':'SUPPORTED','boundary':'SYSTEM','kind':'unknown','content_retained':False}
    if protocol.startswith('sarvam-realtime'):
        kinds={'transcript.partial':'partial_observed','transcript.final':'final_observed','vad.speech_start':'speech_start','vad.speech_end':'speech_end','error':'provider_error'}
        if kind not in kinds: return {**out,'status':'UNSUPPORTED_PROTOCOL'}
        out.update(boundary='C',kind=kinds[kind])
    elif protocol=='sarvam-legacy-v3':
        if message.get('type')=='data' and isinstance(message.get('data'),dict) and isinstance(message['data'].get('transcript'),str): out.update(boundary='C',kind='final_observed')
        else: return {**out,'status':'UNSUPPORTED_PROTOCOL'}
    elif protocol in {'twilio-media-v1','vobiz-stream-v1'}:
        if kind=='media':
            media=message.get('media',{})
            try: payload=base64.b64decode(media['payload'],validate=True)
            except (ValueError,KeyError,TypeError): raise SonarError('MALFORMED_MEDIA','Invalid base64 media')
            out.update(boundary='A',kind='provider_rx',payload_sha256=hashlib.sha256(payload).hexdigest(),size_bytes=len(payload),sequence=message.get('sequenceNumber'),format_known=False)
        elif kind in {'mark','clear','checkpoint','playedStream','clearedAudio'}: out.update(boundary='E',kind=kind,heard_by_caller=False)
        elif kind not in {'start','stop','connected'}: return {**out,'status':'UNSUPPORTED_PROTOCOL'}
        else: out['kind']=kind
    else:
        kinds={'conversation.item.input_audio_transcription.completed':('C','transcript_observed'),'response.audio.delta':('E','generated_audio'),'response.output_audio.delta':('E','generated_audio'),'response.done':('E','response_done'),'input_audio_buffer.speech_started':('C','speech_start'),'input_audio_buffer.speech_stopped':('C','speech_end')}
        if kind not in kinds: return {**out,'status':'UNSUPPORTED_PROTOCOL'}
        out['boundary'],out['kind']=kinds[kind]; out['independent_text_commit']='opaque'
    return out
