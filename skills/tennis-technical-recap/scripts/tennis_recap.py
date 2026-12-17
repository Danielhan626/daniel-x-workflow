#!/usr/bin/env python3
"""Offline evidence-first tennis recap: fingerprint, still, validate, render, QA."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile

MEDIA = {'.mp4','.m4v','.mov','.mkv','.webm','.avi','.wav','.flac','.m4a','.aac','.mp3','.ogg'}
BASE = ['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-xerror','-threads','2']
DEC = ['-protocol_whitelist','file,pipe']

def run(cmd, *, output=False):
    r=sp.run(list(map(str,cmd)),capture_output=True,text=True)
    if r.returncode:
        raise ValueError((r.stderr or r.stdout or 'command failed')[-5000:])
    return r.stdout if output else None

def media(p):
    x=Path(p).expanduser().resolve()
    if not x.is_file() or x.suffix.lower() not in MEDIA:
        raise ValueError('expected an existing local audio/video file: '+x.name)
    return x

def probe(p, count=False):
    return json.loads(run(['ffprobe','-v','error',*DEC,*(['-count_frames'] if count else []),
                           '-show_format','-show_streams','-of','json',media(p)],output=True))

def stream(m,kind):
    return next((s for s in m['streams'] if s.get('codec_type')==kind),None)

def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''): h.update(b)
    return h.hexdigest()

def inspect(p):
    p=media(p); m=probe(p); v=stream(m,'video'); a=stream(m,'audio')
    return {'name':p.name,'bytes':p.stat().st_size,'sha256':sha(p),
            'duration':float(m['format']['duration']),
            'video':{k:v[k] for k in ('codec_name','width','height','r_frame_rate') if k in v} if v else None,
            'audio':{k:a[k] for k in ('codec_name','sample_rate','channels') if k in a} if a else None}

def finite(x,l,hi=None):
    if isinstance(x,bool):
        raise ValueError(l+' must be numeric')
    try:v=float(x)
    except (TypeError,ValueError): raise ValueError(l+' must be numeric') from None
    if not math.isfinite(v) or v<0 or (hi is not None and v>hi):
        raise ValueError(l+' outside legal range')
    return v

def clock(x):
    src=str(x)
    if ':' not in src: return finite(src,'time')
    parts=src.split(':')
    if len(parts) not in (2,3): raise ValueError('expected MM:SS.sss or HH:MM:SS.sss')
    v=0.
    for i,p in enumerate(parts):
        x=finite(p,'time component',None if i==0 else 59.999999)
        if i<len(parts)-1 and not x.is_integer(): raise ValueError('fraction only in seconds')
        v=60*v+x
    return v

def quant(s,fps,n):
    f=round(s*fps)
    if f<1 or abs(s*fps-f)>1e-4: raise ValueError(n+' must equal an integral positive frame count')
    return f

def local(base,p):
    return media(base/str(p))

def point(x):
    if not isinstance(x,list) or len(x)!=2: raise ValueError('overlay point is [x,y]')
    return tuple(finite(t,'overlay coordinate',1) for t in x)

def check_time_window(w,maximum):
    a=clock(w[0]);b=clock(w[1])
    if b<=a or b>maximum+1e-4: raise ValueError('invalid or out-of-file source interval')
    return a,b

def validate(p,base,source=None):
    if p.get('schema')!=1: raise ValueError('unknown plan schema (use 1)')
    purpose=p.get('purpose','production')
    if purpose not in ('production','smoke'): raise ValueError('unknown purpose')
    w,h,fps=(int(p[k]) for k in ('width','height','fps'))
    if not (160<=w<=3840 and 90<=h<=2160 and w%2==h%2==0 and 12<=fps<=60):
        raise ValueError('output requires even dimensions and integer fps 12..60')
    for k,actual in [('width',w),('height',h),('fps',fps)]:
        if p[k]!=actual:raise ValueError('dimensions and fps must be integer JSON numbers')
    total=clock(p.get('duration',60)); qt=quant(total,fps,'duration')
    if purpose=='production' and total>180: raise ValueError('use a separately scoped plan over 180 seconds')
    path=source or p.get('source',{}).get('file')
    if not path: raise ValueError('no owner-provided input file; populate source.file or pass --source')
    src=local(base,path); info=inspect(src)
    if not info['video']: raise ValueError('the source has no video stream')
    digest=p.get('source',{}).get('sha256')
    if not isinstance(digest,str) or not re.fullmatch('[0-9a-f]{64}',digest):
        raise ValueError('pin the exact source by filling source.sha256 from the probe result')
    if digest!=info['sha256']: raise ValueError('fingerprint mismatch; re-anchor every source time; do not edit the digest blindly')
    applied=p.get('source',{}).get('duration')
    if applied is not None and abs(float(applied)-info['duration'])>.10:
        raise ValueError('source clock length does not match the plan')
    beats=[]; used=set(); n=0
    for b0 in p.get('beats',[]):
        b=dict(b0); ident=b.get('id')
        if not isinstance(ident,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,40}',ident) or ident in used:
            raise ValueError('each beat has a unique A-Za-z0-9_- id')
        used.add(ident)
        kind=b.get('type');dur=clock(b['duration']); q=quant(dur,fps,ident)
        if kind in ('live','replay'):
            a,c=check_time_window(b['source_range'],info['duration'])
            if kind=='live' and abs(c-a-dur)>1/fps:
                raise ValueError(ident+' live must play at real time')
            b['si']=a;b['so']=c
        elif kind=='freeze':
            b['si']=clock(b['source_time'])
            if b['si']>=info['duration']: raise ValueError('freeze outside source')
        elif kind=='diagram':
            b['diagram_file']=local(base,b['file'])
            if not b.get('disclosure'):
                raise ValueError('diagram needs disclosure; also burn it into the artwork before using')
            dm=probe(b['diagram_file'])
            if not stream(dm,'video') or float(dm['format']['duration'])+1/fps<dur:
                raise ValueError('diagram file does not cover the planned window')
        else: raise ValueError('type must be live/replay/freeze/diagram')
        if not isinstance(b.get('evidence'),str) or not b['evidence'].strip():
            raise ValueError(ident+' requires an evidence/illustration note')
        for mark in b.get('marks',[]):
            if kind!='freeze': raise ValueError('static annotation marks allowed only on freeze; never guess animated tracking')
            point(mark['at'])
            if 'to' in mark: point(mark['to'])
            if mark.get('style','foot') not in ('foot','direction','reference'): raise ValueError('invalid mark style')
            if mark.get('style')=='direction' and 'to' not in mark: raise ValueError('direction needs a distinct endpoint')
            if 'to' in mark and point(mark['to'])==point(mark['at']): raise ValueError('arrow length is zero')
        b.update({'qt':q,'dur':dur,'timeline_at':n/fps})
        beats.append(b);n+=q
    if not beats or n!=qt: raise ValueError(f'beat runtime is {n/fps:g}s but plan demands {total:g}s')
    tracks=[]
    for kind, key in [('voice','narration'),('court','court_audio')]:
        for track0 in p.get(key,[]):
            track=dict(track0); place=clock(track['at']);dur=clock(track['duration']); start=clock(track.get('source_in',0))
            if dur<=0 or place+dur>total+1e-4: raise ValueError('audio window exceeds final timeline')
            af=local(base,track['file']) if kind=='voice' else src
            am=probe(af)
            if not stream(am,'audio') or start+dur>float(am['format']['duration'])+.015:
                raise ValueError('audio missing or interval outside input')
            gain=float(track.get('gain_db',0.0 if kind=='voice' else -18.0))
            if not math.isfinite(gain) or not -60<=gain<=18: raise ValueError('invalid gain_db')
            if kind=='court':
                note=track.get('evidence')
                if not isinstance(note,str) or not note.strip(): raise ValueError('court audio must identify authentic event/ambience')
                if track.get('sync') and not any(x['type']=='live'
                   and x['timeline_at']-1e-4<=place
                   and place+dur<=x['timeline_at']+x['dur']+1e-4
                   and abs(x['si']+place-x['timeline_at']-start)<=1/fps for x in beats):
                    raise ValueError('sync court event does not match time/place in an actual-speed beat')
            tracks.append(dict(kind=kind,file=af,at=place,dur=dur,si=start,gain=gain))
    if purpose=='production' and not any(t['kind']=='voice' for t in tracks):
        raise ValueError('professional Mandarin deliverable requires actual narration audio. Use draft shots rather than a silent final.')
    return src,info,beats,tracks,(w,h,fps),total

def png_marker(path,b,w,h,info):
    from PIL import Image,ImageDraw
    v=info['video']; scale=min(w/v['width'],h/v['height'])
    sw,sh=scale*v['width'],scale*v['height']; ox,oy=(w-sw)/2,(h-sh)/2
    def xy(p):x,y=point(p);return (round(ox+x*sw),round(oy+y*sh))
    im=Image.new('RGBA',(w,h));d=ImageDraw.Draw(im); jade=(91,243,185,245);gold=(255,201,107,235)
    z=max(2,round(w/420))
    for m in b.get('marks',[]):
        x,y=xy(m['at']); kind=m.get('style','foot')
        if kind in ('direction','reference') and 'to' in m:
            a,e=xy(m['to']); color=jade if kind=='direction' else gold
            d.line((x,y,a,e),fill=(7,21,22,235),width=z+4)
            d.line((x,y,a,e),fill=color,width=z)
            if kind=='direction':
                th=math.atan2(e-y,a-x);size=max(9,w/69)
                d.polygon([(a,e),(a-size*math.cos(th-.5),e-size*math.sin(th-.5)),
                   (a-size*math.cos(th+.5),e-size*math.sin(th+.5))],fill=color)
        else:
            r=max(5,w/90)
            d.ellipse((x-r,y-r,x+r,y+r),outline=(9,26,27,240),width=z+3)
            d.ellipse((x-r,y-r,x+r,y+r),outline=jade,width=z)
    im.save(path)

def new_output(out):
    p=Path(out).expanduser().resolve()
    if p.exists(): raise ValueError('will not overwrite '+p.name)
    p.parent.mkdir(parents=True,exist_ok=True)
    return p

def still(src,t,out):
    src=media(src); o=new_output(out); t=clock(t)
    if t>=float(probe(src)['format']['duration']): raise ValueError('still out of source')
    run([*BASE,*DEC,'-ss',f'{t:.8f}','-i',src,'-map','0:v:0','-frames:v','1','-threads','1',o])
    if not o.is_file(): raise ValueError('no frame decoded')
    return o

def segment(out,src,info,b,dims,tmp):
    w,h,fr=dims; fit=f'scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1'
    kind=b['type']; dur=b['dur']
    args=[*BASE]
    if kind=='diagram':
        args += [*DEC,'-i',b['diagram_file']]
        vf=f'trim=duration={dur},setpts=PTS-STARTPTS,{fit},fps={fr}'
    else:
        args += [*DEC,'-ss',f"{b['si']:.8f}",'-i',src]
        if kind=='freeze':
            vf=f'trim=end_frame=1,{fit},loop=loop=-1:size=1:start=0,setpts=N/({fr}*TB),fps={fr}'
        else:
            a=b['so']-b['si']; k=dur/a
            vf=f'trim=duration={a:.8f},setpts={k:.12f}*(PTS-STARTPTS),{fit},fps={fr},tpad=stop_mode=clone:stop_duration={1/fr:.8f}'
    marks=b.get('marks',[])
    if marks:
        mark=tmp/(b['id']+'.png');png_marker(mark,b,w,h,info)
        show=finite(b.get('show_marks_after',.12),'show_marks_after',dur)
        args+=['-loop','1','-i',mark,'-filter_complex_threads','1','-filter_complex',
               f"[0:v]{vf}[pic];[pic][1:v]overlay=enable='gte(t,{show:.5f})':shortest=0:repeatlast=1[v]",
               '-map','[v]']
    else: args+=['-map','0:v:0','-vf',vf]
    args+=['-an','-frames:v',str(b['qt']),'-c:v','libx264','-pix_fmt','yuv420p','-preset','veryfast',
           '-crf','18','-threads','2','-video_track_timescale','90000',out]
    run(args)
    z=stream(probe(out),'video')
    if not z or int(z.get('nb_frames',0))!=b['qt']: raise ValueError('bad picture length for '+b['id'])

def mix(path,tracks,total):
    args=[*BASE,'-f','lavfi','-t',str(total),'-i','anullsrc=r=48000:cl=stereo']
    filters=['[0:a]aformat=sample_rates=48000:channel_layouts=stereo[m0]']; labels=['[m0]']
    for i,t in enumerate(tracks,1):
        args += [*DEC,'-ss',f"{t['si']:.8f}",'-t',f"{t['dur']:.8f}",'-i',t['file']]
        f=min(.07,t['dur']/5); gain=t['gain']; delay=round(48000*t['at'])
        filters.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,volume={gain:.3f}dB,"
          f"afade=t=in:d={f:.5f},afade=t=out:st={t['dur']-f:.5f}:d={f:.5f},adelay={delay}S:all=1[m{i}]")
        labels.append(f'[m{i}]')
    filters.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=first:normalize=0,"
                   f"alimiter=limit=0.89:level=false:latency=1,apad,atrim=duration={total:.8f}[aud]")
    run([*args,'-filter_complex_threads','1','-filter_complex',';'.join(filters),'-map','[aud]',
         '-threads','2','-c:a','pcm_s16le',path])

def qa(path,seconds,fps):
    m=probe(path,True);v=stream(m,'video');a=stream(m,'audio')
    if not v or not a: raise ValueError('final requires decodable picture and audio')
    dur=float(m['format']['duration']); frames=int(v.get('nb_read_frames') or v.get('nb_frames') or -1)
    if abs(dur-seconds)>1/fps+0.025 or frames!=quant(seconds,fps,'QA duration'):
        raise ValueError(f'expected {seconds:g}s/{round(seconds*fps)} frames, got {dur}s/{frames}')
    av=a.get('duration'); vd=v.get('duration')
    if av and vd and abs(float(av)-float(vd))>1/fps+0.045: raise ValueError('picture/sound length differs')
    run([*BASE,*DEC,'-i',media(path),'-map','0:v:0','-map','0:a:0','-f','null','-'])
    p=sp.run(['ffmpeg','-nostdin','-hide_banner','-loglevel','info',*DEC,'-i',str(path),'-vn',
              '-af','silencedetect=n=-48dB:d=1.0,volumedetect','-f','null','-'],capture_output=True,text=True,check=True)
    sil=[float(x) for x in re.findall(r'silence_duration: ([0-9.]+)',p.stderr)]
    peak=re.search(r'max_volume: ([^ ]+) dB',p.stderr)
    return {'seconds':dur,'frames':frames,'fps':v['avg_frame_rate'],'width':v['width'],'height':v['height'],
            'video_codec':v['codec_name'],'audio_codec':a['codec_name'],'channels':a['channels'],
            'decode':'full audio/video passed','sha256':sha(path),
            'silence_segments_seconds_over_1':sil,'peak_dbfs':float(peak.group(1)) if peak else None,
            'human_review':'Observe first/last and every cut, mark/score/identity, read subtitles, listen to mix. Numeric checks do not certify tactics or naturalness.'}

def render(p,base,source,out):
    out=new_output(out); src,info,beats,tracks,dims,total=validate(p,base,source); w,h,fps=dims
    with tempfile.TemporaryDirectory(prefix='.tennis-render-',dir=out.parent) as td:
        temp=Path(td); listing=temp/'concat.txt'; parts=[]
        for i,b in enumerate(beats):
            v=temp/f'beat{i:03d}.mp4';segment(v,src,info,b,dims,temp);parts.append(f"file '{v.name}'\n")
        listing.write_text(''.join(parts))
        wav=temp/'mix.wav';mix(wav,tracks,total)
        final=temp/'final.mp4'
        run([*BASE,'-f','concat','-safe','1','-i',listing,'-i',wav,'-map','0:v:0','-map','1:a:0',
             '-c:v','copy','-c:a','aac','-b:a','160k','-ar','48000','-ac','2','-movflags','+faststart',final])
        verification=qa(final,total,fps); final.replace(out)
    verification['source']={k:info[k] for k in ('name','bytes','sha256','duration')}
    verification['beats']=[{'id':b['id'],'at':b['timeline_at'],'seconds':b['dur'],'type':b['type'],
                             'source_in':b.get('si'),'source_out':b.get('so'),'evidence':b['evidence']} for b in beats]
    side=out.with_suffix('.qa.json'); side.write_text(json.dumps(verification,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return verification

def main():
    a=argparse.ArgumentParser(description=__doc__); s=a.add_subparsers(dest='mode',required=True)
    p=s.add_parser('probe');p.add_argument('file')
    p=s.add_parser('still');p.add_argument('file');p.add_argument('time');p.add_argument('out')
    for mode in ('validate','render'):
        p=s.add_parser(mode);p.add_argument('plan',type=Path);p.add_argument('--source')
        if mode=='render':p.add_argument('out',type=Path)
    p=s.add_parser('qa');p.add_argument('file');p.add_argument('--seconds',type=clock,default=60.0);p.add_argument('--fps',type=int,default=30)
    q=a.parse_args()
    if not all(shutil.which(exe) for exe in ('ffmpeg','ffprobe')): a.error('install FFmpeg and ffprobe yourself; this skill never auto-installs')
    try:
        if q.mode=='probe': result=inspect(q.file)
        elif q.mode=='still': result={'written':str(still(q.file,q.time,q.out))}
        elif q.mode=='qa': result=qa(q.file,q.seconds,q.fps)
        else:
            p=json.loads(q.plan.read_text(encoding='utf-8')); base=q.plan.resolve().parent
            if q.mode=='validate':
                _,sr,beats,tracks,_,tot=validate(p,base,q.source)
                result={'source':sr,'beats':len(beats),'audio_windows':len(tracks),'seconds':tot}
            else: result=render(p,base,q.source,q.out)
    except (ValueError,KeyError,TypeError, OSError, sp.CalledProcessError) as e: a.exit(2,f'Error: {e}\n')
    print(json.dumps(result,indent=2,ensure_ascii=False))
if __name__=='__main__': main()
