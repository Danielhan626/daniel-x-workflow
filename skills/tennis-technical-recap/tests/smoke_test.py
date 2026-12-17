#!/usr/bin/env python3
"""Create synthetic media only in a temporary directory; never uses real footage."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import subprocess as sp
import sys
import tempfile

d=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(d/'scripts'))
from tennis_recap import inspect, probe, stream, render, still, validate

def ff(*args):
    sp.run(['ffmpeg','-nostdin','-hide_banner','-loglevel','error',*map(str,args)],check=True)

def reject(fn, fragment):
    try: fn()
    except ValueError as e: assert fragment in str(e),str(e)
    else: raise AssertionError(f'wanted rejection: {fragment}')

def main(diagram,font):
    try:
        from PIL import Image
    except ImportError:
        Image=None
    with tempfile.TemporaryDirectory(prefix='tennis-smoke-') as b:
        b=Path(b);src=b/'source.mp4';vox=b/'voice.wav'
        ff('-f','lavfi','-i','testsrc2=s=320x180:r=24','-f','lavfi','-i','sine=frequency=441:sample_rate=48000',
           '-t','6','-c:v','libx264','-threads','1','-pix_fmt','yuv420p','-c:a','aac',src)
        ff('-f','lavfi','-i','sine=frequency=330:sample_rate=48000','-t','1.5',vox)
        stamp=inspect(src); assert len(stamp['sha256'])==64
        p={'schema':1,'purpose':'smoke','source':dict(file=src.name,sha256=stamp['sha256'],duration=stamp['duration']),
           'width':320,'height':180,'fps':24,'duration':6.,'beats':[
              {'id':'hook','type':'live','source_range':[0.,1.5],'duration':1.5,'evidence':'synthetic first trace'},
              {'id':'look','type':'freeze','source_time':'00:01.250','duration':1.,
               'marks':[{'style':'direction','at':[.32,.75],'to':[.46,.74]},{'style':'foot','at':[.46,.80]}] if Image else [],
               'evidence':'synthetic hold frame; ring and direction are overlay only'},
              {'id':'replay','type':'replay','source_range':[1.,2.],'duration':1.5,'evidence':'synthetic speed change'},
              {'id':'diagram','type':'diagram','file':src.name,'duration':1.,
               'disclosure':'synthetic test frame; not actual tennis footage','evidence':'fake footage for type testing only'},
              {'id':'end','type':'live','source_range':[4.,5.],'duration':1.,'evidence':'synthetic last trace'}],
           'narration':[{'file':vox.name,'at':.35,'duration':1.5,'gain_db':0}],
           'court_audio':[{'at':.1,'source_in':.1,'duration':.9,'gain_db':-18,'sync':True,'evidence':'synthetic test sound'}]}
        reject(lambda:validate({**p,'source':{**p['source'],'sha256':'0'*64}},b),'fingerprint mismatch')
        reject(lambda:validate({**p,'duration':7},b),'beat runtime')
        disagree={**p,'court_audio':[{**p['court_audio'][0],'source_in':2}]}
        reject(lambda:validate(disagree,b),'sync court event')
        reject(lambda:validate({**p,'purpose':'production','narration':[]},b),'requires actual narration')
        result=render(p,b,None,b/'recap.mp4')
        assert result['frames']==144 and result['seconds']==6 and result['channels']==2 and result['decode'].startswith('full')
        assert result['peak_dbfs'] is not None and -55 < result['peak_dbfs'] < 0
        reject(lambda:render(p,b,None,b/'recap.mp4'),'will not overwrite')
        q=still(b/'recap.mp4',0,b/'first.png');z=still(b/'recap.mp4','00:05.958',b/'last.png')
        assert q.stat().st_size>800 and z.stat().st_size>800 and q.read_bytes()!=z.read_bytes()
        if Image:
            before=still(b/'recap.mp4',1.5,b/'before.png');after=still(b/'recap.mp4',2,b/'after.png')
            assert before.read_bytes()!=after.read_bytes(), 'foot overlay never entered the still recording'
        sp.run([sys.executable,str(d/'scripts/write_srt.py'),str(d/'assets/captions-template.json'),
                str(b/'test.srt'),'--seconds','6'],check=True)
        assert '00:00:00,300 --> 00:00:02,600' in (b/'test.srt').read_text()
        if diagram:
            arg=[sys.executable,str(d/'scripts/recovery_diagram.py')]
            font=[ '--font',font ] if font else []
            a=b/'diagram-a.png';c=b/'diagram-b.png'
            sp.run([*arg,str(a),'--frame','7.5',*font],check=True)
            sp.run([*arg,str(c),'--frame','18.5',*font],check=True)
            assert a.read_bytes()!=c.read_bytes()
            diagram_mp4=b/'comparison.mp4'
            sp.run([*arg,str(diagram_mp4),*font],check=True)
            m=probe(diagram_mp4,True); v=stream(m,'video')
            assert int(v['nb_read_frames'])==750 and float(m['format']['duration'])==25
            assert not stream(m,'audio'), 'clean diagram must not contain fabricated sound'
        print(json.dumps({'synthetic_source_frames':144,'expected_seconds':6,'final_av_decode':'pass',
               'verified_visible_marker_entry':bool(Image),'negative_gates':5,'external_calls':0,
               'case_input_included':False,'diagram_25s_750f':diagram},ensure_ascii=False))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--check-diagram',action='store_true');ap.add_argument('--font')
    a=ap.parse_args();main(a.check_diagram,a.font)
