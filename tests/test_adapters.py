import sys, tempfile, wave, threading, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from adapters import probe, derive, compare, transcribe, run_local, vad
from sonar import SonarError

class Adapters(unittest.TestCase):
    def test_decode_comparator(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'original.wav'
            with wave.open(str(p),'wb') as f:
                f.setparams((1,2,8000,8000,'NONE','not compressed')); f.writeframes(b'\0\0'*8000)
            before=p.read_bytes()
            self.assertEqual(probe(p,True)['metadata']['streams'][0]['sample_rate'],'8000')
            self.assertFalse(derive(p,Path(d)/'derived.wav',True)['is_original_capture'])
            self.assertEqual(p.read_bytes(),before)
            with self.assertRaises(SonarError): probe(p)
            with self.assertRaises(FileNotFoundError): transcribe(p,Path(d)/'absent.bin',True)
            with self.assertRaises(SonarError): derive(p,p,True)
    def test_metrics(self):
        self.assertEqual(compare('', 'hallucinated words','reviewer')['wer'],2)
        self.assertEqual(compare('नहीं', 'हाँ','reviewer','hi')['wer'],1)
        self.assertEqual(compare('no 2','no 2','reviewer')['wer'],0)
        with self.assertRaises(SonarError): compare('yes','no','')
    def test_limits(self):
        with self.assertRaises(SonarError): run_local(['not-a-sonar-binary'])
        cancel=threading.Event(); cancel.set()
        with self.assertRaises(SonarError): run_local(['ffprobe','-version'],cancel=cancel)
        with self.assertRaises(SonarError): run_local(['ffprobe','-version'],output_limit=3)
        with self.assertRaises(SonarError): run_local([sys.executable,'-c','import socket; socket.create_connection(("1.1.1.1",80))'])
        with self.assertRaises(SonarError): probe('/missing',False)
        self.assertFalse(vad('/missing','/missing',disabled=True)['audio_filtered'])

class Protocols(unittest.TestCase):
    def test_distinct_protocols(self):
        from protocols import normalize
        self.assertEqual(normalize('sarvam-realtime-2026-11',{'event':'transcript.partial'})['kind'],'partial_observed')
        self.assertEqual(normalize('sarvam-legacy-v3',{'event':'transcript.partial'})['status'],'UNSUPPORTED_PROTOCOL')
        self.assertEqual(normalize('sarvam-legacy-v3',{'type':'data','data':{'transcript':'synthetic'}})['kind'],'final_observed')
        for p in ['twilio-media-v1','vobiz-stream-v1']:
            self.assertEqual(normalize(p,{'event':'media','media':{'payload':'AAE='}})['size_bytes'],2)
            with self.assertRaises(SonarError): normalize(p,{'event':'media','media':{'payload':'?!'}})
        self.assertFalse(normalize('twilio-media-v1',{'event':'mark'})['heard_by_caller'])
        self.assertEqual(normalize('xai-realtime-v1',{'type':'response.audio.delta'})['independent_text_commit'],'opaque')
    def test_malformed_decode_and_timeout(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bad.wav';p.write_bytes(b'not audio')
            with self.assertRaises(SonarError):probe(p,True)
        with self.assertRaises(SonarError):run_local([sys.executable,'-c','import time; time.sleep(2)'],timeout=.05)
        cancel=threading.Event();cancel.set()
        with self.assertRaises(SonarError):vad('/missing','/missing',authorized=True,cancel=cancel)
